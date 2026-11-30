"""Local process inventory. No network API, shell commands, or privileged cleanup."""
import argparse
import json
import os
import re
from pathlib import PureWindowsPath, Path
import signal
import subprocess
import sys

ENGINES = {'qwen36', 'inkling', 'llama-server', 'llama-cli', 'ollama'}


def mac_rows(text):
    rows = []
    for line in text.splitlines():
        fields = line.strip().split(None, 9)
        if len(fields) != 10:
            continue
        pid, parent, uid, *rest = fields
        try:
            rows.append(dict(pid=int(pid), parent=int(parent), uid=int(uid),
                             identity=' '.join(rest[:5]), memory_mb=int(rest[5]) / 1024,
                             command=rest[6]))
        except (ValueError, IndexError):
            continue
    return rows


def engine_name(executable, windows=False):
    name = PureWindowsPath(executable).name.lower().removesuffix('.exe') if windows else Path(executable).name
    return name if name in ENGINES else None


def inventory():
    if sys.platform == 'win32':
        script = r'''
$ErrorActionPreference='Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$sid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$all=@(Get-CimInstance Win32_Process)
$parents=@($all | Where-Object {$_.Name -in @('qwen36.exe','inkling.exe')} | ForEach-Object {[int]$_.ParentProcessId})
$rows=@($all | ForEach-Object {
  $c=$_
  if ($c.Name -notin @('qwen36.exe','inkling.exe','llama-server.exe','llama-cli.exe','ollama.exe') -and [int]$c.ProcessId -notin $parents) {
    @{pid=[int]$c.ProcessId;parent=[int]$c.ParentProcessId;uid='';identity='';memory_mb=0;command='';executable=''}; return
  }
  $owner=Invoke-CimMethod -InputObject $c -MethodName GetOwnerSid
  if ($owner.Sid -ne $sid) { return }
  try {
    $p=Get-Process -Id $c.ProcessId -ErrorAction Stop
    [void]$p.Handle
    @{pid=$p.Id;parent=[int]$c.ParentProcessId;uid=$sid;identity=[string]$p.StartTime.ToUniversalTime().Ticks;memory_mb=$p.WorkingSet64/1MB;command=$c.CommandLine;executable=$p.Path}
  } catch { if (Get-Process -Id $c.ProcessId -ErrorAction SilentlyContinue) { throw } }
})
ConvertTo-Json -InputObject $rows -Compress
'''
        result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', script], capture_output=True, text=True, encoding='utf-8', timeout=20, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
        return json.loads(result.stdout), None
    result = subprocess.run(['/bin/ps', '-axww', '-o', 'pid=,ppid=,uid=,lstart=,rss=,command='], capture_output=True, text=True, timeout=10, check=True)
    rows = mac_rows(result.stdout)
    # Resolve the actual executable with libproc, rather than interpreting
    # ps command text: arguments and paths with spaces cannot impersonate engines.
    import ctypes
    libproc = ctypes.CDLL('/usr/lib/libproc.dylib')
    libproc.proc_pidpath.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
    libproc.proc_pidpath.restype = ctypes.c_int
    for row in rows:
        buffer = ctypes.create_string_buffer(4096)
        count = libproc.proc_pidpath(row['pid'], buffer, len(buffer))
        row['executable'] = buffer.value.decode('utf-8', errors='replace') if count > 0 else ''
    return rows, os.getuid()


def selected(rows, uid, protected):
    protected = set(protected)
    # Protect descendants even when a broker or an isolation launcher sits
    # between Connect's worker and its engine.
    while True:
        children = {row['pid'] for row in rows if row['parent'] in protected}
        if children <= protected:
            break
        protected |= children
    engines = []
    for row in rows:
        name = engine_name(row.get('executable', ''), sys.platform == 'win32')
        if name and (uid is None or row['uid'] == uid):
            engines.append(dict(row, name=name, current=row['pid'] in protected))
    return engines


def stop_engine(pid, identity, protected):
    if not isinstance(pid, int) or pid <= 1:
        raise ValueError('Invalid engine PID')
    rows, uid = inventory()
    engine = next((row for row in selected(rows, uid, protected) if row['pid'] == pid), None)
    if not engine or engine['identity'] != identity or engine['current']:
        raise ValueError('Engine changed, exited, or belongs to this session. Refresh the list.')
    # Colibri supervises and restarts its engine. Stop that engine's own
    # verified broker, when present, so an explicit close actually releases RAM.
    # Never stop an arbitrary parent or a whole process group.
    parent = next((row for row in rows if row['pid'] == engine['parent']), None)
    if parent and parent['pid'] > 1 and parent['uid'] == engine['uid']:
        executable = parent.get('executable', '').replace('\\', '/').rsplit('/', 1)[-1].lower()
        if re.fullmatch(r'(?:python(?:3(?:\.\d+)?)?(?:\.exe)?)', executable) and re.search(r'[/\\]colibri[/\\]coli[\"\']?\s+serve(?:\s|$)', parent['command']):
            pid, identity = parent['pid'], parent['identity']
    if sys.platform == 'win32':
        # Pin the process handle BEFORE checking creation time; Kill uses the
        # same object, so a recycled PID cannot target a different application.
        ticks = int(identity)
        script = f"$ErrorActionPreference='Stop'; $p=Get-Process -Id {pid}; [void]$p.Handle; if ($p.StartTime.ToUniversalTime().Ticks -ne {ticks}) {{ throw 'Engine changed' }}; $p.Kill(); if (!$p.WaitForExit(5000)) {{ throw 'Engine did not stop' }}"
        subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', script], capture_output=True, timeout=10, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
    else:
        os.kill(pid, signal.SIGTERM)
    return {'requested': True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['list', 'stop'])
    parser.add_argument('--protect', type=int, action='append', default=[])
    parser.add_argument('--pid', type=int)
    parser.add_argument('--identity')
    args = parser.parse_args()
    try:
        if args.action == 'stop':
            result = stop_engine(args.pid, args.identity, args.protect)
        else:
            rows, uid = inventory()
            result = {'engines': selected(rows, uid, args.protect)}
        print(json.dumps(result))
    except Exception as error:
        print(json.dumps({'error': str(error)}))
        sys.exit(1)


if __name__ == '__main__':
    main()

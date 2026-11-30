"""Local-only Connect worker. UI supplies paths through argv, never an HTTP API."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = Path(__file__).resolve().parent
PORT = 48180
child = None
WINDOWS = sys.platform == 'win32'
job = None
MODEL_MANIFESTS = {"qwen36": "colibri-qwen-model.json", "qwen-coder": "colibri-coder-model.json"}


def model_manifest(key):
    if key not in MODEL_MANIFESTS:
        raise ValueError("Unsupported Connect model")
    return json.loads((ROOT / MODEL_MANIFESTS[key]).read_text(encoding="utf-8"))


def contain_windows_processes():
    """Kill the entire owned process tree if Connect is closed or crashes."""
    global job
    if not WINDOWS:
        return
    import ctypes
    from ctypes import wintypes as w
    class Basic(ctypes.Structure):
        _fields_ = [('process_time', ctypes.c_int64), ('job_time', ctypes.c_int64),
                    ('flags', w.DWORD), ('min_ws', ctypes.c_size_t), ('max_ws', ctypes.c_size_t),
                    ('active', w.DWORD), ('affinity', ctypes.c_size_t), ('priority', w.DWORD), ('schedule', w.DWORD)]
    class IO(ctypes.Structure):
        _fields_ = [(name, ctypes.c_uint64) for name in ('read_ops', 'write_ops', 'other_ops', 'read', 'write', 'other')]
    class Extended(ctypes.Structure):
        _fields_ = [('basic', Basic), ('io', IO), ('process_memory', ctypes.c_size_t),
                    ('job_memory', ctypes.c_size_t), ('peak_process', ctypes.c_size_t), ('peak_job', ctypes.c_size_t)]
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, w.LPCWSTR]
    kernel.CreateJobObjectW.restype = w.HANDLE
    kernel.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
    kernel.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    kernel.GetCurrentProcess.restype = w.HANDLE
    job = kernel.CreateJobObjectW(None, None)
    info = Extended(); info.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not job or not kernel.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)) or not kernel.AssignProcessToJobObject(job, kernel.GetCurrentProcess()):
        raise ctypes.WinError(ctypes.get_last_error())


def child_options():
    return {'creationflags': subprocess.CREATE_NO_WINDOW} if WINDOWS else {'start_new_session': True}


def emit(state, **fields):
    print(json.dumps(dict(state=state, **fields)), flush=True)


def stop(*_):
    global child
    if child and child.poll() is None:
        if WINDOWS:
            subprocess.run([str(Path(os.environ['SystemRoot']) / 'System32/taskkill.exe'), '/PID', str(child.pid), '/T', '/F'],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **child_options())
        else:
            os.killpg(child.pid, signal.SIGTERM)
        try:
            child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            child.kill() if WINDOWS else os.killpg(child.pid, signal.SIGKILL)
            child.wait()
    raise SystemExit(0)


def valid(path, entry):
    if not path.is_file() or path.stat().st_size != entry['size']:
        return False
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest() == entry['sha256']


def prepare(dest, manifest, download):
    global child
    total = sum(f['size'] for f in manifest['files'])
    done = 0
    dest.mkdir(parents=True, exist_ok=True) if download else None
    if download:
        remaining = sum(max(0, f['size'] - (dest / f['name']).stat().st_size)
                        if (dest / f['name']).is_file() else
                        max(0, f['size'] - ((dest / (f['name'] + '.partial')).stat().st_size
                                          if (dest / (f['name'] + '.partial')).is_file() else 0))
                        for f in manifest['files'])
        if shutil.disk_usage(dest).free < remaining + 2 * 1024**3:
            raise RuntimeError('Not enough disk space: choose another disk (2 GB reserve required).')
    for entry in manifest['files']:
        name = entry['name']
        if Path(name).name != name:
            raise ValueError('Invalid manifest path')
        target = dest / name
        if target.is_symlink() or (dest / (name + '.partial')).is_symlink():
            raise ValueError('Symlinks are not supported for model files')
        emit('verifying', progress=done / total, detail=name)
        if not valid(target, entry):
            if not download:
                raise RuntimeError('Missing or invalid Qwen file: ' + name + '. Choose Download to repair into a separate folder.')
            part = dest / (name + '.partial')
            if part.exists() and part.stat().st_size >= entry['size']:
                if valid(part, entry):
                    part.replace(target)
                    done += entry['size']
                    continue
                part.unlink()
            if shutil.disk_usage(dest).free < entry['size'] - (part.stat().st_size if part.exists() else 0) + 2 * 1024**3:
                raise RuntimeError('Not enough disk space to download ' + name)
            url = f"https://huggingface.co/{manifest['repository']}/resolve/{manifest['revision']}/{name}"
            curl = str(Path(os.environ['SystemRoot']) / 'System32/curl.exe') if WINDOWS else '/usr/bin/curl'
            child = subprocess.Popen([curl, '--fail', '--location', '--silent',
                                      '--show-error', '--retry', '3', '--connect-timeout', '30',
                                      '--continue-at', '-', '--output', str(part), url],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **child_options())
            while child.poll() is None:
                size = part.stat().st_size if part.exists() else 0
                emit('downloading', progress=min(1, (done + size) / total), detail=name)
                time.sleep(0.5)
            if child.returncode:
                raise RuntimeError('Download interrupted (curl %s). Retry to resume.' % child.returncode)
            emit('verifying', progress=done / total, detail=name)
            if not valid(part, entry):
                part.unlink(missing_ok=True)
                raise RuntimeError('SHA-256 verification failed: ' + name + '. Retry download.')
            part.replace(target)
        done += entry['size']
    emit('verified', progress=1)


def serve(model, model_id="Qwen3.6-35B-A3B"):
    global child
    token = secrets.token_hex(32)
    env = dict(os.environ, COLI_API_KEY=token, COLI_ENGINE=str(ROOT / ('colibri/qwen36.exe' if WINDOWS else 'colibri/qwen36')),
               Q36_MAXT='32000', PYTHONUNBUFFERED='1', PYTHONDONTWRITEBYTECODE='1')
    if not WINDOWS:
        env['COLI_METAL'] = '1'
    logdir = Path(os.environ['LOCALAPPDATA']) / 'LlamaNest Connect/Logs' if WINDOWS else Path.home() / 'Library/Logs/LlamaNest Connect'
    logdir.mkdir(parents=True, exist_ok=True)
    logfile = logdir / ('bridge-' + secrets.token_hex(8) + '.log')
    settings = Path(os.environ['LOCALAPPDATA']) / 'LlamaNest Connect' if WINDOWS else Path.home() / 'Library/Application Support/LlamaNest Connect'
    settings.mkdir(parents=True, exist_ok=True)
    context_file = 'context-tokens-coder' if model_id == 'Qwen3-Coder-30B-A3B-Instruct' else 'context-tokens'
    env['LLAMANEST_CONTEXT_FILE'] = str(settings / context_file)
    port_setting = settings / 'ui-port'
    try:
        preferred_port = int(port_setting.read_text(encoding='ascii'))
        if 1024 <= preferred_port <= 65535:
            env['LLAMANEST_UI_PORT'] = str(preferred_port)
    except (OSError, ValueError):
        pass
    emit('starting')
    with tempfile.TemporaryDirectory(prefix='llamanest-connect-') as session, logfile.open('w') as log:
        port_file = Path(session) / 'port'
        os.chmod(logfile, 0o600)
        child = subprocess.Popen([sys.executable, str(ROOT / 'bridge_bootstrap.py'), str(port_file), str(ROOT / 'colibri/coli'), 'serve',
                                  '--model', str(model), '--host', '127.0.0.1', '--port', str(PORT),
                                  '--model-id', model_id, '--cors-origin', 'https://llamanest.vercel.app'],
                                 env=env, stdout=log, stderr=log, **child_options())
        # Ignore ambient HTTP proxies for the authenticated localhost probe.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            if child.poll() is not None:
                raise RuntimeError('Bridge stopped. See ' + str(logfile))
            try:
                port = int(port_file.read_text(encoding='ascii'))
                if not 1 <= port <= 65535:
                    raise ValueError('Invalid bridge port')
                req = urllib.request.Request(f'http://127.0.0.1:{port}/v1/models', headers={'Authorization': 'Bearer ' + token})
                with opener.open(req, timeout=2) as response:
                    if json.load(response).get('data'):
                        port_setting.write_text(str(port), encoding='ascii')
                        emit('ready', port=port, url=f'https://llamanest.vercel.app/colibri-web/#colibri-key={token}&colibri-port={port}')
                        child.wait()
                        raise RuntimeError('Bridge stopped. See ' + str(logfile))
            except (OSError, ValueError):
                time.sleep(0.5)
        raise RuntimeError('Bridge startup timed out. See ' + str(logfile))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['download', 'start'])
    parser.add_argument('folder', type=Path)
    parser.add_argument('--model', choices=tuple(MODEL_MANIFESTS), default='qwen36')
    args = parser.parse_args()
    contain_windows_processes()
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    manifest = model_manifest(args.model)
    prepare(args.folder, manifest, args.action == 'download')
    if args.action == 'download':
        emit('downloaded')
    else:
        serve(args.folder, manifest["model_id"])


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        emit('error', detail=str(error))
        stop()

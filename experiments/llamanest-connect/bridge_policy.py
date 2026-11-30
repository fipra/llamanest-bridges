"""Defence in depth for the trusted HTTP broker, separate from the native sandbox.

Python audit hooks constrain this broker's code paths. They are not an OS
sandbox and do not replace engine_guard's kernel-enforced restrictions.
"""
from pathlib import Path
import subprocess
import sys


def install(engine):
    engine = str(Path(engine).resolve())

    def local(host):
        if isinstance(host, bytes):
            host = host.decode('ascii', errors='replace')
        return host in ('127.0.0.1', '::1', 'localhost')

    def command(executable, arguments):
        # Windows audits the final command-line string, sometimes with a null
        # executable. Accept only the exact quoted guard path plus one integer.
        if isinstance(arguments, str):
            prefix = subprocess.list2cmdline([engine]) + ' '
            return (sys.platform == 'win32' and executable in (None, engine)
                    and arguments.startswith(prefix) and arguments[len(prefix):].isdigit())
        args = list(arguments) if isinstance(arguments, (tuple, list)) else []
        if executable and str(Path(executable).resolve()) == engine and len(args) == 2:
            return isinstance(args[1], str) and args[1].isdigit()
        return args in (["/usr/bin/memory_pressure"],
                        ["/usr/bin/open", "-a", "Activity Monitor"],
                        ["sysctl", "-n", "hw.memsize"],
                        ["/usr/sbin/sysctl", "-n", "hw.memsize"])

    def audit(event, args):
        if event in ('socket.connect', 'socket.sendto', 'socket.sendmsg'):
            raise PermissionError('Connect broker cannot initiate network connections')
        if event in ('socket.getaddrinfo', 'socket.gethostbyname', 'socket.gethostbyaddr'):
            if not local(args[0]):
                raise PermissionError('Connect broker cannot resolve external hostnames')
        if event == 'socket.bind':
            address = args[1]
            if not isinstance(address, tuple) or not local(address[0]):
                raise PermissionError('Connect broker may bind only to loopback')
        if event in ('subprocess.Popen', 'os.posix_spawn'):
            if not command(args[0], args[1]):
                raise PermissionError('Connect broker may launch only its protected engine and fixed diagnostics')
        if event in ('os.system', 'os.exec'):
            raise PermissionError('Shell and arbitrary program execution are disabled in Connect')

    sys.addaudithook(audit)

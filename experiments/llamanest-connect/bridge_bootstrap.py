"""Bind the bridge once, falling back to an OS-selected loopback port."""
import errno
import os
from pathlib import Path
import runpy
import socketserver
import sys
import tempfile

# The connector app is signed: imports must leave its resource seal intact.
sys.dont_write_bytecode = True


def install_binding(port_file):
    original = socketserver.TCPServer.server_bind

    def bind(server):
        # Only the Connect HTTP listener may choose an alternative port.
        if server.server_address != ('127.0.0.1', 48180):
            return original(server)
        preferred = os.environ.get('LLAMANEST_UI_PORT', '')
        if preferred.isdigit() and 1024 <= int(preferred) <= 65535:
            server.server_address = ('127.0.0.1', int(preferred))
        try:
            original(server)
        except OSError as error:
            if error.errno not in (errno.EADDRINUSE, errno.EACCES):
                raise
            server.server_address = ('127.0.0.1', 0)
            original(server)
        # Publish only after the socket is bound. No probe/release race.
        temporary = port_file.with_suffix('.tmp')
        temporary.write_text(str(server.server_address[1]), encoding='ascii')
        temporary.replace(port_file)
        print(f'Connect listening on http://127.0.0.1:{server.server_address[1]}', file=sys.stderr, flush=True)

    socketserver.TCPServer.server_bind = bind


if __name__ == '__main__':
    port_file = Path(sys.argv.pop(1))
    # coli's PID/stop files use the requested port before binding. Isolate them
    # per Connect instance so another bridge cannot overwrite or stop this one.
    tempfile.tempdir = str(port_file.parent)
    sys.argv.pop(0)
    sys.path.insert(0, str(Path(sys.argv[0]).resolve().parent))
    context_file = os.environ.get('LLAMANEST_CONTEXT_FILE')
    if context_file:
        import openai_server
        from context_control import install
        install(openai_server, context_file)
    install_binding(port_file)
    runpy.run_path(sys.argv[0], run_name='__main__')

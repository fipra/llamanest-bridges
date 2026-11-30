"""Exercise real OS binding and the worker handoff without loading model weights."""
import contextlib
import errno
from http.server import ThreadingHTTPServer
import importlib.util
import json
import os
from pathlib import Path
import socket
import socketserver
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import urllib.request

ROOT = Path(__file__).resolve().parent


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bootstrap = load('bridge_bootstrap')
worker = load('worker')


class PortBinding(unittest.TestCase):
    def setUp(self):
        # Restricted runners can still run the mocked binding coverage below.
        if self._testMethodName in ('test_actual_bind_falls_back_and_keeps_existing_listener',
                                    'test_worker_authenticates_selected_port_and_stops_only_its_child'):
            with socket.socket() as probe:
                try:
                    probe.bind(('127.0.0.1', 0))
                except OSError as error:
                    if error.errno in (errno.EPERM, errno.EACCES):
                        self.skipTest('Runner denies localhost listeners: ' + str(error))
                    raise

    def test_bootstrap_preserves_arguments_and_isolates_bridge_pid_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            script = root / 'coli'
            script.write_text('import json, sys, tempfile; print(json.dumps([sys.argv, tempfile.gettempdir()]))', encoding='utf-8')
            result = subprocess.run([sys.executable, str(ROOT / 'bridge_bootstrap.py'), str(root / 'port'),
                                     str(script), 'serve', '--model', 'folder with spaces'],
                                    capture_output=True, text=True, check=True)
            args, directory = json.loads(result.stdout)
            self.assertEqual(args, [str(script), 'serve', '--model', 'folder with spaces'])
            self.assertEqual(Path(directory), root)

    def test_binding_uses_os_fallback_only_for_conflicts_or_reserved_ports(self):
        for failure in (None, errno.EADDRINUSE, errno.EACCES):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as temp:
                port_file = Path(temp) / 'port'
                calls = []
                def original_bind(server):
                    calls.append(server.server_address)
                    if failure and len(calls) == 1:
                        raise OSError(failure, 'unavailable')
                    if server.server_address[1] == 0:
                        server.server_address = ('127.0.0.1', 52345)
                original = socketserver.TCPServer.server_bind
                try:
                    with patch.object(socketserver.TCPServer, 'server_bind', original_bind):
                        bootstrap.install_binding(port_file)
                        server = type('Server', (), {'server_address':('127.0.0.1', 48180)})()
                        socketserver.TCPServer.server_bind(server)
                        self.assertEqual(calls, [('127.0.0.1',48180)] + ([('127.0.0.1',0)] if failure else []))
                        self.assertEqual(int(port_file.read_text()), 52345 if failure else 48180)
                finally:
                    socketserver.TCPServer.server_bind = original

    def test_saved_ui_port_is_reused(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, LLAMANEST_UI_PORT='50321'):
            original = socketserver.TCPServer.server_bind
            try:
                with patch.object(socketserver.TCPServer, 'server_bind') as bind:
                    bootstrap.install_binding(Path(temp) / 'port')
                    server = type('Server', (), {'server_address':('127.0.0.1',48180)})()
                    socketserver.TCPServer.server_bind(server)
                    self.assertEqual(server.server_address, ('127.0.0.1',50321))
                    self.assertEqual((Path(temp) / 'port').read_text(), '50321')
            finally:
                socketserver.TCPServer.server_bind = original

    def test_actual_bind_falls_back_and_keeps_existing_listener(self):
        with tempfile.TemporaryDirectory() as temp, socket.socket() as occupied:
            try:
                occupied.bind(('127.0.0.1', 48180))
            except OSError:
                self.skipTest('Default port already occupied by an external process')
            occupied.listen()
            port_file = Path(temp) / 'port'
            original = socketserver.TCPServer.server_bind
            try:
                bootstrap.install_binding(port_file)
                with ThreadingHTTPServer(('127.0.0.1', 48180), None) as first, \
                        ThreadingHTTPServer(('127.0.0.1', 48180), None) as second:
                    self.assertNotEqual(first.server_port, 48180)
                    self.assertNotEqual(second.server_port, first.server_port)
                    self.assertEqual(int(port_file.read_text()), second.server_port)
                    self.assertEqual(first.server_address[0], '127.0.0.1')
                    with socket.create_connection(('127.0.0.1', 48180), timeout=2):
                        pass
            finally:
                socketserver.TCPServer.server_bind = original

    def test_unrelated_bind_errors_are_not_hidden(self):
        with tempfile.TemporaryDirectory() as temp:
            original = socketserver.TCPServer.server_bind
            try:
                with patch.object(socketserver.TCPServer, 'server_bind', side_effect=OSError(9, 'bad descriptor')):
                    bootstrap.install_binding(Path(temp) / 'port')
                    with self.assertRaisesRegex(OSError, 'bad descriptor'):
                        ThreadingHTTPServer(('127.0.0.1', 48180), None)
            finally:
                socketserver.TCPServer.server_bind = original

    def test_worker_authenticates_selected_port_and_stops_only_its_child(self):
        with tempfile.TemporaryDirectory() as temp, socket.socket() as occupied:
            # If already busy, exercise that real conflict without touching its owner.
            try:
                occupied.bind(('127.0.0.1', 48180))
                occupied.listen()
            except OSError:
                pass
            root = Path(temp)
            (root / 'colibri').mkdir()
            (root / 'bridge_bootstrap.py').write_bytes((ROOT / 'bridge_bootstrap.py').read_bytes())
            (root / 'context_control.py').write_bytes((ROOT / 'context_control.py').read_bytes())
            # This port-only fixture has no inference engine; the dedicated context
            # tests exercise the packaged API and watchdog over real HTTP.
            (root / 'colibri/openai_server.py').write_text("class Engine:\n def __init__(self, env=None): pass\nclass APIHandler:\n def do_GET(self): pass\n def do_POST(self): pass\n")
            (root / 'colibri/coli').write_text('''
import argparse, json, os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
p = argparse.ArgumentParser()
p.add_argument('action'); p.add_argument('--host'); p.add_argument('--port', type=int)
args, _ = p.parse_known_args()
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        ok = self.headers.get('Authorization') == 'Bearer ' + os.environ['COLI_API_KEY']
        self.send_response(200 if ok else 401); self.end_headers()
        self.wfile.write(json.dumps({'data':[{'id':'fixture'}]} if ok else {}).encode())
ThreadingHTTPServer((args.host, args.port), Handler).serve_forever()
''', encoding='utf-8')
            events = []
            def emit(state, **fields):
                events.append(dict(state=state, **fields))
                if state == 'ready':
                    port = fields['port']
                    self.assertNotEqual(port, 48180)
                    self.assertTrue(fields['url'].startswith('https://llamanest.vercel.app/colibri-web/'))
                    self.assertIn('&colibri-port=' + str(port), fields['url'])
                    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                    with self.assertRaises(urllib.error.HTTPError) as error:
                        opener.open(f'http://127.0.0.1:{port}/v1/models', timeout=2)
                    self.assertEqual(error.exception.code, 401)
                    worker.stop()
            # Keep test logs inside the fixture on both supported platforms.
            with patch.object(worker, 'ROOT', root), patch.object(worker, 'emit', emit), \
                    patch.object(Path, 'home', return_value=root), \
                    patch.dict(os.environ, LOCALAPPDATA=str(root)):
                try:
                    with self.assertRaises(SystemExit):
                        worker.serve(root)
                    self.assertEqual([e['state'] for e in events], ['starting', 'ready'])
                    self.assertIsNotNone(worker.child.poll())
                    first_port = events[-1]['port']
                    with self.assertRaises(SystemExit):
                        worker.serve(root)
                    self.assertEqual(events[-1]['port'], first_port)
                    self.assertIsNotNone(worker.child.poll())
                finally:
                    with contextlib.suppress(SystemExit):
                        worker.stop()


if __name__ == '__main__':
    unittest.main()

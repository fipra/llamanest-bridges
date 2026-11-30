"""Context persistence, authentication and a real HTTP/watchdog round trip."""
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import types
import unittest
import urllib.request
import urllib.error
from unittest.mock import patch

# Importing packaged modules must not modify the sealed Mac app.
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import context_control as control


class ContextControl(unittest.TestCase):
    def test_preferences_validate_and_persist(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'settings/context-tokens'
            self.assertEqual(control.read_context(path), 32000)
            for value in control.CHOICES:
                control.write_context(path, value)
                self.assertEqual(control.read_context(path), value)
            path.write_text('999999999999')
            self.assertEqual(control.read_context(path), 32000)

    def test_constructor_overrides_context_without_losing_other_environment(self):
        class Engine:
            def __init__(self, executable, model, cap=None, max_tokens=0, env=None, kv_slots=1, family=None):
                self.env = env
                if env['Q36_MAXT'] == '262144':
                    raise RuntimeError('allocation failed')
        class Handler:
            def do_GET(self): pass
            def do_POST(self): pass
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'context-tokens'
            control.write_context(path, 65536)
            api = types.SimpleNamespace(Engine=Engine, APIHandler=Handler)
            control.install(api, path)
            e = Engine('binary', 'model', env={'COLI_METAL': '1', 'Q36_MAXT': '32000'})
            self.assertEqual(e.env, {'COLI_METAL': '1', 'Q36_MAXT': '65536'})
            # A fresh connector sees a persisted high choice, and recovers if allocation fails.
            # Exercise recovery using a separate installation, as on a fresh process.
            api2 = types.SimpleNamespace(Engine=type('Engine', (), {'__init__': lambda self, executable, model, env=None: (_ for _ in ()).throw(RuntimeError('allocation failed'))}), APIHandler=type('Handler', (), {'do_GET': lambda self: None, 'do_POST': lambda self: None}))
            control.write_context(path, 262144)
            control.install(api2, path)
            with self.assertRaises(RuntimeError): api2.Engine('binary', 'model')
            self.assertEqual(control.read_context(path), 32000)

    def test_real_http_security_busy_rejection_and_watchdog_reload(self):
        packaged = os.environ.get('CONNECT_PACKAGED_SERVER')
        if not packaged:
            packaged = str(ROOT.parents[1] / 'release/LlamaNest Connect Beta.app/Contents/Resources/colibri/openai_server.py')
        source = Path(packaged)
        if not source.exists(): self.skipTest('packaged API unavailable')
        sys.path.insert(0, str(source.parent))
        spec = importlib.util.spec_from_file_location('context_test_api', source)
        api = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(api)
        api.ARCH = 'qwen36'
        class Engine:
            def __init__(self, executable='engine', model='model', cap=None, max_tokens=0, env=None, kv_slots=1, family=None):
                self.context_limit = int(env['Q36_MAXT'])
                self.max_tokens = self.context_limit
                self.alive = True
            def close(self): self.alive = False
        api.Engine = Engine
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'context-tokens'
            control.install(api, path)
            engine = api.Engine()
            try: server = api.APIServer(('127.0.0.1', 0), engine, 'qwen', 'test-key', 32000, [control.ORIGIN])
            except PermissionError: self.skipTest('socket binding restricted')
            server.context_limit = 32000
            server.keeps_engine = True
            stopping = threading.Event()
            serving = threading.Thread(target=server.serve_forever, daemon=True)
            watchdog = threading.Thread(target=api.keep_engine, args=(server, api.Engine, stopping), kwargs={'watch':0.01, 'grace':0, 'delays':(0.01,0.01)}, daemon=True)
            serving.start(); watchdog.start()
            url = 'http://127.0.0.1:%d/llamanest/context' % server.server_port
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            def request(value=None, token='test-key', origin=control.ORIGIN, host=None):
                headers={'Authorization':'Bearer '+token,'Origin':origin}
                if host: headers['Host']=host
                data = None if value is None else json.dumps({'context_tokens':value}).encode()
                req=urllib.request.Request(url, data=data, headers=headers)
                with opener.open(req, timeout=3) as response: return json.load(response)
            try:
                for options, status in [({'token':'wrong'},401),({'origin':'https://evil.example'},403),({'host':'evil.example'},403),({'value':True},400),({'value':1048576},400)]:
                    with self.assertRaises(urllib.error.HTTPError) as caught: request(**options)
                    self.assertEqual(caught.exception.code,status)
                server.scheduler.active=1
                with self.assertRaises(urllib.error.HTTPError) as caught: request(65536)
                self.assertEqual(caught.exception.code,409)
                self.assertTrue(engine.alive)
                self.assertFalse(path.exists())
                server.scheduler.active=0
                state=request(65536)
                self.assertTrue(state['restarting'])
                deadline=time.monotonic()+3
                while time.monotonic()<deadline:
                    state=request()
                    if not state['restarting']: break
                    time.sleep(0.01)
                self.assertEqual(state['context_tokens'],65536)
                self.assertFalse(state['restarting'])
                self.assertEqual(server.engine_restarts,1)
                self.assertEqual(server.api_key,'test-key')
                self.assertEqual(control.read_context(path),65536)
            finally:
                stopping.set(); watchdog.join(timeout=3)
                server.shutdown(); server.server_close(); serving.join(timeout=3)

if __name__ == '__main__': unittest.main()

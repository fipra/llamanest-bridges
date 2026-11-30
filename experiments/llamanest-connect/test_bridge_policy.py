import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent


class BrokerPolicy(unittest.TestCase):
    def test_broker_rejects_external_connections_dns_shells_and_nonlocal_binds(self):
        for action in ["socket.socket().connect(('203.0.113.1', 443))",
                       "socket.getaddrinfo('private.example.invalid', 443)",
                       "socket.socket().bind(('0.0.0.0', 0))",
                       "os.system('echo must-not-execute')",
                       "subprocess.run([sys.executable, '-c', 'print(123)'])"]:
            with self.subTest(action=action):
                program = f'''import sys, socket, os, subprocess
sys.path.insert(0, {str(ROOT)!r})
from bridge_policy import install
install({str(ROOT / 'colibri/engine-guard')!r})
try:
    {action}
except PermissionError as error:
    assert 'Connect' in str(error) or 'disabled in Connect' in str(error), str(error)
else:
    raise AssertionError('Operation was not blocked')
'''
                result = subprocess.run([sys.executable, '-c', program], capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_inference_environment_excludes_cloud_credentials_and_loader_injection(self):
        spec = importlib.util.spec_from_file_location('guard_test_worker', ROOT / 'worker.py')
        worker = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(worker)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'colibri').mkdir()
            (root / ('colibri/engine-guard.exe' if worker.WINDOWS else 'colibri/engine-guard')).touch()
            process = type('Stopped', (), {'poll':lambda self:1})()
            captured = {}
            def spawn(args, **kwargs):
                captured.update(kwargs['env'])
                return process
            with patch.object(worker, 'ROOT', root), patch.object(worker, 'emit'), \
                    patch.object(worker.subprocess, 'Popen', side_effect=spawn), \
                    patch.object(Path, 'home', return_value=root), \
                    patch.dict(os.environ, LOCALAPPDATA=str(root), AWS_SECRET_ACCESS_KEY='synthetic-secret',
                               HTTPS_PROXY='http://proxy.invalid', PYTHONPATH='untrusted',
                               DYLD_INSERT_LIBRARIES='untrusted', COLI_API_KEY='old-key'):
                with self.assertRaisesRegex(RuntimeError, 'Bridge stopped'):
                    worker.serve(root)
            for key in ('AWS_SECRET_ACCESS_KEY','HTTPS_PROXY','PYTHONPATH','DYLD_INSERT_LIBRARIES'):
                self.assertNotIn(key, captured)
            self.assertNotEqual(captured['COLI_API_KEY'], 'old-key')
            self.assertIn('engine-guard', captured['COLI_ENGINE'])

    def test_missing_guard_never_falls_back_to_unrestricted_engine(self):
        spec = importlib.util.spec_from_file_location('guard_missing_worker', ROOT / 'worker.py')
        worker = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(worker)
        with tempfile.TemporaryDirectory() as temp, patch.object(worker, 'ROOT', Path(temp)), \
                patch.object(worker.subprocess, 'Popen') as spawn:
            with self.assertRaisesRegex(RuntimeError, 'Protected engine launcher is missing'):
                worker.serve(Path(temp))
            spawn.assert_not_called()


if __name__ == '__main__':
    unittest.main()

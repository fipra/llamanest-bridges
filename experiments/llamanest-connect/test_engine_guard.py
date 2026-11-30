"""Native probes run against a synthetic engine, never real user documents."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class NativeGuard(unittest.TestCase):
    @unittest.skipUnless(os.environ.get('CONNECT_NATIVE_GUARD') and os.environ.get('CONNECT_GUARD_PROBE'),
                         'Requires compiled native launcher and synthetic engine')
    def test_os_denies_tcp_udp_ipv4_ipv6_and_child_network_but_keeps_model_and_pipes(self):
        suffix = '.exe' if sys.platform == 'win32' else ''
        with tempfile.TemporaryDirectory(prefix='connect-guard-') as temp:
            root = Path(temp)
            engine_dir = root / 'engine folder'
            engine_dir.mkdir()
            model_dir = root / 'model folder'
            model_dir.mkdir()
            (model_dir / 'fixture.safetensors').write_text('synthetic model fixture', encoding='utf-8')
            guard = engine_dir / ('engine-guard' + suffix)
            shutil.copy2(os.environ['CONNECT_NATIVE_GUARD'], guard)
            probe = engine_dir / ('qwen36' + suffix)
            shutil.copy2(os.environ['CONNECT_GUARD_PROBE'], probe)
            control = subprocess.run([str(probe)], capture_output=True, text=True, timeout=10)
            self.assertEqual(control.returncode, 11, 'Control runner already blocks network; cannot attribute the result to our guard: ' + control.stderr)
            result = subprocess.run([str(guard)], input='synthetic private prompt\n',
                env=dict(os.environ, SNAP=str(model_dir), COLI_API_KEY='synthetic-key-must-not-reach-engine'),
                capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), 'guard-probe:ok')
            self.assertEqual((model_dir / 'fixture.safetensors').read_text(), 'synthetic model fixture')


if __name__ == '__main__':
    unittest.main()

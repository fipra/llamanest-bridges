import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('worker', Path(__file__).with_name('worker.py'))
worker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)

class ModelValidation(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        data = b'verified checkpoint fixture'
        (self.root / 'weights').write_bytes(data)
        self.manifest = {'files': [{'name': 'weights', 'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()}]}
    def tearDown(self):
        self.temp.cleanup()
    def test_complete_model_emits_verified(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            worker.prepare(self.root, self.manifest, False)
        self.assertEqual(json.loads(out.getvalue().splitlines()[-1])['state'], 'verified')
    def test_same_size_corruption_is_rejected(self):
        path = self.root / 'weights'
        path.write_bytes(b'x' * path.stat().st_size)
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(RuntimeError, 'invalid Qwen'):
            worker.prepare(self.root, self.manifest, False)
    def test_symlink_is_rejected(self):
        (self.root / 'weights').rename(self.root / 'real')
        (self.root / 'weights').symlink_to(self.root / 'real')
        with self.assertRaisesRegex(ValueError, 'Symlinks'):
            worker.prepare(self.root, self.manifest, False)
    def test_manifest_cannot_escape_destination(self):
        self.manifest['files'][0]['name'] = '../weights'
        with self.assertRaisesRegex(ValueError, 'manifest path'):
            worker.prepare(self.root, self.manifest, False)

if __name__ == '__main__':
    unittest.main()

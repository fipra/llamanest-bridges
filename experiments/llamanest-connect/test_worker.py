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


class ModelChoices(unittest.TestCase):
    def test_catalog_is_revision_pinned_and_coder_contains_every_layer(self):
        scripts = Path(__file__).resolve().parents[2] / 'scripts'
        from unittest.mock import patch
        with patch.object(worker, 'ROOT', scripts):
            general = worker.model_manifest('qwen36')
            coder = worker.model_manifest('qwen-coder')
            with self.assertRaises(ValueError): worker.model_manifest('../private')
        self.assertNotEqual(general['model_id'], coder['model_id'])
        self.assertNotEqual(general['folder'], coder['folder'])
        self.assertRegex(coder['revision'], r'^[0-9a-f]{40}$')
        names = {f['name'] for f in coder['files']}
        self.assertTrue({f'model-{i:05}.safetensors' for i in range(48)} <= names)
        self.assertTrue({'model-globals.safetensors','config.json','qwen36_meta.json','tokenizer.json','chat_template.jinja','LICENSE'} <= names)
        for f in coder['files']:
            self.assertGreater(f['size'],0)
            self.assertRegex(f['sha256'],r'^[0-9a-f]{64}$')
        self.assertEqual(coder['license'],'Apache-2.0')

    def test_selected_coding_model_is_validated_and_served_under_its_own_name(self):
        from unittest.mock import patch
        scripts=Path(__file__).resolve().parents[2] / 'scripts'
        with patch.object(worker,'ROOT',scripts), patch.object(worker.sys,'argv',['worker','start','/model','--model','qwen-coder']), \
             patch.object(worker,'contain_windows_processes'), patch.object(worker.signal,'signal'), \
             patch.object(worker,'prepare') as prepare, patch.object(worker,'serve') as serve:
            worker.main()
        self.assertEqual(prepare.call_args.args[1]['id'],'qwen-coder')
        self.assertFalse(prepare.call_args.args[2])
        self.assertEqual(serve.call_args.args,(Path('/model'),'Qwen3-Coder-30B-A3B-Instruct'))


if __name__ == '__main__':
    unittest.main()

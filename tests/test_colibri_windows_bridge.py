import importlib.util
from pathlib import Path
import tempfile
import unittest
import zipfile
import hashlib
from unittest.mock import patch
import types

ROOT = Path(__file__).resolve().parents[1]

def module(name, filename):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / filename)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result

pack = module('bridge_package', 'package-colibri-web-windows.py')
launcher = module('bridge_launcher', 'colibri-web-windows.py')

class BridgeTests(unittest.TestCase):
    def test_bad_archive_hash_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / 'bad.zip'; file.write_bytes(b'bad')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                pack.build(file, Path(tmp) / 'result.zip')

    def test_rejects_traversal_before_extracting(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / 'malicious.zip'
            with zipfile.ZipFile(file, 'w') as z:
                z.writestr('../escape', 'bad')
            original = pack.ARCHIVE_SHA256
            try:
                pack.ARCHIVE_SHA256 = hashlib.sha256(file.read_bytes()).hexdigest()
                with self.assertRaisesRegex(ValueError, 'Unsafe archive'):
                    pack.build(file, Path(tmp) / 'result.zip')
                self.assertFalse((Path(tmp) / 'escape').exists())
            finally:
                pack.ARCHIVE_SHA256 = original

    def test_gateway_includes_engine_speed_in_usage(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'openai_server.py'
            path.write_text('return {"total_tokens": prompt + completion}', encoding='utf-8')
            pack.patch_usage(path)
            self.assertIn('"tokens_per_second": stats.get("tokens_per_second")', path.read_text(encoding='utf-8'))
            with self.assertRaises(ValueError):
                pack.patch_usage(path)

    def test_selects_supported_model_engines(self):
        with tempfile.TemporaryDirectory() as tmp:
            model = Path(tmp)
            (model / 'config.json').touch()
            (model / 'tokenizer.json').touch()
            for family in ('qwen36', 'inkling', 'deepseek_v4', 'deepseek_v41'):
                with self.subTest(family=family):
                    registry = types.SimpleNamespace(resolve_model=lambda _: types.SimpleNamespace(descriptor=types.SimpleNamespace(id=family)))
                    with patch.dict('sys.modules', {'family_registry': registry}):
                        if family == 'deepseek_v41':
                            with self.assertRaisesRegex(ValueError, 'non supportato'):
                                launcher.validate_model(model)
                        else:
                            self.assertEqual(launcher.validate_model(model), (model.resolve(), family))

    def test_missing_model_files_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, 'config.json'):
                launcher.validate_model(tmp)

if __name__ == '__main__': unittest.main()

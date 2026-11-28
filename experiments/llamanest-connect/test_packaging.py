"""Regression coverage for the actual packaged server's usage payload."""
import ast
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('package_windows', Path(__file__).with_name('package_windows.py'))
pack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pack)


def usage_function(source):
    tree = ast.parse(source)
    methods = [node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == 'usage']
    if len(methods) != 1:
        raise AssertionError('Expected one usage method')
    method = methods[0]
    method.decorator_list = []
    scope = {}
    exec(compile(ast.Module(body=[method], type_ignores=[]), '<usage>', 'exec'), scope)
    return scope['usage']


class SpeedMetrics(unittest.TestCase):
    def test_patch_rejects_changed_upstream(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'server.py'
            path.write_text('def usage(stats): return {}')
            with self.assertRaises(ValueError):
                pack.patch_usage(path)

    @unittest.skipUnless(os.environ.get('CONNECT_PACKAGED_SERVER'), 'Requires the built package')
    def test_packaged_server_preserves_measured_speed(self):
        usage = usage_function(Path(os.environ['CONNECT_PACKAGED_SERVER']).read_text(encoding='utf-8'))
        result = usage({'prompt_tokens': 100, 'completion_tokens': 25, 'tokens_per_second': 8.75})
        self.assertEqual(result, {'prompt_tokens': 100, 'completion_tokens': 25, 'total_tokens': 125, 'tokens_per_second': 8.75})
        self.assertIsNone(usage({'prompt_tokens': 2, 'completion_tokens': 0})['tokens_per_second'])

if __name__ == '__main__':
    unittest.main()

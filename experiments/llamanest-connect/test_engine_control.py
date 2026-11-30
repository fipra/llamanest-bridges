import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('engines', Path(__file__).with_name('engine_control.py'))
e = importlib.util.module_from_spec(spec)
spec.loader.exec_module(e)


def row(pid=10, parent=1, uid=501, command='/opt/colibri/qwen36 8', identity='Mon Nov 30 12:01:00 2026'):
    return dict(pid=pid, parent=parent, uid=uid, command=command, executable=command.split(' ',1)[0], identity=identity, memory_mb=24)


class EngineControl(unittest.TestCase):
    def setUp(self):
        platform = patch.object(e.sys, 'platform', 'darwin')
        platform.start()
        self.addCleanup(platform.stop)

    def test_mac_spaces_and_start_identity(self):
        result = e.mac_rows(' 10 1 501 Mon Nov 30 12:01:00 2026 24576 /Applications/LlamaNest Beta.app/Contents/Resources/colibri/qwen36 8\n')
        self.assertEqual(result[0]['identity'], 'Mon Nov 30 12:01:00 2026')
        self.assertEqual(result[0]['memory_mb'], 24)
        self.assertEqual(e.engine_name('/Applications/LlamaNest Beta.app/Contents/Resources/colibri/qwen36'), 'qwen36')

    def test_only_executables_not_arguments(self):
        for command in ('/bin/echo /opt/qwen36', '/usr/bin/python3 foo.py qwen36', '/bin/zsh -c /opt/colibri/qwen36'):
            item=row(command=command)
            self.assertEqual(e.selected([item],501,[]),[])
        self.assertEqual(e.engine_name(r'C:\Program Files\Colibri\qwen36.exe', True), 'qwen36')

    def test_current_tree_and_other_user(self):
        rows = [row(10), row(11, 10, command='/usr/bin/python bridge.py'), row(12, 11), row(13, uid=502), row(14)]
        result = e.selected(rows, 501, [10])
        self.assertEqual([(r['pid'], r['current']) for r in result], [(10, True), (12, True), (14, False)])

    def test_rejects_current_recycled_and_arbitrary_pids(self):
        for rows, identity, protected in [([row()], 'different start', []), ([row()], row()['identity'], [10]), ([row(command='/bin/zsh')], row()['identity'], []), ([row(uid=502)], row()['identity'], [])]:
            with patch.object(e, 'inventory', return_value=(rows, 501)), patch.object(e.os, 'kill') as kill:
                with self.assertRaises(ValueError):
                    e.stop_engine(10, identity, protected)
                kill.assert_not_called()

    def test_stops_only_selected_engine_without_process_group(self):
        with patch.object(e.sys, 'platform', 'darwin'), patch.object(e, 'inventory', return_value=([row(),row(20)], 501)), patch.object(e.os, 'kill') as kill:
            self.assertTrue(e.stop_engine(10, row()['identity'], [])['requested'])
            kill.assert_called_once_with(10, e.signal.SIGTERM)

    def test_colibri_stops_its_own_broker_to_prevent_restart(self):
        engine=row(10,parent=20)
        broker=row(20,command='/usr/bin/python3 /Applications/Connect.app/colibri/coli serve --model /model')
        with patch.object(e,'inventory',return_value=([engine,broker],501)),patch.object(e.os,'kill') as kill:
            e.stop_engine(10,engine['identity'],[])
            kill.assert_called_once_with(20,e.signal.SIGTERM)
        broker['command']='/usr/bin/python3 unrelated.py'
        with patch.object(e,'inventory',return_value=([engine,broker],501)),patch.object(e.os,'kill') as kill:
            e.stop_engine(10,engine['identity'],[])
            kill.assert_called_once_with(10,e.signal.SIGTERM)

    def test_windows_pins_handle_and_checks_creation_before_kill(self):
        item=row(command=r'C:\Colibri\qwen36.exe',identity='1234567890')
        with patch.object(e.sys, 'platform', 'win32'), patch.object(e, 'inventory', return_value=([item], None)), patch.object(e.subprocess, 'CREATE_NO_WINDOW', 0, create=True), patch.object(e.subprocess, 'run') as run:
            e.stop_engine(10, item['identity'], [])
            command=run.call_args.args[0][-1]
            self.assertLess(command.index('$p.Handle'),command.index('StartTime'))
            self.assertLess(command.index('StartTime'),command.index('$p.Kill()'))
            self.assertNotIn('taskkill',command)

    def test_packages_include_helper_and_five_languages(self):
        import json
        root=Path(__file__).parent
        for name in ('package.py','package_windows.py'):
            self.assertIn('engine_control.py',(root/name).read_text())
        strings=json.loads((root/'strings.json').read_text())
        for key, values in strings.items():
            self.assertEqual(len(values),5,key)

if __name__ == '__main__':
    unittest.main()

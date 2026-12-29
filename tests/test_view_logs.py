import pathlib
import tempfile
import unittest

from view_logs import read_lines


class ViewLogsTests(unittest.TestCase):
    def test_tail_utf8_and_partial_line(self):
        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d)/'log'
            prefix = 'first\n中文频道\n第三行\n'.encode('utf-8')
            pending = '第四行'.encode('utf-8')
            path.write_bytes(prefix+pending[:4])
            lines, offset = read_lines(path, last=2)
            self.assertEqual([x.decode('utf-8').strip() for x in lines], ['中文频道', '第三行'])
            self.assertEqual(offset, len(prefix))
            with path.open('ab') as f:
                f.write(pending[4:]+b'\n')
            lines, offset = read_lines(path, offset)
            self.assertEqual(lines, [pending+b'\n'])
            self.assertEqual(offset, path.stat().st_size)

    def test_legacy_manual_launchers_use_project_interpreter(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        for name in ('collect.cmd','stop.cmd','view_logs.cmd','epg/enable_auto_epg.cmd',
                     'epg/disable_auto_epg.cmd','epg/import_mce.cmd','epg/prepare_and_import.cmd',
                     'epg/prepare_mce.cmd','epg/update.cmd'):
            text = (root/name).read_text(encoding='ascii')
            self.assertIn('project_python.cmd', text, name)
            self.assertNotIn('-Tail', text, name)

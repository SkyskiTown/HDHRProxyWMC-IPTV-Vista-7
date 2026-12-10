import datetime as dt
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'epg'))
from legacy_compat import parse_iso, unlink_if_exists, remove_prefix, vista_backend
import auto_epg as auto
from vista_native import import_native

class VistaCompatibilityTests(unittest.TestCase):
    def test_iso_timestamps(self):
        self.assertEqual(parse_iso('2026-12-10T12:15'),dt.datetime(2026,12,10,12,15))
        self.assertEqual(parse_iso('2026-12-10T12:15:30.123Z'),dt.datetime(2026,12,10,12,15,30,123000,dt.timezone.utc))
        self.assertEqual(parse_iso('2026-12-10T20:15:00+08:00').astimezone(dt.timezone.utc),dt.datetime(2026,12,10,12,15,tzinfo=dt.timezone.utc))
        with self.assertRaises(ValueError): parse_iso('invalid')
    def test_unlink_prefix(self):
        with tempfile.TemporaryDirectory() as d:
            f=pathlib.Path(d)/'x'
            unlink_if_exists(f)
            f.write_text('x'); unlink_if_exists(f)
            self.assertFalse(f.exists())
        self.assertEqual(remove_prefix('!MCLineup!abc','!MCLineup!'),'abc')
        self.assertEqual(remove_prefix('abc','!MCLineup!'),'abc')
    def test_native_unattended_import_blocked(self):
        with self.assertRaisesRegex(RuntimeError,'manual review'):
            import_native('vista_ehepg',{},None,{},True,None,{})
    def test_scheduler_does_not_write_vista_database(self):
        state={'enabled':True,'approved_lineup':'line'}
        with patch.object(auto,'vista_backend',return_value='vista_ehepg'), patch.object(auto,'require_admin'), patch.object(auto,'identity',return_value='line'), patch.object(auto,'save'), patch.object(auto,'log'), patch.object(auto,'run_worker') as worker:
            auto.import_pending(state)
            worker.assert_not_called()
            self.assertIn('import_retry_after_slot',state)

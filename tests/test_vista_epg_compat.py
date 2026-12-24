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

    def test_native_mxf_and_ehepg_exports(self):
        import xml.etree.ElementTree as ET
        import prepare_mce_v20 as v20
        from vista_native import validate_vista_xml
        lineup=[dict(GuideNumber='2.1',GuideName='测试频道',ScannedCallSign='H0201',
                     VirtualMajor=2,VirtualMinor=1,PhysicalChannel=14),
                dict(GuideNumber='2.2',GuideName='No guide',ScannedCallSign='H0202',
                     VirtualMajor=2,VirtualMinor=2,PhysicalChannel=14)]
        root=ET.fromstring('<tv><channel id="m3u-2.1"><display-name>测试频道</display-name></channel>'
                           '<channel id="m3u-2.2"><display-name>No guide</display-name></channel>'
                           '<programme channel="m3u-2.1" start="20300101000000 +0000" stop="20300101003000 +0000"><title>测试节目</title></programme></tv>')
        for backend in ('vista_tv_pack','vista_ehepg'):
            with self.subTest(backend=backend), tempfile.TemporaryDirectory() as d:
                out=pathlib.Path(d); target=out/'test.mxf'
                with patch.object(v20,'OUT',out):
                    summary=v20.generate_mxf(root,lineup,target,backend=backend)
                self.assertTrue(summary['native_guide_validated'])
                self.assertEqual(summary['mxf_services'],2)
                self.assertEqual(summary['mxf_dummy_services'],0)
                self.assertEqual(summary['mxf_schedule_entries'],1)
                self.assertEqual(summary['guide_backend'],backend)
                self.assertNotIn('mxf_names_fixed',summary)
                self.assertTrue(target.exists())
                if backend=='vista_ehepg':
                    legacy=out/'TH67_AutoMatch_V20.vista.xml'
                    self.assertTrue(legacy.exists())
                    self.assertGreater(validate_vista_xml(legacy,lineup,root),0)
                    tree=ET.parse(legacy)
                    tree.find('./scheduleEntries/ses/se').set('d','1')
                    tree.write(str(legacy),encoding='utf-8')
                    with self.assertRaises(ValueError):
                        validate_vista_xml(legacy,lineup,root)

    @unittest.skipUnless(sys.platform=='win32','Windows NLS API')
    def test_windows_chinese_conversion_abi(self):
        import update_epg
        self.assertEqual(update_epg.simplified('電視臺'),'电视台')
        self.assertEqual(update_epg.simplified('新聞'),'新闻')

import datetime as dt
import json
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'epg'))
import auto_epg as auto
from hdhr_proxy.discovery import DiscoveryServer
from hdhr_proxy.hardware import hw_encoder_args

class QualityTests(unittest.TestCase):
    def test_tuner_software_source_rate(self):
        server=Mock(output_codec='h264',force_vista_mode=False)
        server._bitrate_to_bps=lambda value: DiscoveryServer._bitrate_to_bps(server,value)
        server._resolve_hw_encoder.return_value=None
        args=DiscoveryServer._video_encoder_args(server,'8000k')
        self.assertNotIn('-r',args)
        self.assertEqual(args[args.index('-level:v')+1],'4.2')
        self.assertEqual(args[args.index('-preset')+1],'veryfast')
        self.assertIn('1920x1080',args)
        server.force_vista_mode=True; server.output_codec='mpeg2video'
        self.assertIn('30000/1001',DiscoveryServer._video_encoder_args(server,'2500k'))
    def test_hardware_presets(self):
        for encoder,preset in [('h264_qsv','fast'),('h264_nvenc','p3'),('h264_amf','balanced')]:
            args=hw_encoder_args(encoder,'8000k','1920x1080','16000k',level='4.2',source_rate=True)
            self.assertNotIn('-r',args); self.assertIn(preset,args)

class AutoTests(unittest.TestCase):
    def test_initialize_confirmation_ok(self):
        for answer, accepted in [('ok', True), ('OK', True), (' Ok ', True),
                                 ('verified', False), ('yes', False), ('no', False), ('', False)]:
            with self.subTest(answer=answer):
                state = {}
                with patch.object(auto, 'require_admin'), patch.object(auto, 'identity'), patch.object(auto, 'save'), patch.object(auto, 'refresh'), patch.object(auto, 'import_pending'), patch.object(auto, 'log'), patch('builtins.input', return_value=answer) as confirm:
                    self.assertEqual(auto.initialize(state), 0 if accepted else 1)
                    self.assertEqual(state['enabled'], accepted)
                    confirm.assert_called_once_with('Type OK only if guide is correct: ')

    def test_slots(self):
        self.assertEqual(auto.slot(dt.datetime(2026,11,25,0,14)),'2026-11-24T18:15')
        self.assertEqual(auto.slot(dt.datetime(2026,11,25,0,15)),'2026-11-25T00:15')
        self.assertEqual(auto.slot(dt.datetime(2026,11,25,12,45)),'2026-11-25T12:15')
    def test_lock(self):
        with tempfile.TemporaryDirectory() as d, patch.object(auto,'BASE',pathlib.Path(d)):
            with auto.job_lock():
                with self.assertRaises(auto.Busy):
                    with auto.job_lock(): pass
            with auto.job_lock(): pass
    def test_no_duplicate_or_changed_lineup(self):
        with patch.object(auto,'require_admin'),patch.object(auto,'identity',return_value='line'),patch.object(auto,'input_key',return_value='key'),patch.object(auto,'log'),patch.object(auto,'save'),patch.object(auto,'run_worker') as worker:
            auto.import_pending({'enabled':True,'approved_lineup':'line','imported_input':'key'})
            auto.import_pending({'enabled':True,'approved_lineup':'old'})
            auto.import_pending({'enabled':True,'approved_lineup':'line','inflight':{'mxf':'old'}})
            worker.assert_not_called()
    def test_busy_defers_before_prepare(self):
        with patch.object(auto,'require_admin'),patch.object(auto,'identity',return_value='line'),patch.object(auto,'input_key',return_value='key'),patch.object(auto,'log'),patch.object(auto.v21,'check_windows_processes',side_effect=RuntimeError('busy')),patch.object(auto,'run_worker') as worker:
            auto.import_pending({'enabled':True,'approved_lineup':'line'})
            worker.assert_not_called()
    def test_import_state_on_success_and_failure(self):
        with tempfile.TemporaryDirectory() as d:
            base=pathlib.Path(d); (base/'mce_v20').mkdir(); (base/'mce_v21').mkdir()
            mxf=base/'test.mxf'; mxf.write_bytes(b'test'); digest=auto.v21.digest_file(mxf)
            (base/'mce_v20'/'summary_v20.json').write_text(json.dumps({'mxf_ready':True,'lineup_identity_sha256':'line'}))
            result=base/'mce_v21'/'summary_v21.json'
            state={'enabled':True,'approved_lineup':'line'}
            def client(automatic,before_import,match):
                self.assertTrue(match)
                before_import(); self.assertTrue(json.loads((base/'state.json').read_text())['inflight'])
                result.write_text(json.dumps({'result':'client_returned_zero_guide_not_yet_verified','mxf_sha256':digest})); return 0
            def bad_client(automatic,before_import,match):
                self.assertFalse(match)
                before_import(); result.write_text('{}'); return 1
            with patch.object(auto,'BASE',base),patch.object(auto,'STATE',base/'state.json'),patch.object(auto,'MXF',mxf),patch.object(auto,'require_admin'),patch.object(auto,'identity',return_value='line'),patch.object(auto,'input_key',return_value='key'),patch.object(auto,'log'),patch.object(auto,'run_worker'),patch.object(auto.v21,'check_windows_processes'),patch.object(auto.v21,'main',side_effect=client):
                auto.import_pending(state); self.assertEqual(state['imported_input'],'key'); self.assertIsNone(state['inflight'])
            mxf.write_bytes(b'new')
            state={'enabled':True,'approved_lineup':'line','imported_mxf':digest}
            with patch.object(auto,'BASE',base),patch.object(auto,'STATE',base/'state.json'),patch.object(auto,'MXF',mxf),patch.object(auto,'require_admin'),patch.object(auto,'identity',return_value='line'),patch.object(auto,'input_key',return_value='new'),patch.object(auto,'log'),patch.object(auto,'run_worker'),patch.object(auto.v21,'check_windows_processes'),patch.object(auto.v21,'main',side_effect=bad_client):
                with self.assertRaises(RuntimeError): auto.import_pending(state)
                self.assertTrue(state['inflight']); self.assertNotIn('imported_input',state)

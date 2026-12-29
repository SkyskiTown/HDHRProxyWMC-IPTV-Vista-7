import os
import pathlib
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'epg'))
import mxf_names
import win7_job
import win7_preflight
import unified_runtime


class Win7CompatibilityTests(unittest.TestCase):
    def test_job_policy(self):
        for flags, expected in [(None,'new'),(0,'reject'),(0x2000,'reuse'),
                                (0x2800,'reuse'),(0x0800,'breakaway'),
                                (0x1000,'breakaway'),(0x3000,'breakaway')]:
            with self.subTest(flags=flags):
                self.assertEqual(win7_job.policy(flags),expected)

    def test_reject_unprotected_job_before_proxy_start(self):
        with patch.object(win7_job,'legacy_windows',return_value=True), patch.object(win7_job,'current_job_flags',return_value=0):
            with self.assertRaises(RuntimeError):
                win7_job.legacy_launcher(ROOT/'unified_runtime.py',unified_runtime.logger)
            with self.assertRaises(RuntimeError):
                unified_runtime.own_process_tree()

    def test_existing_protected_job_is_not_nested(self):
        with patch.object(win7_job,'legacy_windows',return_value=True), patch.object(win7_job,'current_job_flags',return_value=0x2000):
            self.assertIsNone(unified_runtime.own_process_tree())

    def test_breakaway_waits_for_child(self):
        with patch.object(win7_job,'legacy_windows',return_value=True), patch.object(win7_job,'current_job_flags',return_value=0x0800), patch.dict(os.environ,{},clear=True), patch.object(win7_job.subprocess,'CREATE_NO_WINDOW',0x08000000,create=True), patch.object(win7_job.subprocess,'Popen') as spawn:
            spawn.return_value.wait.return_value=7
            self.assertEqual(win7_job.legacy_launcher(ROOT/'unified_runtime.py',unified_runtime.logger),7)
            self.assertEqual(spawn.call_args.kwargs['creationflags'],0x09000000)
            self.assertEqual(spawn.call_args.kwargs['env'][win7_job.PARENT_ENV],str(os.getpid()))

    def test_mxf_prefix_preserves_channel_uid(self):
        root=ET.fromstring('<MXF><Services><Service id="s1" uid="!Service!EPG123_7" name="News"/></Services><Lineups><Lineup uid="!MCLineup!test"><channels><Channel uid="!Channel!test!7_2_1" matchName="OC:2:1" service="s1" number="2" subNumber="1"/></channels></Lineup></Lineups></MXF>')
        slots,refs=mxf_names.index(root)
        self.assertEqual(slots['OC:2:1'].get('uid'),'!Service!EPG123_7')
        self.assertEqual(refs['OC:2:1'][0].get('uid'),'!Channel!test!7_2_1')

    def test_preflight_rejects_mismatched_versions(self):
        with tempfile.TemporaryDirectory() as directory:
            a=pathlib.Path(directory)/'ffmpeg.exe';b=pathlib.Path(directory)/'ffprobe.exe'
            a.touch();b.touch()
            with patch.object(win7_preflight,'run',side_effect=['ffmpeg version 7.0.1','ffprobe version 8.0']):
                with self.assertRaisesRegex(RuntimeError,'same build'):
                    win7_preflight.validate_pair(a,b)

    def test_preflight_accepts_exact_release_and_gyan_essentials(self):
        with tempfile.TemporaryDirectory() as directory:
            a=pathlib.Path(directory)/'ffmpeg.exe';b=pathlib.Path(directory)/'ffprobe.exe'
            a.touch();b.touch()
            h264='{"streams":[{"codec_type":"video","codec_name":"h264"},{"codec_type":"audio","codec_name":"ac3"}]}'
            mpeg2='{"streams":[{"codec_type":"video","codec_name":"mpeg2video"},{"codec_type":"audio","codec_name":"ac3"}]}'
            for version in ('7.0.1', '7.0.1-essentials_build-www.gyan.dev'):
                with self.subTest(version=version), patch.object(win7_preflight,'run',side_effect=[
                        'ffmpeg version '+version+' Copyright',
                        'ffprobe version '+version+' Copyright','',h264,'',mpeg2]) as run:
                    self.assertEqual(win7_preflight.validate_pair(a,b),version)
                    self.assertEqual(run.call_count,6)
                    self.assertIn('libx264',run.call_args_list[2][0][1])
                    self.assertIn('mpeg2video',run.call_args_list[4][0][1])

    def test_preflight_rejects_unapproved_release_or_build_suffix(self):
        with tempfile.TemporaryDirectory() as directory:
            a=pathlib.Path(directory)/'ffmpeg.exe';b=pathlib.Path(directory)/'ffprobe.exe'
            a.touch();b.touch()
            for version in ('7.0', '7.0.10', '7.0.1-rc1',
                            '7.0.1-full_build-www.gyan.dev',
                            '7.0.1-essentials_build-www.gyan.dev-extra'):
                with self.subTest(version=version), patch.object(win7_preflight,'run',side_effect=[
                        'ffmpeg version '+version,'ffprobe version '+version]) as run:
                    with self.assertRaisesRegex(RuntimeError,'requires FFmpeg/FFprobe version'):
                        win7_preflight.validate_pair(a,b)
                    self.assertEqual(run.call_count,2)

    def test_preflight_rejects_different_builds_of_same_release(self):
        with tempfile.TemporaryDirectory() as directory:
            a=pathlib.Path(directory)/'ffmpeg.exe';b=pathlib.Path(directory)/'ffprobe.exe'
            a.touch();b.touch()
            with patch.object(win7_preflight,'run',side_effect=[
                    'ffmpeg version 7.0.1-essentials_build-www.gyan.dev',
                    'ffprobe version 7.0.1']) as run:
                with self.assertRaisesRegex(RuntimeError,'same build'):
                    win7_preflight.validate_pair(a,b)
                self.assertEqual(run.call_count,2)

    def test_preflight_does_not_skip_codec_validation_for_gyan(self):
        with tempfile.TemporaryDirectory() as directory:
            a=pathlib.Path(directory)/'ffmpeg.exe';b=pathlib.Path(directory)/'ffprobe.exe'
            a.touch();b.touch()
            version='7.0.1-essentials_build-www.gyan.dev'
            with patch.object(win7_preflight,'run',side_effect=[
                    'ffmpeg version '+version,'ffprobe version '+version,
                    '', '{"streams":[{"codec_type":"video","codec_name":"h264"}]}']):
                with self.assertRaisesRegex(RuntimeError,'MPEG-TS smoke test failed'):
                    win7_preflight.validate_pair(a,b)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg pair not on PATH')
    def test_actual_mpegts_smoke(self):
        self.assertTrue(win7_preflight.validate_pair(shutil.which('ffmpeg'),shutil.which('ffprobe'),required_version=None))

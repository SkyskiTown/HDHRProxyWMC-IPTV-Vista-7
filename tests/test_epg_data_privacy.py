import csv
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EPG = ROOT / 'epg'
DATA = ('mapping_1959.csv','initial_matches.csv','id_overrides.csv','source_preferences.csv',
        'verified_backups.json','shandong_targets.json','short_targets.json','supplement_targets.json','timezone_policy.json')

class EpgDataPrivacyTest(unittest.TestCase):
    def test_mapping_integrity(self):
        with (EPG/'mapping_1959.csv').open(encoding='utf-8-sig',newline='') as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 1959)
        self.assertEqual(len({r['原始频道号'] for r in rows}), 1959)

    def test_reviewed_data_only_contains_guide_urls(self):
        for name in DATA:
            with self.subTest(name=name):
                s = (EPG/name).read_text(encoding='utf-8-sig')
                self.assertNotRegex(s, r'(?i)\.m3u8|(?:rtsp|rtmp|udp|rtp|mms)://|https?://[^/\s]+@')
                for url in re.findall(r'https?://[^\s"\'<>),;\\]+',s):
                    self.assertRegex(url, r'^https://epg\.pw/(?:last/\d+\.html|areas/[a-z]+\.html)$')

    def test_no_actual_playlist_or_runtime_config(self):
        self.assertFalse((ROOT/'config.json').exists())
        self.assertFalse(any((ROOT/'playlists').glob('*.m3u')))
        self.assertFalse(any((ROOT/'playlists').glob('*.m3u8')))
        cfg = json.loads((ROOT/'config.example.json').read_text(encoding='utf-8'))
        self.assertFalse(cfg.get('m3u_url'))
        self.assertFalse(cfg.get('xmltv_url'))

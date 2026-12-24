"""Regression coverage for the December 17 fork integration."""
import json
import os
import tempfile
import unittest
import xml.etree.ElementTree as ET
from unittest import mock

from hdhr_proxy.config import Config, ConfigError
from hdhr_proxy import discovery as d
from hdhr_proxy.channel_layout import MAX_MINOR
from hdhr_proxy.m3u_parser import M3UChannel, build_lineup, rewrite_jiotv_hls
from hdhr_proxy.xmltv import load_xmltv
from main import load_playlist_sources


def channels(count):
    result = []
    for i in range(count):
        ch = M3UChannel()
        ch.name = ch.tvg_id = 'channel{}'.format(i)
        ch.url = 'http://example.invalid/{}'.format(i)
        result.append(ch)
    return result


def identity(rows):
    return {r['GuideName']: (r['GuideNumber'], r['PhysicalChannel'], r['ProgramNumber'],
                            r['Frequency'], r['ScannedCallSign']) for r in rows}


class Dec17Integration(unittest.TestCase):
    def test_pool_threshold_and_large_lineup(self):
        for n, maximum in ((736,16),(737,11),(1052,16),(1088,16),(1089,17),(1959,29),(2539,38)):
            with self.subTest(n=n):
                rows, mapping = build_lineup(channels(n), 'http://localhost', atsc_expand_rf=True)
                rf = {}
                for row in rows:
                    key = row['PhysicalChannel']
                    rf[key] = rf.get(key, 0) + 1
                self.assertEqual(len(mapping),n)
                self.assertEqual(max(rf.values()),maximum)
                self.assertEqual(len(rf),46 if n <= 736 else 68)
                self.assertEqual(len({r['Frequency'] for r in rows}),len(rf))
                self.assertLessEqual(max(rf.values()),MAX_MINOR)

    def test_expansion_migrates_saved_v1_without_renumbering(self):
        cs = channels(737)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp,'layout.json')
            def build(items, expand=False):
                return build_lineup(items,'http://localhost',stable_layout_path=path,
                                    stable_device_id='104FFFFF',atsc_expand_rf=expand)[0]
            old = identity(build(cs[:-1]))
            with open(path) as f:
                self.assertEqual(json.load(f)['version'],1)
            upgraded = identity(build(cs,True))
            self.assertEqual({k:upgraded[k] for k in old},old)
            self.assertNotIn(upgraded[cs[-1].name][1],range(14,60))
            with open(path) as f:
                self.assertEqual(json.load(f)['version'],2)
            self.assertEqual(identity(build(cs[::-1])),upgraded)
            self.assertEqual(identity(build(cs[-1:])),{cs[-1].name:upgraded[cs[-1].name]})
            self.assertEqual(identity(build(cs)),upgraded)

    def test_discovery_strings_are_length_delimited(self):
        server = d.DiscoveryServer('104FFFFF','http://127.0.0.1:5004',1)
        sock = mock.Mock()
        req = d._seal_frame(d.HDHR_TYPE_DISCOVER_REQ,b'')
        server._handle_hdhr_legacy_request(sock,req,('127.0.0.1',65001))
        msg,_ = sock.sendto.call_args[0]
        typ,tags = d._parse_frame(msg)
        self.assertEqual(typ,d.HDHR_TYPE_DISCOVER_RPY)
        self.assertEqual(tags[d.HDHR_TAG_DEVICE_AUTH_STR],[b'virtual'])
        self.assertEqual(tags[d.HDHR_TAG_BASE_URL],[b'http://127.0.0.1:5004'])
        self.assertEqual(tags[d.HDHR_TAG_LINEUP_URL],[b'http://127.0.0.1:5004/lineup.json'])
        self.assertTrue(d._encode_string_tlv(d.HDHR_TAG_GETSET_NAME,'name').endswith(b'\x00'))

    def test_export_stub_not_a_guide_match(self):
        cs = channels(3)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp,'guide.xml')
            with open(path,'w',encoding='utf8') as f:
                f.write('<tv><channel id="channel0"><display-name>Channel 0</display-name><lcn>old</lcn></channel><programme channel="channel0" start="20261224000000 +0000" stop="20261224010000 +0000"><title>Test</title></programme></tv>')
            data = load_xmltv(path,None,{'2.1':cs[0],'2.2':cs[1],'2.3':cs[2]},include_unmatched=True)
            self.assertEqual(data.matched_ids,{'channel0'})
            internal = ET.fromstring(data.filtered_xml)
            self.assertEqual(len(internal.findall('channel')),1)
            self.assertEqual(internal.find('channel/lcn').text,'old')
            export = ET.fromstring(data.export_xml)
            self.assertEqual({n.get('id'):n.find('lcn').text for n in export.findall('channel')},
                             {'channel0':'2.1','channel1':'2.2','channel2':'2.3'})
            self.assertEqual(len(export.findall('programme')),1)
            self.assertEqual(list(export)[-1].tag,'programme')
            without = load_xmltv(path,None,{'2.1':cs[0],'2.2':cs[1]})
            self.assertEqual(len(ET.fromstring(without.export_xml).findall('channel')),1)

    def test_multi_source_order_and_opt_in_url_rewrite(self):
        cfg = Config()
        cfg.m3u_url = 'https://example.invalid/master'
        cfg.m3u_files = ['a.m3u','b.m3u']
        cfg.m3u_urls = ['https://example.invalid/other']
        cs = channels(4)
        cs[0].url = 'https://example.invalid/live/mpd/123?token=x'
        with mock.patch('main.M3UParser.parse_file',side_effect=[[cs[1]],[cs[2]]]), mock.patch('main.M3UParser.parse_url',side_effect=[[cs[0]],[cs[3]]]):
            self.assertEqual(load_playlist_sources(cfg),cs)
        self.assertEqual(cs[0].url,'https://example.invalid/live/mpd/123?token=x')
        cfg.jiotv_hls_rewrite = True
        with mock.patch('main.M3UParser.parse_file',side_effect=[[cs[1]],[cs[2]]]), mock.patch('main.M3UParser.parse_url',side_effect=[[cs[0]],[cs[3]]]):
            self.assertEqual(load_playlist_sources(cfg)[0].url,'https://example.invalid/live/123.m3u8?token=x')
        self.assertEqual(rewrite_jiotv_hls('https://example.invalid/ordinary.mpd'),'https://example.invalid/ordinary.mpd')
        with self.assertRaises(ConfigError):
            cfg.m3u_files = 'invalid'
            cfg.validate()

    def test_multisource_failure_aborts(self):
        cfg = Config()
        cfg.m3u_files = ['first','second']
        with mock.patch('main.M3UParser.parse_file',side_effect=[channels(1), OSError('unavailable')]):
            with self.assertRaises(OSError):
                load_playlist_sources(cfg)

if __name__ == '__main__':
    unittest.main()

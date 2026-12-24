"""Regression coverage for independent audit fixes (no provider credentials)."""
import json
import os
import tempfile
import threading
import unittest
import urllib.request
import xml.etree.ElementTree as ET
from unittest import mock

from hdhr_proxy.config import Config, ConfigError
from hdhr_proxy.discovery import DiscoveryServer
from hdhr_proxy.http_server import HDHRHTTPServer, _build_logo_url_map
from hdhr_proxy.m3u_parser import M3UParser, M3UChannel, build_lineup
from hdhr_proxy.mxf import latest_programme_end
from hdhr_proxy import streamer
import main


def channels(n):
    result = []
    for i in range(n):
        ch = M3UChannel()
        ch.name = 'Synthetic %d' % i
        ch.url = 'http://127.0.0.1:1/%d.ts' % i
        result.append(ch)
    return result


class AuditRegression(unittest.TestCase):
    def test_defaults_are_independent(self):
        first, second = Config(), Config()
        first.channel_mapping['a'] = '1'
        try:
            self.assertNotIn('a', second.channel_mapping)
        finally:
            first.channel_mapping.pop('a', None)

    def test_fractional_integer_rejected(self):
        cfg = Config()
        cfg.tuner_count = 2.5
        with self.assertRaises(ConfigError):
            cfg.validate()

    def test_infinite_integer_rejected_cleanly(self):
        cfg = Config()
        cfg.http_port = float('inf')
        with self.assertRaises(ConfigError):
            cfg.validate()

    def test_explicit_xmltv_file_overrides_url(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, 'config.json')
            with open(path, 'w') as f:
                json.dump({'xmltv_url': 'http://example.invalid/old.xml'}, f)
            with mock.patch.object(main, 'configure_logging'), mock.patch.object(main, 'run_proxy') as run, mock.patch('sys.argv', ['main.py', '--config', path, '--xmltv-file', 'guide.xml']):
                main.main()
            cfg = run.call_args[0][0]
            self.assertIsNone(cfg.xmltv_url)
            self.assertEqual(cfg.xmltv_file, 'guide.xml')

    def test_invalid_programme_cannot_make_guide_fresh(self):
        raw = '<tv><programme channel="x" start="20990102000000 +0000" stop="20990101000000 +0000"/></tv>'
        self.assertIsNone(latest_programme_end(raw))

    def test_comma_inside_m3u_attribute(self):
        parsed = M3UParser.parse_text('#EXTM3U\n#EXTINF:-1 group-title="News, Weather" tvg-id="c",Channel, One\nhttp://example.invalid/stream.ts\n')
        self.assertEqual(parsed[0].group_title, 'News, Weather')
        self.assertEqual(parsed[0].tvg_id, 'c')
        self.assertEqual(parsed[0].name, 'Channel, One')

    def test_logo_mapping_only_http_and_https(self):
        ch = channels(1)[0]
        ch.tvg_logo = 'file:///synthetic-example.png'
        self.assertEqual(_build_logo_url_map({'2.1': ch}), {})

    def test_server_state_isolated(self):
        first, second = Config(), Config()
        first.device_name, second.device_name = 'One', 'Two'
        lineup, mapping = build_lineup(channels(1), 'http://127.0.0.1:0')
        a = HDHRHTTPServer('127.0.0.1', 0, lineup, mapping, first)
        b = HDHRHTTPServer('127.0.0.1', 0, [], {}, second)
        a.start()
        try:
            b.start()
            try:
                for server, name, count in [(a, 'One', 1), (b, 'Two', 0)]:
                    with urllib.request.urlopen('http://127.0.0.1:%s/' % server._server.server_port, timeout=5) as response:
                        data = json.load(response)
                    self.assertEqual(data['FriendlyName'], name)
                    self.assertEqual(data['Channels'], count)
            finally:
                b.stop()
        finally:
            a.stop()

    def test_tuning_lineup_xml_and_encoded_terminator(self):
        lineup, mapping = build_lineup(channels(1), 'http://127.0.0.1:0')
        server = HDHRHTTPServer('127.0.0.1', 0, lineup, mapping, Config())
        server.start()
        try:
            url = 'http://127.0.0.1:%s' % server._server.server_port
            with urllib.request.urlopen(url+'/lineup.xml?tuning', timeout=5) as response:
                row = ET.fromstring(response.read()).find('Program')
            self.assertEqual(row.findtext('Modulation'), '8vsb')
            self.assertEqual(row.findtext('ProgramNumber'), str(lineup[0]['ProgramNumber']))
            with urllib.request.urlopen(url+'/lineup.json%00', timeout=5) as response:
                self.assertEqual(len(json.load(response)), 1)
        finally:
            server.stop()

    def test_tvct_sections_fit_one_packet_and_have_valid_crc(self):
        lineup, mapping = build_lineup(channels(16), 'http://127.0.0.1:0', programs_per_physical=16)
        server = DiscoveryServer('104FFFFF', 'http://127.0.0.1:0', 1, lineup=lineup, channel_map=mapping)
        group = server._rf_group_for_physical(server._rf_channels[0])
        sections = server._make_tvct_sections(group)
        self.assertEqual(sum(section[9] for section in sections), len(group))
        for section in sections:
            self.assertLessEqual(len(section), 183)
            self.assertEqual(server._mpeg_crc32(section), 0)

    def test_vista_tls_verification_is_default(self):
        server = DiscoveryServer('104FFFFF', 'http://127.0.0.1:0', 1, force_vista_mode=True)
        import ssl
        context = server._vista_hls_ssl_context
        self.assertTrue(context is None or context.verify_mode == ssl.CERT_REQUIRED)

    def test_unmatched_programme_is_not_importable(self):
        raw = '<tv><programme channel="other" start="20990101000000 +0000" stop="20990102000000 +0000"/></tv>'
        self.assertIsNone(latest_programme_end(raw, {"wanted"}))

    def test_bad_xmltv_timezone_does_not_crash(self):
        raw = '<tv><programme channel="x" start="20990101000000 +0000" stop="20990102000000 +9999"/></tv>'
        self.assertIsNone(latest_programme_end(raw))

    def test_redirected_playlist_relative_url(self):
        response = mock.MagicMock()
        response.__enter__.return_value = response
        response.geturl.return_value = 'https://example.invalid/new/list.m3u'
        response.read.return_value = b'#EXTM3U\n#EXTINF:-1,One\nstream.ts\n'
        response.headers = {}
        with mock.patch('hdhr_proxy.m3u_parser.urllib.request.urlopen', return_value=response):
            parsed = M3UParser.parse_url('https://example.invalid/old/list.m3u')
        self.assertEqual(parsed[0].url, 'https://example.invalid/new/stream.ts')

    def test_psip_udp_payload_is_seven_packets(self):
        lineup, mapping = build_lineup(channels(2), 'http://127.0.0.1:0', programs_per_physical=2)
        server = DiscoveryServer('104FFFFF', 'http://127.0.0.1:0', 1, lineup=lineup, channel_map=mapping)
        stop = threading.Event()
        sock = mock.MagicMock()
        sock.__enter__.return_value = sock
        sock.sendto.side_effect = lambda *args: stop.set()
        with mock.patch('hdhr_proxy.discovery.socket.socket', return_value=sock):
            server._psip_sender('udp://127.0.0.1:50000', server._rf_channels[0], stop)
        self.assertTrue(sock.sendto.called)
        for call in sock.sendto.call_args_list:
            data = call[0][0]
            self.assertEqual(len(data), 1316)
            self.assertTrue(all(data[i] == 0x47 for i in range(0, len(data), 188)))

    def test_vista_insecure_tls_requires_explicit_opt_in(self):
        import ssl
        server = DiscoveryServer('104FFFFF', 'http://127.0.0.1:0', 1, force_vista_mode=True, vista_insecure_tls=True)
        self.assertEqual(server._vista_hls_ssl_context.verify_mode, ssl.CERT_NONE)

    def test_http_hls_disables_eof_reconnect(self):
        flags = ['-reconnect_at_eof', '1', '-reconnect_streamed', '1']
        with mock.patch.object(streamer, '_resolve_hls_source_url', side_effect=lambda x: x), mock.patch.object(streamer, '_ffmpeg_reconnect_args', return_value=flags), mock.patch.object(streamer, '_http_persistent_args', return_value=[]), mock.patch.object(streamer, '_ffmpeg_help_text', return_value=''), mock.patch.object(streamer.subprocess, 'Popen') as popen:
            proc = popen.return_value
            proc.stdout.read.return_value = b''
            proc.stderr.readline.return_value = b''
            list(streamer.ffmpeg_transcode_stream('http://example.invalid/a.m3u8', 'ffmpeg'))
            command = popen.call_args[0][0]
            if '-reconnect_at_eof' in command:
                self.assertEqual(command[command.index('-reconnect_at_eof')+1], '0')

if __name__ == '__main__':
    unittest.main()

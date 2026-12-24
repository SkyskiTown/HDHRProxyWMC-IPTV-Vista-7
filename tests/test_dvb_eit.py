# -*- coding: utf-8 -*-
"""Stdlib-only tests for DVB-T EIT generation, carousel emission, and raw TS injection."""
import io
import os
import queue
import socket
import struct
import sys
import threading
import time
import unittest
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ThreadingMixIn


class ThreadingHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True

from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hdhr_proxy.discovery import DiscoveryServer  # noqa: E402
from hdhr_proxy.dvb_eit import (  # noqa: E402
    DVB_EIT_PID,
    DvbEitCarousel,
    DvbEitService,
    build_eit_sections_for_channel,
    encode_dvb_text,
    encode_duration_bcd,
    encode_mjd_utc,
    mpeg_crc32,
    parse_xmltv_programmes,
    parse_xmltv_timestamp,
)
from hdhr_proxy.m3u_parser import M3UChannel, build_lineup  # noqa: E402
from hdhr_proxy.ts_probe import TS_PACKET_SIZE  # noqa: E402
from hdhr_proxy.xmltv import XMLTVData, load_xmltv  # noqa: E402


def _extract_pid_sections(packets, target_pid):
    buf = bytearray()
    sections = []
    cc_expected = None
    for pkt in packets:
        assert len(pkt) == TS_PACKET_SIZE and pkt[0] == 0x47
        pid = ((pkt[1] & 0x1F) << 8) | pkt[2]
        if pid != target_pid:
            continue
        cc = pkt[3] & 0x0F
        if cc_expected is not None:
            assert cc == cc_expected, f"CC jump: expected {cc_expected}, got {cc}"
        cc_expected = (cc + 1) & 0x0F
        pusi = bool(pkt[1] & 0x40)
        pl = pkt[4:]
        if pusi:
            ptr = pl[0]
            if ptr > 0 and buf:
                buf.extend(pl[1:1 + ptr])
                while len(buf) >= 3 and buf[0] != 0xFF:
                    slen = ((buf[1] & 0x0F) << 8) | buf[2]
                    if len(buf) < 3 + slen:
                        break
                    sections.append(bytes(buf[:3 + slen]))
                    del buf[:3 + slen]
            buf = bytearray(pl[1 + ptr:])
        else:
            if not buf:
                continue
            buf.extend(pl)
        while len(buf) >= 3:
            if buf[0] == 0xFF:
                buf.clear()
                break
            slen = ((buf[1] & 0x0F) << 8) | buf[2]
            if slen > 4093 or len(buf) < 3 + slen:
                break
            sections.append(bytes(buf[:3 + slen]))
            del buf[:3 + slen]
    return sections


def _make_ts_section_packets(pid, section, continuity=0):
    data = b"\x00" + section
    out = []
    cc = continuity & 0x0F
    first = True
    while data:
        pay = data[:184]
        data = data[184:]
        hdr = bytes([
            0x47,
            (0x40 if first else 0x00) | ((pid >> 8) & 0x1F),
            pid & 0xFF,
            0x10 | cc,
        ])
        cc = (cc + 1) & 0x0F
        first = False
        if len(pay) < 184:
            pay += b"\xFF" * (184 - len(pay))
        out.append(hdr + pay)
    return out, cc


class DvbEitEncodingTests(unittest.TestCase):
    def test_mjd_utc_and_duration_match_dvb_spec(self):
        # 2026-12-05 12:55:00 +0800 -> 2026-12-05 04:55:00 UTC -> MJD 0xEFC3 04:55:00
        dt = parse_xmltv_timestamp("20261205125500 +0800")
        self.assertEqual(dt, datetime(2026, 12, 5, 4, 55, 0, tzinfo=timezone.utc))
        self.assertEqual(encode_mjd_utc(dt), bytes.fromhex("efc3045500"))
        self.assertEqual(encode_duration_bcd(2 * 3600 + 5 * 60), bytes.fromhex("020500"))

    def test_utf16be_encoding_never_splits_code_units(self):
        text = "美食新聞報道" * 40
        encoded, tail = encode_dvb_text(text, max_bytes=25)
        self.assertTrue(encoded.startswith(b"\x11"))
        self.assertLessEqual(len(encoded), 25)
        self.assertEqual((len(encoded) - 1) % 2, 0)
        self.assertEqual(encoded[1:].decode("utf-16-be") + tail, text)

    def test_sections_have_valid_crc_and_expected_tables(self):
        now = datetime(2026, 12, 5, 5, 10, 0, tzinfo=timezone.utc)
        xml = """<?xml version="1.0" encoding="utf-8"?>
<tv>
  <channel id="ch82"><display-name>TVB Plus</display-name></channel>
  <programme start="20261205125500 +0800" stop="20261205150000 +0800" channel="ch82">
    <title lang="chi">美食新聞報道[粵]</title>
    <title lang="eng">Food News</title>
    <sub-title lang="chi">推介區內餐廳</sub-title>
    <desc>{long_desc}</desc>
  </programme>
  <programme start="20261205150000 +0800" stop="20261205160000 +0800" channel="ch82">
    <title lang="chi">娛樂新聞報道</title>
  </programme>
  <programme start="20261210100000 +0800" stop="20261210110000 +0800" channel="ch82">
    <title lang="chi">五日後節目</title>
  </programme>
</tv>""".format(long_desc="介紹" * 100)

        progs = parse_xmltv_programmes(xml)["ch82"]
        pf, sched, boundary = build_eit_sections_for_channel(
            service_id=82,
            tsid=82,
            onid=0x7FFE,
            programmes=progs,
            now_utc=now,
            is_actual=True,
        )
        self.assertEqual(len(pf), 2)
        self.assertEqual(boundary, datetime(2026, 12, 5, 7, 0, 0, tzinfo=timezone.utc))
        for sec in pf + sched:
            self.assertEqual(mpeg_crc32(sec), 0)
            self.assertEqual(struct.unpack_from(">H", sec, 3)[0], 82)
            self.assertEqual(struct.unpack_from(">HH", sec, 8), (82, 0x7FFE))
        self.assertEqual([s[0] for s in pf], [0x4E, 0x4E])
        self.assertIn(0x50, [s[0] for s in sched])
        self.assertIn(0x51, [s[0] for s in sched])
        # Verify UTF-16BE Chinese title landed inside present 0x4E section
        self.assertIn("美食新聞報道[粵]".encode("utf-16-be"), pf[0])
        # Verify overflow went to extended_event_descriptor (0x4E inside event descriptors)
        self.assertIn("介紹".encode("utf-16-be"), pf[0])


class DvbEitCarouselAndInjectionTests(unittest.TestCase):
    def _sample_setup(self):
        ch82 = M3UChannel()
        ch82.name = "无线加频"
        ch82.tvg_id = "id-82"
        ch82.tvg_chno = "82"
        ch82.ext = {
            "physical-channel": "82",
            "original-network-id": "0x7ffe",
            "program-number": "82",
            "pmt-pid": "820",
            "video-pid": "821",
            "audio-pid": "822",
        }
        ch82.url = "http://127.0.0.1:9/82"

        ch83 = M3UChannel()
        ch83.name = "无线新闻"
        ch83.tvg_id = "id-83"
        ch83.tvg_chno = "83"
        ch83.ext = {
            "physical-channel": "83",
            "original-network-id": "0x7ffe",
            "program-number": "83",
            "pmt-pid": "830",
            "video-pid": "831",
            "audio-pid": "832",
        }
        ch83.url = "http://127.0.0.1:9/83"

        lineup, channel_map = build_lineup(
            [ch82, ch83],
            base_url="http://127.0.0.1:5004",
            tuner_type="dvbt",
            dvb_first_channel=76,
            dvb_last_channel=99,
        )
        now = datetime.now(timezone.utc)
        t0 = (now - timedelta(minutes=10)).strftime("%Y%m%d%H%M%S +0000")
        t1 = (now + timedelta(minutes=20)).strftime("%Y%m%d%H%M%S +0000")
        t2 = (now + timedelta(minutes=80)).strftime("%Y%m%d%H%M%S +0000")
        xml = f"""<?xml version="1.0" encoding="utf-8"?>
<tv>
  <channel id="id-82"><display-name>TVB Plus</display-name></channel>
  <channel id="id-83"><display-name>TVB News</display-name></channel>
  <programme start="{t0}" stop="{t1}" channel="id-82"><title lang="chi">現在節目</title></programme>
  <programme start="{t1}" stop="{t2}" channel="id-82"><title lang="chi">下個節目</title></programme>
  <programme start="{t0}" stop="{t1}" channel="id-83"><title lang="chi">新聞報道</title></programme>
</tv>"""
        xmltv_data = XMLTVData(xml, xml, source="memory", matched_ids={"id-82", "id-83"})
        return lineup, channel_map, xmltv_data

    def test_carousel_never_interleaves_sections_and_keeps_cc(self):
        lineup, channel_map, xmltv_data = self._sample_setup()
        svc = DvbEitService(lineup, channel_map, xmltv_data=xmltv_data)
        rf82 = {"channel_id": "82", "physical": 82, "onid": 0x7FFE, "program": 82}
        carousel = DvbEitCarousel(svc, rf82)
        emitted = []
        base = time.monotonic()
        for step in range(40):
            emitted.extend(carousel.pop_due_packets(base + step * 0.25))

        sections = _extract_pid_sections(emitted, DVB_EIT_PID)
        self.assertTrue(sections)
        for sec in sections:
            self.assertEqual(mpeg_crc32(sec), 0)
        keys = {(s[0], struct.unpack_from(">H", s, 3)[0], struct.unpack_from(">HH", s, 8)) for s in sections}
        self.assertIn((0x4E, 82, (82, 0x7FFE)), keys)
        self.assertIn((0x50, 82, (82, 0x7FFE)), keys)
        self.assertIn((0x4F, 83, (83, 0x7FFE)), keys)
        self.assertIn((0x60, 83, (83, 0x7FFE)), keys)

    def test_carousel_bumps_version_number_on_programme_boundary(self):
        lineup, channel_map, xmltv_data = self._sample_setup()
        svc = DvbEitService(lineup, channel_map, xmltv_data=xmltv_data)
        rf82 = {"channel_id": "82", "physical": 82, "onid": 0x7FFE, "program": 82}
        carousel = DvbEitCarousel(svc, rf82)
        base = time.monotonic()
        before_pkts = carousel.pop_due_packets(base)
        before_pf = [
            s for s in _extract_pid_sections(before_pkts, DVB_EIT_PID)
            if s[0] == 0x4E and s[6] == 0
        ]
        self.assertEqual(len(before_pf), 1)
        ver_before = (before_pf[0][5] >> 1) & 0x1F
        self.assertIn("現在節目".encode("utf-16-be"), before_pf[0])

        # Advance UTC past the 20-minute boundary so "下個節目" becomes present
        after_utc = datetime.now(timezone.utc) + timedelta(minutes=25)
        after_pkts = carousel.pop_due_packets(base + 2.0, now_utc=after_utc)
        after_pf = [
            s for s in _extract_pid_sections(after_pkts, DVB_EIT_PID)
            if s[0] == 0x4E and s[6] == 0
        ]
        self.assertEqual(len(after_pf), 1)
        ver_after = (after_pf[0][5] >> 1) & 0x1F
        self.assertEqual(ver_after, (ver_before + 1) % 32)
        self.assertIn("下個節目".encode("utf-16-be"), after_pf[0])

    def test_raw_ts_bridge_replaces_upstream_eit_and_injects_xmltv_eit(self):
        lineup, channel_map, xmltv_data = self._sample_setup()
        svc = DvbEitService(lineup, channel_map, xmltv_data=xmltv_data)
        server = DiscoveryServer(
            device_id="104FFFF1",
            base_url="http://127.0.0.1:5004",
            tuner_count=1,
            tuner_type="dvbt",
            dvb_first_channel=76,
            dvb_last_channel=99,
            channel_map=channel_map,
            lineup=lineup,
            ffmpeg_enabled=False,
            raw_ts_passthrough=True,
            eit_service=svc,
            dvb_eit_enabled=True,
        )

        # Build an upstream raw TS stream containing stale EIT (sid=1, tsid=1, event_id=9999) + video packets
        pat = server._make_pat_section([{"program": 1, "pmt_pid": 820}])
        stale_eit = bytearray(b"\x4e\xf0\x0f\x00\x01\xc1\x00\x00\x00\x01\x00\x01\x00\x4e")
        stale_eit.extend(b"\x27\x0f\x00\x00\x00\x00\x00\x00\x01\x00\x80\x00")
        body_len = len(stale_eit) - 3 + 4
        stale_eit[1] = 0xF0 | ((body_len >> 8) & 0x0F)
        stale_eit[2] = body_len & 0xFF
        stale_eit_bytes = bytes(stale_eit) + mpeg_crc32(bytes(stale_eit)).to_bytes(4, "big")

        pat_pkts, _ = _make_ts_section_packets(0x0000, pat)
        stale_eit_pkts, _ = _make_ts_section_packets(DVB_EIT_PID, stale_eit_bytes)
        vid_pkt = b"\x47\x43\x35\x10" + (b"\x00" * 184)
        upstream_stream = b"".join(pat_pkts + stale_eit_pkts + [vid_pkt] * 40)

        class _Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "video/mp2t")
                self.end_headers()
                try:
                    for _ in range(8):
                        self.wfile.write(upstream_stream)
                        self.wfile.flush()
                        time.sleep(0.05)
                except OSError:
                    pass

            def log_message(self, format, *args):
                return

        http_srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        threading.Thread(target=http_srv.serve_forever, daemon=True).start()

        udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        udp_sock.bind(("127.0.0.1", 0))
        udp_sock.settimeout(2.0)
        udp_port = udp_sock.getsockname()[1]

        rf82 = next(item for item in server._rf_channels if item["channel_id"] == "82")
        server._tuner_state[0]["raw_stream"] = True
        stop_ev = threading.Event()
        log_buf = io.BytesIO()
        try:
            t = threading.Thread(
                target=server._udp_bridge_from_raw_ts,
                args=(
                    f"http://127.0.0.1:{http_srv.server_port}/ts",
                    ("127.0.0.1", udp_port),
                    False,
                    stop_ev,
                    log_buf,
                    0,
                    rf82["physical"],
                    rf82["onid"],
                    rf82["program"],
                    rf82["pmt_pid"],
                    rf82,
                ),
                daemon=True,
            )
            t.start()
            rx_pkts = []
            deadline = time.monotonic() + 2.0
            while time.monotonic() < deadline:
                try:
                    data, _ = udp_sock.recvfrom(4096)
                except socket.timeout:
                    break
                for off in range(0, len(data), TS_PACKET_SIZE):
                    rx_pkts.append(data[off:off + TS_PACKET_SIZE])
            stop_ev.set()
            t.join(timeout=2.0)
        finally:
            udp_sock.close()
            http_srv.shutdown()
            http_srv.server_close()

        eit_sections = _extract_pid_sections(rx_pkts, DVB_EIT_PID)
        self.assertTrue(eit_sections)
        for sec in eit_sections:
            self.assertEqual(mpeg_crc32(sec), 0)
            self.assertNotEqual(struct.unpack_from(">H", sec, 3)[0], 1)
        self.assertTrue(any("現在節目".encode("utf-16-be") in s for s in eit_sections))

    def test_load_xmltv_preserves_challenge_request_path(self):
        xml = '<?xml version="1.0" encoding="utf-8"?><tv><channel id="id-82"><display-name>TVB Plus</display-name></channel><programme start="20261205120000 +0800" stop="20261205130000 +0800" channel="id-82"><title>Test Show</title></programme></tv>'
        ch82 = M3UChannel()
        ch82.name = "无线加频"
        ch82.tvg_id = "id-82"
        ch82.url = "http://127.0.0.1:9/82"
        _, channel_map = build_lineup([ch82], base_url="http://127.0.0.1:5004")

        fake_resp = mock.MagicMock()
        fake_resp.read.return_value = xml.encode("utf-8")
        fake_resp.headers = {}
        fake_resp.__enter__.return_value = fake_resp
        fake_resp.__exit__.return_value = False

        with mock.patch("hdhr_proxy.xmltv._xmltv_request", return_value=(mock.Mock(return_value=fake_resp), mock.Mock(full_url='http://127.0.0.1:9/xmltv/channels'))) as open_mock:
            data = load_xmltv(None, "http://user:pass@127.0.0.1:9/xmltv/channels", channel_map)
        self.assertIsNotNone(data)
        open_mock.assert_called_once()
        self.assertIn("id-82", data.matched_ids)


if __name__ == "__main__":
    unittest.main()

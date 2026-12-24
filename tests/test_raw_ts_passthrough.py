# -*- coding: utf-8 -*-
"""Tests for raw MPEG-TS passthrough, PSI probing, and DSM-CC PID preservation."""
import os
import socket
import sys
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import main as main_module  # noqa: E402
from hdhr_proxy.config import Config  # noqa: E402
from hdhr_proxy.discovery import DiscoveryServer  # noqa: E402
from hdhr_proxy.http_utils import _is_private_or_cgnat_host  # noqa: E402
from hdhr_proxy.m3u_parser import M3UParser, build_lineup  # noqa: E402
from hdhr_proxy.ts_probe import (  # noqa: E402
    TS_PACKET_SIZE,
    parse_ts_psi_snapshot,
    probe_lineup_mpegts,
    probe_mpegts_stream,
)


def _mpeg_crc32(data: bytes) -> bytes:
    crc = 0xFFFFFFFF
    for byte in data:
        crc ^= byte << 24
        for _ in range(8):
            if crc & 0x80000000:
                crc = ((crc << 1) ^ 0x04C11DB7) & 0xFFFFFFFF
            else:
                crc = (crc << 1) & 0xFFFFFFFF
    return crc.to_bytes(4, "big")


def _wrap_psi_section(table_id: int, body: bytes) -> bytes:
    sec_len = len(body) + 4
    header = bytes([table_id, 0xB0 | ((sec_len >> 8) & 0x0F), sec_len & 0xFF]) + body
    return header + _mpeg_crc32(header)


def _ts_packet(pid: int, payload: bytes, pusi: bool = False, cc: int = 0) -> bytes:
    b1 = (0x40 if pusi else 0x00) | ((pid >> 8) & 0x1F)
    b2 = pid & 0xFF
    b3 = 0x10 | (cc & 0x0F)
    header = bytes([0x47, b1, b2, b3])
    body = (b"\x00" + payload) if pusi else payload
    if len(body) >= 184:
        return header + body[:184]
    return header + body + (b"\xFF" * (184 - len(body)))


def _build_tvb_sample_ts(program: int = 82, pmt_pid: int = 820, video_pid: int = 821, audio_pid: int = 822, dsmcc_pid: int = 1001) -> bytes:
    pat_body = (
        (1).to_bytes(2, "big")
        + bytes([0xC1, 0x00, 0x00])
        + program.to_bytes(2, "big")
        + (0xE000 | pmt_pid).to_bytes(2, "big")
    )
    pat_sec = _wrap_psi_section(0x00, pat_body)

    # MHEG-5 descriptor: tag 0x66 (data_broadcast_id_descriptor), len 4, id=0x0106
    dsmcc_desc = bytes([0x52, 0x01, 0x0B, 0x66, 0x02, 0x01, 0x06])
    ac3_desc = bytes([0x6A, 0x01, 0x00])
    es_entries = (
        bytes([0x1B]) + (0xE000 | video_pid).to_bytes(2, "big") + (0xF000).to_bytes(2, "big")
        + bytes([0x06]) + (0xE000 | audio_pid).to_bytes(2, "big") + (0xF000 | len(ac3_desc)).to_bytes(2, "big") + ac3_desc
        + bytes([0x0B]) + (0xE000 | dsmcc_pid).to_bytes(2, "big") + (0xF000 | len(dsmcc_desc)).to_bytes(2, "big") + dsmcc_desc
    )
    pmt_body = (
        program.to_bytes(2, "big")
        + bytes([0xC1, 0x00, 0x00])
        + (0xE000 | video_pid).to_bytes(2, "big")
        + (0xF000).to_bytes(2, "big")
        + es_entries
    )
    pmt_sec = _wrap_psi_section(0x02, pmt_body)

    return b"".join([
        _ts_packet(0x0000, pat_sec, pusi=True, cc=0),
        _ts_packet(pmt_pid, pmt_sec, pusi=True, cc=0),
        _ts_packet(video_pid, b"\x00\x00\x01\xE0\x00\x00\x80\x00\x00VIDEO_DATA", pusi=True, cc=0),
        _ts_packet(audio_pid, b"\x00\x00\x01\xBD\x00\x00\x80\x00\x00AC3_DATA", pusi=True, cc=0),
        _ts_packet(dsmcc_pid, b"\x3B\xF0\x10DSMCC_MHEG5_CAROUSEL", pusi=True, cc=0),
    ])


class RawTsPassthroughTests(unittest.TestCase):
    def test_cli_flags_set_raw_ts_and_probe_options(self):
        with mock.patch.object(main_module, "configure_logging"), \
                mock.patch.object(main_module, "run_proxy") as run_proxy, \
                mock.patch.object(sys, "argv", ["main.py", "--raw-ts-passthrough", "--probe-ts"]):
            main_module.main()
        cfg = run_proxy.call_args[0][0]
        self.assertTrue(cfg.raw_ts_passthrough)
        self.assertTrue(cfg.probe_ts_on_startup)
        self.assertTrue(Config().raw_ts_passthrough is False)

    def test_ts_psi_snapshot_detects_h264_ac3_and_mheg5_dsmcc(self):
        ts_bytes = b"GARBAGE" + _build_tvb_sample_ts(program=82, pmt_pid=820, video_pid=821, audio_pid=822, dsmcc_pid=1001)
        programs = parse_ts_psi_snapshot(ts_bytes)
        self.assertIn(82, programs)
        info = programs[82]
        self.assertEqual(info["pmt_pid"], 820)
        self.assertEqual(info["video_pid"], 821)
        self.assertEqual(info["audio_pid"], 822)
        self.assertIn(1001, info["extra_pids"])
        dsmcc_streams = [s for s in info["streams"] if s["pid"] == 1001]
        self.assertEqual(len(dsmcc_streams), 1)
        self.assertEqual(dsmcc_streams[0]["stream_type"], 0x0B)
        self.assertEqual(dsmcc_streams[0]["category"], "dsmcc")
        self.assertEqual(dsmcc_streams[0]["data_broadcast_id"], 0x0106)

    def test_build_lineup_supports_rich_mapping_and_probe_updates_extra_pids(self):
        channels = M3UParser.parse_text(
            '#EXTM3U\n'
            '#EXTINF:-1 tvg-chno="82" program-number="82" pmt-pid="820" video-pid="821" audio-pid="822" extra-pids="1001",82 TVB Plus\n'
            'http://127.0.0.1:19981/stream/channelid/abc?profile=pass\n'
            '#EXTINF:-1 tvg-chno="83",83 TVB News\n'
            'http://127.0.0.1:19981/stream/channelid/def?profile=pass\n'
        )
        lineup, ch_map = build_lineup(
            channels,
            "http://127.0.0.1:5004",
            channel_mapping={
                "83 TVB News": {
                    "program": 83,
                    "pmt_pid": 830,
                    "video_pid": 831,
                    "audio_pid": 832,
                    "extra_pids": [833, 1001],
                }
            },
            tuner_type="dvbt",
        )
        self.assertEqual(lineup[0]["ProgramNumber"], 82)
        self.assertEqual(lineup[0]["PMTPID"], 820)
        self.assertEqual(lineup[0]["ExtraPIDs"], [1001])
        self.assertIn(",1001", lineup[0]["ProgramPIDs"])
        self.assertEqual(lineup[1]["ProgramNumber"], 83)
        self.assertEqual(lineup[1]["ExtraPIDs"], [833, 1001])

        ts_sample = _build_tvb_sample_ts(program=82, pmt_pid=820, video_pid=821, audio_pid=822, dsmcc_pid=1001)

        class OneShotHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "video/mp2t")
                self.end_headers()
                self.wfile.write(ts_sample)

            def log_message(self, format, *args):
                return

        server = HTTPServer(("127.0.0.1", 0), OneShotHandler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/stream/channelid/abc?profile=pass"
            ch_map["82"].url = url
            ch_map["83"].url = ""
            probed = probe_mpegts_stream(url, timeout=2.0)
            self.assertIsNotNone(probed)
            updated = probe_lineup_mpegts([lineup[0]], ch_map, timeout_per_channel=2.0)
            self.assertEqual(updated, 1)
            self.assertEqual(lineup[0]["ExtraPIDs"], [1001])
        finally:
            server.shutdown()
            server.server_close()

    def test_probe_mpegts_stream_sends_basic_auth_from_url_credentials(self):
        ts_sample = _build_tvb_sample_ts(program=83, pmt_pid=830, video_pid=831, audio_pid=832, dsmcc_pid=1001)
        seen_auth = []

        class AuthHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                seen_auth.append(self.headers.get("Authorization"))
                if self.headers.get("Authorization") != "Basic dHZoOnNlY3JldA==":
                    self.send_response(401)
                    self.send_header("WWW-Authenticate", 'Basic realm="tvheadend"')
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header("Content-Type", "video/mp2t")
                self.end_headers()
                self.wfile.write(ts_sample)

            def log_message(self, format, *args):
                return

        server = HTTPServer(("127.0.0.1", 0), AuthHandler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            url = f"http://tvh:secret@127.0.0.1:{server.server_port}/stream/channelid/83?profile=pass"
            probed = probe_mpegts_stream(url, timeout=2.0)
            self.assertIsNotNone(probed)
            self.assertEqual(probed["program"], 83)
            self.assertIn(1001, probed["extra_pids"])
            self.assertEqual(seen_auth, [None, "Basic dHZoOnNlY3JldA=="])
        finally:
            server.shutdown()
            server.server_close()

    def test_raw_ts_udp_passthrough_preserves_dsmcc_without_ffmpeg_and_stops_psip(self):
        ts_sample = _build_tvb_sample_ts(program=82, pmt_pid=820, video_pid=821, audio_pid=822, dsmcc_pid=1001)
        stop_feed = threading.Event()

        class LiveTsHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "video/mp2t")
                self.end_headers()
                try:
                    while not stop_feed.is_set():
                        self.wfile.write(ts_sample)
                        self.wfile.flush()
                        time.sleep(0.03)
                except OSError:
                    pass

            def log_message(self, format, *args):
                return

        http_srv = HTTPServer(("127.0.0.1", 0), LiveTsHandler)
        http_thread = threading.Thread(target=http_srv.serve_forever, daemon=True)
        http_thread.start()

        udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        udp_sock.bind(("127.0.0.1", 0))
        udp_sock.settimeout(2.0)
        udp_port = udp_sock.getsockname()[1]

        src_url = f"http://127.0.0.1:{http_srv.server_port}/stream/channelid/live82?profile=pass"
        channels = M3UParser.parse_text(
            f'#EXTM3U\n#EXTINF:-1 tvg-chno="82" program-number="82" pmt-pid="820" video-pid="821" audio-pid="822" extra-pids="1001",82 TVB Plus\n{src_url}\n'
        )
        lineup, ch_map = build_lineup(channels, "http://127.0.0.1:5004", tuner_type="dvbt")
        discovery = DiscoveryServer(
            device_id="104FFFF1",
            base_url="http://127.0.0.1:5004",
            tuner_count=1,
            listen_ip="127.0.0.1",
            channel_map=ch_map,
            lineup=lineup,
            ffmpeg_enabled=True,
            raw_ts_passthrough=True,
            tuner_type="dvbt",
        )

        received_pids = set()
        try:
            with mock.patch("hdhr_proxy.discovery.subprocess.Popen") as popen_mock:
                res_ch = discovery._set_control_value("/tuner0/channel", "dvbt:21")
                self.assertEqual(res_ch, "dvbt:21")
                res_prog = discovery._set_control_value("/tuner0/program", "82")
                self.assertEqual(res_prog, "82")
                res_tgt = discovery._set_control_value("/tuner0/target", f"udp://127.0.0.1:{udp_port}")
                self.assertEqual(res_tgt, f"udp://127.0.0.1:{udp_port}")

                deadline = time.monotonic() + 3.0
                while time.monotonic() < deadline and 1001 not in received_pids:
                    try:
                        pkt_bytes, _ = udp_sock.recvfrom(4096)
                    except socket.timeout:
                        continue
                    self.assertEqual(len(pkt_bytes) % TS_PACKET_SIZE, 0)
                    for off in range(0, len(pkt_bytes), TS_PACKET_SIZE):
                        pkt = pkt_bytes[off:off + TS_PACKET_SIZE]
                        if pkt[0] == 0x47:
                            pid = ((pkt[1] & 0x1F) << 8) | pkt[2]
                            received_pids.add(pid)

                popen_mock.assert_not_called()
                self.assertIn(820, received_pids)
                self.assertIn(821, received_pids)
                self.assertIn(1001, received_pids)
                self.assertTrue(discovery._tuner_state[0]["stream_announced"])
                self.assertIsNone(discovery._tuner_state[0]["psip_stop"])

                discovery._set_control_value("/tuner0/target", "none")
                stop_deadline = time.monotonic() + 2.0
                while time.monotonic() < stop_deadline and discovery._tuner_state[0]["raw_stream"]:
                    time.sleep(0.02)
                self.assertFalse(discovery._tuner_state[0]["raw_stream"])
        finally:
            stop_feed.set()
            discovery._set_control_value("/tuner0/target", "none")
            udp_sock.close()
            http_srv.shutdown()
            http_srv.server_close()

    def test_cgnat_host_bypass_and_scan_psip_hold(self):
        self.assertTrue(_is_private_or_cgnat_host("100.64.10.20"))
        self.assertTrue(_is_private_or_cgnat_host("192.168.1.10"))
        self.assertFalse(_is_private_or_cgnat_host("8.8.8.8"))

        channels = M3UParser.parse_text(
            '#EXTM3U\n'
            '#EXTINF:-1 tvg-chno="82" program-number="1" pmt-pid="820" video-pid="821" audio-pid="822" extra-pids="1001",82 TVB Plus\n'
            'http://127.0.0.1:9/unused\n'
        )
        lineup, ch_map = build_lineup(channels, "http://127.0.0.1:5004", tuner_type="dvbt")
        discovery = DiscoveryServer(
            device_id="104FFFF1",
            base_url="http://127.0.0.1:5004",
            tuner_count=1,
            listen_ip="127.0.0.1",
            channel_map=ch_map,
            lineup=lineup,
            ffmpeg_enabled=False,
            raw_ts_passthrough=True,
            tuner_type="dvbt",
        )
        try:
            with mock.patch.object(discovery, "_start_raw_ts_stream_locked") as start_raw:
                discovery._set_control_value("/tuner0/channel", "auto8t:602000000")
                discovery._set_control_value("/tuner0/program", "0")
                discovery._set_control_value("/tuner0/target", "rtp://127.0.0.1:63397")
                discovery._set_control_value("/tuner0/filter", "0x0000 0x0010-0x0012 0x0334")
                time.sleep(0.15)
                start_raw.assert_not_called()
                self.assertFalse(discovery._tuner_state[0]["raw_stream"])

                # Switching to explicit program > 0 immediately starts raw TS passthrough.
                discovery._set_control_value("/tuner0/program", "1")
                self.assertEqual(start_raw.call_count, 1)
        finally:
            discovery._set_control_value("/tuner0/target", "none")
            time.sleep(0.1)

    def test_dvb_sdt_encodes_chinese_channel_names_with_utf16_prefix(self):
        self.assertEqual(DiscoveryServer._encode_dvb_text("Channel 1"), b"Channel 1")
        encoded = DiscoveryServer._encode_dvb_text("82 无线加频")
        self.assertEqual(encoded[0], 0x11)
        self.assertEqual(encoded[1:].decode("utf-16-be"), "82 无线加频")

        channels = M3UParser.parse_text(
            '#EXTM3U\n#EXTINF:-1 tvg-chno="82",82 无线加频\nhttp://127.0.0.1:9/live\n'
        )
        lineup, ch_map = build_lineup(channels, "http://127.0.0.1:5004", tuner_type="dvbt")
        discovery = DiscoveryServer(
            device_id="104FFFF1",
            base_url="http://127.0.0.1:5004",
            tuner_count=1,
            channel_map=ch_map,
            lineup=lineup,
            tuner_type="dvbt",
        )
        entry = discovery._make_dvb_sdt_service(discovery._rf_channels[0])
        self.assertIn(b"\x11" + "82 无线加频".encode("utf-16-be"), entry)

    def test_physical_channel_override_maps_76_to_99_in_uhf_band(self):
        channels = M3UParser.parse_text(
            '#EXTM3U\n'
            '#EXTINF:-1 tvg-chno="76" physical-channel="76",奇妙英文\n'
            'http://127.0.0.1:9/76\n'
            '#EXTINF:-1 tvg-chno="99" physical-channel="99",电娱中文\n'
            'http://127.0.0.1:9/99\n'
        )
        lineup, _ = build_lineup(
            channels,
            "http://127.0.0.1:5004",
            tuner_type="dvbt",
            dvb_first_channel=76,
            dvb_last_channel=99,
            dvb_start_frequency=474000000,
        )
        self.assertEqual(lineup[0]["PhysicalChannel"], 76)
        self.assertEqual(lineup[0]["Frequency"], 474000000)
        self.assertEqual(lineup[0]["GuideName"], "奇妙英文")
        self.assertEqual(lineup[1]["PhysicalChannel"], 99)
        self.assertEqual(lineup[1]["Frequency"], 658000000)
        self.assertEqual(lineup[1]["GuideName"], "电娱中文")

    def test_raw_ts_rtp_passthrough_emits_fixed_1316_byte_datagrams_and_monotonic_timestamps(self):
        ts_sample = _build_tvb_sample_ts(program=1, pmt_pid=820, video_pid=821, audio_pid=822, dsmcc_pid=1001)
        stop_feed = threading.Event()

        class ChunkedTsHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "video/mp2t")
                self.end_headers()
                try:
                    # Write odd-sized unaligned fragments so the bridge must align 7x188=1316B blocks.
                    stream_chunk = ts_sample * 3  # 15 TS packets (not a multiple of 7)
                    while not stop_feed.is_set():
                        self.wfile.write(stream_chunk[:1000])
                        self.wfile.flush()
                        time.sleep(0.01)
                        self.wfile.write(stream_chunk[1000:])
                        self.wfile.flush()
                        time.sleep(0.01)
                except OSError:
                    pass

            def log_message(self, format, *args):
                return

        http_srv = HTTPServer(("127.0.0.1", 0), ChunkedTsHandler)
        http_thread = threading.Thread(target=http_srv.serve_forever, daemon=True)
        http_thread.start()

        rtp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        rtp_sock.bind(("127.0.0.1", 0))
        rtp_sock.settimeout(2.0)
        rtp_port = rtp_sock.getsockname()[1]

        src_url = f"http://127.0.0.1:{http_srv.server_port}/stream/channelid/live82?profile=pass"
        channels = M3UParser.parse_text(
            f'#EXTM3U\n#EXTINF:-1 tvg-chno="82" program-number="1" pmt-pid="820" video-pid="821" audio-pid="822" extra-pids="1001",82 无线加频\n{src_url}\n'
        )
        lineup, ch_map = build_lineup(channels, "http://127.0.0.1:5004", tuner_type="dvbt")
        discovery = DiscoveryServer(
            device_id="104FFFF1",
            base_url="http://127.0.0.1:5004",
            tuner_count=1,
            listen_ip="127.0.0.1",
            channel_map=ch_map,
            lineup=lineup,
            ffmpeg_enabled=False,
            raw_ts_passthrough=True,
            tuner_type="dvbt",
        )
        try:
            discovery._set_control_value("/tuner0/channel", "dvbt:21")
            discovery._set_control_value("/tuner0/program", "1")
            discovery._set_control_value("/tuner0/target", f"rtp://127.0.0.1:{rtp_port}")

            payload_sizes = []
            raw_timestamps = []
            deadline = time.monotonic() + 3.0
            while time.monotonic() < deadline and len(raw_timestamps) < 8:
                try:
                    datagram, _ = rtp_sock.recvfrom(4096)
                except socket.timeout:
                    continue
                self.assertEqual(len(datagram), 12 + (7 * TS_PACKET_SIZE))
                self.assertEqual(datagram[0], 0x80)
                self.assertEqual(datagram[1], 33)
                ts_val = int.from_bytes(datagram[4:8], "big")
                payload_sizes.append(len(datagram) - 12)
                has_raw_pid = False
                for off in range(12, len(datagram), TS_PACKET_SIZE):
                    self.assertEqual(datagram[off], 0x47)
                    pid = ((datagram[off + 1] & 0x1F) << 8) | datagram[off + 2]
                    if pid in (821, 822, 1001):
                        has_raw_pid = True
                if has_raw_pid:
                    raw_timestamps.append(ts_val)

            self.assertGreaterEqual(len(raw_timestamps), 8)
            self.assertTrue(all(size == 1316 for size in payload_sizes))
            for idx in range(1, len(raw_timestamps)):
                delta = (raw_timestamps[idx] - raw_timestamps[idx - 1]) & 0xFFFFFFFF
                self.assertGreater(delta, 0)
                self.assertLess(delta, 90000)
        finally:
            stop_feed.set()
            discovery._set_control_value("/tuner0/target", "none")
            rtp_sock.close()
            http_srv.shutdown()
            http_srv.server_close()

    def test_raw_ts_si_tsid_rewriter_aligns_pat_nit_sdt_and_eit_to_virtual_rf(self):
        channels = M3UParser.parse_text(
            '#EXTM3U\n#EXTINF:-1 tvg-chno="82" program-number="1" physical-channel="82",82 无线加频\nhttp://127.0.0.1:9/82\n'
        )
        lineup, ch_map = build_lineup(
            channels,
            "http://127.0.0.1:5004",
            tuner_type="dvbt",
            dvb_first_channel=76,
            dvb_last_channel=99,
            dvb_start_frequency=474000000,
        )
        discovery = DiscoveryServer(
            device_id="104FFFF1",
            base_url="http://127.0.0.1:5004",
            tuner_count=1,
            listen_ip="127.0.0.1",
            channel_map=ch_map,
            lineup=lineup,
            ffmpeg_enabled=False,
            raw_ts_passthrough=True,
            tuner_type="dvbt",
            dvb_first_channel=76,
            dvb_last_channel=99,
            dvb_start_frequency=474000000,
        )
        rewriter = discovery._make_si_tsid_rewriter(82)

        pat_sec = _wrap_psi_section(0x00, (1).to_bytes(2, "big") + b"\xC1\x00\x00" + (1).to_bytes(2, "big") + (0xE000 | 820).to_bytes(2, "big"))
        sdt_sec = _wrap_psi_section(0x42, (1).to_bytes(2, "big") + b"\xC1\x00\x00\x00\x01\xFF\x00\x01\xFC\x80\x00")
        nit_ts_entry = (1).to_bytes(2, "big") + (1).to_bytes(2, "big") + b"\xF0\x05\x41\x03\x00\x01\x11"
        nit_sec = _wrap_psi_section(0x40, (1).to_bytes(2, "big") + b"\xC1\x00\x00\xF0\x00" + (0xF000 | len(nit_ts_entry)).to_bytes(2, "big") + nit_ts_entry)
        eit_sec = _wrap_psi_section(0x4E, (1).to_bytes(2, "big") + b"\xC1\x00\x00\x00\x01\x00\x01\x00\x4E")
        dsmcc_pkt = _ts_packet(1001, b"\x3B\xF0\x10DSMCC", pusi=True, cc=3)

        out_pkts = []
        for pid, sec in ((0x0000, pat_sec), (0x0011, sdt_sec), (0x0010, nit_sec), (0x0012, eit_sec)):
            out_pkts.extend(rewriter(_ts_packet(pid, sec, pusi=True, cc=0)))
        out_pkts.extend(rewriter(dsmcc_pkt))

        self.assertEqual(out_pkts[-1], dsmcc_pkt)
        sections_by_pid = {}
        for pkt in out_pkts[:-1]:
            pid = ((pkt[1] & 0x1F) << 8) | pkt[2]
            sec_len = ((pkt[6] & 0x0F) << 8) | pkt[7]
            sec = pkt[5:5 + 3 + sec_len]
            self.assertEqual(discovery._mpeg_crc32(sec), 0)
            sections_by_pid[pid] = sec

        self.assertEqual(int.from_bytes(sections_by_pid[0x0000][3:5], "big"), 82)
        self.assertEqual(int.from_bytes(sections_by_pid[0x0011][3:5], "big"), 82)
        self.assertEqual(int.from_bytes(sections_by_pid[0x0012][8:10], "big"), 82)
        self.assertEqual(int.from_bytes(sections_by_pid[0x0010][12:14], "big"), 82)

    def test_raw_ts_si_rewriter_and_scan_support_custom_onid_and_program(self):
        channels = M3UParser.parse_text(
            '#EXTM3U\n#EXTINF:-1 tvg-chno="83" physical-channel="83" original-network-id="0x7ffe" program-number="83" pmt-pid="830",83 无线新闻\nhttp://127.0.0.1:9/83\n'
        )
        lineup, ch_map = build_lineup(
            channels,
            "http://127.0.0.1:5004",
            tuner_type="dvbt",
            dvb_first_channel=76,
            dvb_last_channel=99,
            dvb_start_frequency=474000000,
        )
        self.assertEqual(lineup[0]["OriginalNetworkID"], 0x7FFE)
        self.assertEqual(lineup[0]["ProgramNumber"], 83)

        discovery = DiscoveryServer(
            device_id="104FFFF1",
            base_url="http://127.0.0.1:5004",
            tuner_count=1,
            listen_ip="127.0.0.1",
            channel_map=ch_map,
            lineup=lineup,
            ffmpeg_enabled=False,
            raw_ts_passthrough=True,
            tuner_type="dvbt",
            dvb_first_channel=76,
            dvb_last_channel=99,
            dvb_start_frequency=474000000,
        )
        scan_secs = dict(discovery._build_dvb_si_sections(discovery._rf_channels[0]))
        self.assertEqual(int.from_bytes(scan_secs[0x0011][8:10], "big"), 0x7FFE)
        self.assertEqual(int.from_bytes(scan_secs[0x0011][11:13], "big"), 83)
        self.assertEqual(int.from_bytes(scan_secs[0x0010][14:16], "big"), 0x7FFE)

        rewriter = discovery._make_si_tsid_rewriter(83, target_onid=0x7FFE, target_program=83, target_pmt_pid=830)
        pat_sec = _wrap_psi_section(0x00, (1).to_bytes(2, "big") + b"\xC1\x00\x00" + (1).to_bytes(2, "big") + (0xE000 | 830).to_bytes(2, "big"))
        pmt_sec = _wrap_psi_section(0x02, (1).to_bytes(2, "big") + b"\xC1\x00\x00\xE3\x3F\xF0\x00\x0B\xE3\xE9\xF0\x00")
        sdt_sec = _wrap_psi_section(0x42, (1).to_bytes(2, "big") + b"\xC1\x00\x00\x00\x01\xFF\x00\x01\xFC\x80\x00")
        nit_ts_entry = (1).to_bytes(2, "big") + (1).to_bytes(2, "big") + b"\xF0\x0B\x41\x03\x00\x01\x11\x83\x04\x00\x01\xFC\x09"
        nit_sec = _wrap_psi_section(0x40, (1).to_bytes(2, "big") + b"\xC1\x00\x00\xF0\x00" + (0xF000 | len(nit_ts_entry)).to_bytes(2, "big") + nit_ts_entry)
        eit_sec = _wrap_psi_section(0x4E, (1).to_bytes(2, "big") + b"\xC1\x00\x00\x00\x01\x00\x01\x00\x4E")
        dsmcc_pkt = _ts_packet(1001, b"\x3B\xF0\x10DSMCC", pusi=True, cc=3)

        out_pkts = []
        for pid, sec in ((0x0000, pat_sec), (830, pmt_sec), (0x0011, sdt_sec), (0x0010, nit_sec), (0x0012, eit_sec)):
            out_pkts.extend(rewriter(_ts_packet(pid, sec, pusi=True, cc=0)))
        out_pkts.extend(rewriter(dsmcc_pkt))

        self.assertEqual(out_pkts[-1], dsmcc_pkt)
        sections_by_pid = {}
        for pkt in out_pkts[:-1]:
            pid = ((pkt[1] & 0x1F) << 8) | pkt[2]
            sec_len = ((pkt[6] & 0x0F) << 8) | pkt[7]
            sec = pkt[5:5 + 3 + sec_len]
            self.assertEqual(discovery._mpeg_crc32(sec), 0)
            sections_by_pid[pid] = sec

        self.assertEqual(int.from_bytes(sections_by_pid[0x0000][3:5], "big"), 83)
        self.assertEqual(int.from_bytes(sections_by_pid[0x0000][8:10], "big"), 83)
        self.assertEqual(int.from_bytes(sections_by_pid[830][3:5], "big"), 83)
        self.assertEqual(int.from_bytes(sections_by_pid[0x0011][3:5], "big"), 83)
        self.assertEqual(int.from_bytes(sections_by_pid[0x0011][8:10], "big"), 0x7FFE)
        self.assertEqual(int.from_bytes(sections_by_pid[0x0011][11:13], "big"), 83)
        self.assertEqual(int.from_bytes(sections_by_pid[0x0012][3:5], "big"), 83)
        self.assertEqual(int.from_bytes(sections_by_pid[0x0012][8:10], "big"), 83)
        self.assertEqual(int.from_bytes(sections_by_pid[0x0012][10:12], "big"), 0x7FFE)
        self.assertEqual(int.from_bytes(sections_by_pid[0x0010][12:14], "big"), 83)
        self.assertEqual(int.from_bytes(sections_by_pid[0x0010][14:16], "big"), 0x7FFE)
        self.assertEqual(int.from_bytes(sections_by_pid[0x0010][20:22], "big"), 83)
        self.assertEqual(int.from_bytes(sections_by_pid[0x0010][25:27], "big"), 83)


if __name__ == "__main__":
    unittest.main()

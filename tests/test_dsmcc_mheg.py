import struct
import unittest
import zlib

from hdhr_proxy.discovery import DiscoveryServer
from hdhr_proxy.dsmcc import (
    DsmccMhegInputRegisterRewriter,
    _default_crc32,
    patch_biop_module_payload,
)
from hdhr_proxy.ts_probe import TS_PACKET_SIZE


def _crc_section(header_without_crc: bytes) -> bytes:
    return header_without_crc + _default_crc32(header_without_crc).to_bytes(4, "big")


def _build_biop_file(obj_key: bytes, body: bytes) -> bytes:
    kind = b"fil\x00"
    msg_body = (
        struct.pack(">I", 4 + len(body))
        + struct.pack(">I", len(body))
        + body
    )
    payload = (
        bytes([len(obj_key)])
        + obj_key
        + struct.pack(">I", len(kind))
        + kind
        + struct.pack(">H", 0)
        + bytes([0])
        + msg_body
    )
    return b"BIOP\x01\x00\x00\x00" + struct.pack(">I", len(payload)) + payload


def _build_biop_dir(obj_key: bytes, marker: bytes) -> bytes:
    kind = b"dir\x00"
    msg_body = struct.pack(">I", len(marker)) + marker
    payload = (
        bytes([len(obj_key)])
        + obj_key
        + struct.pack(">I", len(kind))
        + kind
        + struct.pack(">H", 0)
        + bytes([0])
        + msg_body
    )
    return b"BIOP\x01\x00\x00\x00" + struct.pack(">I", len(payload)) + payload


def _build_dii_section(
    tid_ext: int,
    blk_sz: int,
    mods: list,
    dl_id: int = 1,
    ver: int = 0,
) -> bytes:
    body = bytearray()
    body.extend(struct.pack(">HBBB", tid_ext, 0xC1 | ((ver & 0x1F) << 1), 0, 0))
    dsmcc = bytearray()
    dsmcc.extend(struct.pack(">IHBBII", dl_id, blk_sz, 0, 0, 0, 0))
    dsmcc.extend(struct.pack(">HH", 0, len(mods)))
    for mid, msz, mver, minfo in mods:
        dsmcc.extend(struct.pack(">HIBB", mid, msz, mver, len(minfo)))
        dsmcc.extend(minfo)
    hdr = b"\x11\x03\x10\x02" + struct.pack(">IBBH", 0x8CF70003, 0xFF, 0, len(dsmcc))
    full_body = bytes(body) + hdr + bytes(dsmcc)
    sec_hdr = bytes([0x3B]) + (0xB000 | (len(full_body) + 4)).to_bytes(2, "big") + full_body
    return _crc_section(sec_hdr)


def _build_ddb_sections(
    mod_id: int,
    mver: int,
    blk_sz: int,
    payload: bytes,
    dl_id: int = 1,
) -> list:
    chunks = [payload[i:i + blk_sz] for i in range(0, len(payload), blk_sz)] or [b""]
    last_sec = (len(chunks) - 1) & 0xFF
    out = []
    for bno, chunk in enumerate(chunks):
        body = bytearray()
        body.extend(struct.pack(">HBB", mod_id, 0xC1 | ((mver & 0x1F) << 1), bno & 0xFF))
        body.append(last_sec)
        body.extend(b"\x11\x03\x10\x03")
        body.extend(struct.pack(">IBBH", dl_id, 0xFF, 0, 6 + len(chunk)))
        body.extend(struct.pack(">HBBH", mod_id, mver & 0xFF, 0xFF, bno))
        body.extend(chunk)
        sec_hdr = bytes([0x3C]) + (0xB000 | (len(body) + 4)).to_bytes(2, "big") + bytes(body)
        out.append(_crc_section(sec_hdr))
    return out


def _reassemble_sections(ts_packets: list, target_pid: int) -> list:
    buf = bytearray()
    out = []
    for pkt in ts_packets:
        pid = ((pkt[1] & 0x1F) << 8) | pkt[2]
        if pid != target_pid:
            continue
        pusi = bool(pkt[1] & 0x40)
        pay = pkt[4:]
        if pusi:
            ptr = pay[0]
            if ptr > 0 and buf:
                buf.extend(pay[1:1 + ptr])
            if buf:
                while len(buf) >= 3 and buf[0] != 0xFF:
                    slen = ((buf[1] & 0x0F) << 8) | buf[2]
                    if len(buf) < 3 + slen:
                        break
                    out.append(bytes(buf[:3 + slen]))
                    del buf[:3 + slen]
            buf = bytearray(pay[1 + ptr:])
        else:
            buf.extend(pay)
        while len(buf) >= 3 and buf[0] != 0xFF:
            slen = ((buf[1] & 0x0F) << 8) | buf[2]
            if len(buf) < 3 + slen:
                break
            out.append(bytes(buf[:3 + slen]))
            del buf[:3 + slen]
    return out


class DsmccMhegRewriterTests(unittest.TestCase):
    def test_patch_biop_module_rewrites_only_mheg_c51_values(self):
        # 0xA1 Scene with [C51] (primitive tag 0x9F 0x33) = 0x0E -> 0x04
        scene_0e = b"\xA1\x04\x9F\x33\x01\x0E"
        # 0xA1 Scene with [C51] = 0x0D -> 0x05
        scene_0d = b"\xA1\x04\x9F\x33\x01\x0D"
        # 0xA0 Application with [C51] = 0x03 (unchanged)
        app_03 = b"\xA0\x04\x9F\x33\x01\x03"
        # Plain text asset happens to contain 9F 33 01 0E -> untouched
        txt_asset = b"TEXT\x9F\x33\x01\x0E"
        raw_mod = (
            _build_biop_dir(b"0000", b"\x9F\x33\x01\x0E")
            + _build_biop_file(b"0001", scene_0e)
            + _build_biop_file(b"0002", scene_0d)
            + _build_biop_file(b"0003", app_03)
            + _build_biop_file(b"0004", txt_asset)
        )
        comp = zlib.compress(raw_mod, 9)
        patched_comp, changed = patch_biop_module_payload(comp, is_zlib=True)
        self.assertEqual(changed, 2)
        dec = zlib.decompress(patched_comp)
        self.assertEqual(len(dec), len(raw_mod))
        self.assertIn(b"\xA1\x04\x9F\x33\x01\x04", dec)
        self.assertIn(b"\xA1\x04\x9F\x33\x01\x05", dec)
        self.assertIn(b"\xA0\x04\x9F\x33\x01\x03", dec)
        self.assertIn(txt_asset, dec)
        self.assertIn(b"\x9F\x33\x01\x0E", dec)  # from dir + txt_asset, never scene_0e

    def test_rewriter_holds_initial_dii_and_emits_consistent_sizes_and_crc(self):
        dir_raw = _build_biop_dir(b"dir0", b"root")
        # Construct repetitive uncompressed padding in another BIOP file vs uncompressible-ish scenes to test multi-block
        scene_0e = b"\xA1\x04\x9F\x33\x01\x0E"
        scene_0d = b"\xA1\x04\x9F\x33\x01\x0D"
        mheg_raw = (
            _build_biop_file(b"s001", scene_0e)
            + _build_biop_file(b"s002", scene_0d)
            + _build_biop_file(b"txt1", bytes((i * 37) & 0xFF for i in range(180)))
        )
        mheg_comp = zlib.compress(mheg_raw, 9)
        blk_sz = 90
        mod1_info = (b"\xff" * 12) + b"\x01\x00\x00\x00\x17\x00\x07\x09\x05\xf8" + len(mheg_raw).to_bytes(4, "big")
        dii = _build_dii_section(
            tid_ext=2,
            blk_sz=blk_sz,
            mods=[
                (0, len(dir_raw), 1, b"\xff" * 12 + b"\x00\x00"),
                (1, len(mheg_comp), 1, mod1_info),
            ],
        )
        ddbs_0 = _build_ddb_sections(0, 1, blk_sz, dir_raw)
        ddbs_1 = _build_ddb_sections(1, 1, blk_sz, mheg_comp)

        rewriter = DsmccMhegInputRegisterRewriter(hold_small_limit=4096, hold_timeout_sec=10.0)
        # First DII is held while mod 0 and mod 1 finish.
        self.assertEqual(rewriter.process_section(dii), [])
        self.assertEqual(rewriter.process_section(ddbs_0[0]), [])
        for blk in ddbs_1[:-1]:
            self.assertEqual(rewriter.process_section(blk), [])

        emitted = rewriter.process_section(ddbs_1[-1])
        self.assertTrue(len(emitted) >= 3)
        self.assertEqual(emitted[0][0], 0x3B)  # DII emitted first
        self.assertEqual(_default_crc32(emitted[0]), 0)

        parsed_dii = rewriter._parse_dii(emitted[0])
        self.assertIsNotNone(parsed_dii)
        _, _, out_mods = parsed_dii
        out_mod1 = [m for m in out_mods if m[0] == 1][0]

        out_ddbs_1 = [s for s in emitted[1:] if s[0] == 0x3C and struct.unpack_from(">H", s, 20)[0] == 1]
        for s in out_ddbs_1:
            self.assertEqual(_default_crc32(s), 0)
        rebuilt = b"".join(s[26:-4] for s in out_ddbs_1)
        self.assertEqual(out_mod1[1], len(rebuilt))
        dec = zlib.decompress(rebuilt)
        self.assertIn(b"\xA1\x04\x9F\x33\x01\x04", dec)
        self.assertIn(b"\xA1\x04\x9F\x33\x01\x05", dec)

    def test_si_tsid_rewriter_auto_detects_dsmcc_pid_from_pmt(self):
        srv = DiscoveryServer.__new__(DiscoveryServer)
        rewriter = srv._make_si_tsid_rewriter(target_tsid=83, target_onid=0x7FFE, target_program=83, target_pmt_pid=830)

        # Build PAT (program 1 -> PMT 830) and PMT (program 1, stream_type=0x0B PID 1001)
        pat_body = struct.pack(">HBBBHH", 1, 0xC1, 0, 0, 1, 0xE000 | 830)
        pat = _crc_section(b"\x00" + (0xB000 | (len(pat_body) + 4)).to_bytes(2, "big") + pat_body)
        pmt_body = struct.pack(">HBBBHH", 1, 0xC1, 0, 0, 0xE000 | 831, 0xF000)
        pmt_body += struct.pack(">BHH", 0x0B, 0xE000 | 1001, 0xF000)
        pmt = _crc_section(b"\x02" + (0xB000 | (len(pmt_body) + 4)).to_bytes(2, "big") + pmt_body)

        scene_comp = zlib.compress(_build_biop_file(b"0001", b"\xA1\x04\x9F\x33\x01\x0E"), 9)
        dii = _build_dii_section(
            tid_ext=2,
            blk_sz=4066,
            mods=[(1, len(scene_comp), 1, b"\xff" * 12 + b"\x00\x00")],
        )
        ddbs = _build_ddb_sections(1, 1, 4066, scene_comp)

        in_pkts = []
        cc = {}
        for pid, sec in [(0x0000, pat), (830, pmt), (1001, dii), (1001, ddbs[0])]:
            pkts, cc[pid] = srv._packetize_psi_section(pid, sec, cc.get(pid, 0))
            in_pkts.extend(pkts)

        out_pkts = []
        for p in in_pkts:
            self.assertEqual(len(p), TS_PACKET_SIZE)
            out_pkts.extend(rewriter(p))

        dsmcc_secs = _reassemble_sections(out_pkts, 1001)
        self.assertEqual(len(dsmcc_secs), 2)
        self.assertEqual(dsmcc_secs[0][0], 0x3B)
        self.assertEqual(dsmcc_secs[1][0], 0x3C)
        dec = zlib.decompress(dsmcc_secs[1][26:-4])
        self.assertIn(b"\xA1\x04\x9F\x33\x01\x04", dec)


if __name__ == "__main__":
    unittest.main()

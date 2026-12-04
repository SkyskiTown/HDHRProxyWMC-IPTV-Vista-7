"""DSM-CC / MHEG-5 compatibility helpers for raw MPEG-TS passthrough.

TVB Hong Kong DTT broadcasts use HK-specific MHEG-5 ``InputEventRegister``
(`C51`) values such as ``14`` (``0x0E``) and ``13`` (``0x0D``) inside live
DSM-CC object carousel scenes. Windows Media Center's ``MhegVM.dll`` only
recognizes UK Freeview ``InputEventRegister`` values ``3``, ``4``, and ``5``
(where ``4`` enables numeric keypad/digit ``0-9`` input and ``5`` enables
arrow/OK navigation without digits). Unknown register values cause ``MhegVM``
to fall back to ``RUNNING_KEY_MODE_NONE`` and reject keyboard digits.

This module provides a deterministic ASN.1 BER/DER + BIOP + DSM-CC DII/DDB
section rewriter that maps HK ``0x0E -> 0x04`` and ``0x0D -> 0x05`` on the fly
while preserving uncompressed offsets and keeping DII metadata and CRC-32 values
consistent with the emitted DDB sections.
"""

from __future__ import annotations

import struct
import time
import zlib
from typing import Callable, Dict, List, Mapping, Optional, Tuple


DEFAULT_INPUT_EVENT_REGISTER_MAP: Dict[int, int] = {
    0x0E: 0x04,  # HK portal/stock/digit scenes -> UK profile 4 (digits 0-9 + nav + color)
    0x0D: 0x05,  # HK transition/nav scenes -> UK profile 5 (nav + OK + color)
}


def _default_crc32(data: bytes) -> int:
    crc = 0xFFFFFFFF
    for byte in data:
        crc ^= byte << 24
        for _ in range(8):
            if crc & 0x80000000:
                crc = ((crc << 1) ^ 0x04C11DB7) & 0xFFFFFFFF
            else:
                crc = (crc << 1) & 0xFFFFFFFF
    return crc


def patch_mheg_input_event_register(
    buf: bytearray,
    start: int,
    end: int,
    mapping: Optional[Mapping[int, int]] = None,
) -> int:
    """Rewrite context-specific ASN.1 `[51]` (InputEventRegister) in place."""
    reg_map = DEFAULT_INPUT_EVENT_REGISTER_MAP if mapping is None else mapping
    pos = start
    changed = 0
    while pos < end:
        t0 = buf[pos]
        pos += 1
        cls = (t0 >> 6) & 3
        cons = (t0 >> 5) & 1
        tag = t0 & 0x1F
        if tag == 0x1F:
            tag = 0
            while pos < end:
                tb = buf[pos]
                pos += 1
                tag = (tag << 7) | (tb & 0x7F)
                if not (tb & 0x80):
                    break
        if pos >= end:
            break
        lb = buf[pos]
        pos += 1
        if lb & 0x80:
            n = lb & 0x7F
            if n == 0 or pos + n > end:
                break
            length = int.from_bytes(buf[pos:pos + n], "big")
            pos += n
        else:
            length = lb
        if length < 0 or pos + length > end:
            break
        if cls == 2 and tag == 51 and not cons and length == 1:
            new_val = reg_map.get(buf[pos])
            if new_val is not None and new_val != buf[pos]:
                buf[pos] = new_val & 0xFF
                changed += 1
        elif cons:
            changed += patch_mheg_input_event_register(buf, pos, pos + length, reg_map)
        pos += length
    return changed


def _looks_like_zlib(data: bytes) -> bool:
    if len(data) < 6 or data[0] != 0x78:
        return False
    cmf_flg = (data[0] << 8) | data[1]
    return (cmf_flg % 31) == 0


def patch_biop_module_payload(
    payload: bytes,
    is_zlib: Optional[bool] = None,
    mapping: Optional[Mapping[int, int]] = None,
) -> Tuple[bytes, int]:
    """Patch MHEG scenes inside a DSM-CC BIOP module payload.

    Returns ``(new_payload, changed_count)``. When ``changed_count == 0``, the
    original ``payload`` bytes are returned unmodified without recompression.
    """
    compressed = _looks_like_zlib(payload) if is_zlib is None else bool(is_zlib)
    if compressed:
        try:
            raw = zlib.decompress(payload)
        except zlib.error:
            return payload, 0
    else:
        raw = payload

    if len(raw) < 12 or raw[:4] != b"BIOP":
        return payload, 0

    buf = bytearray(raw)
    pos = 0
    total_changed = 0
    while pos + 12 <= len(buf) and buf[pos:pos + 4] == b"BIOP":
        msg_size = struct.unpack_from(">I", buf, pos + 8)[0]
        msg_end = pos + 12 + msg_size
        if msg_size < 5 or msg_end > len(buf):
            break
        key_len = buf[pos + 12]
        kp = pos + 13 + key_len
        if kp + 4 <= msg_end:
            kind_len = struct.unpack_from(">I", buf, kp)[0]
            kp_end = kp + 4 + kind_len
            if kp_end + 2 <= msg_end and bytes(buf[kp + 4:kp_end]) == b"fil\x00":
                info_len = struct.unpack_from(">H", buf, kp_end)[0]
                sp = kp_end + 2 + info_len
                if sp < msg_end:
                    ctx_cnt = buf[sp]
                    sp += 1
                    valid = True
                    for _ in range(ctx_cnt):
                        if sp + 6 > msg_end:
                            valid = False
                            break
                        sp += 4
                        clen = struct.unpack_from(">H", buf, sp)[0]
                        sp += 2 + clen
                    if valid and sp + 8 <= msg_end:
                        content_len = struct.unpack_from(">I", buf, sp + 4)[0]
                        bstart = sp + 8
                        bend = bstart + content_len
                        if content_len > 0 and bend <= msg_end and buf[bstart] in (0xA0, 0xA1):
                            total_changed += patch_mheg_input_event_register(buf, bstart, bend, mapping)
        pos = msg_end

    if total_changed == 0:
        return payload, 0
    if compressed:
        return zlib.compress(bytes(buf), 9), total_changed
    return bytes(buf), total_changed


def _dii_modinfo_is_zlib(mod_info: bytes) -> Optional[bool]:
    # BIOP::ModuleInfo: moduleTimeOut(4) + blockTimeOut(4) + minBlockTime(4) + taps_count(1) + taps... + userInfoLength(1) + descriptors
    if len(mod_info) < 14:
        return None
    pos = 12
    taps_count = mod_info[pos]
    pos += 1
    for _ in range(taps_count):
        if pos + 7 > len(mod_info):
            return None
        selector_len = mod_info[pos + 6]
        pos += 7 + selector_len
    if pos >= len(mod_info):
        return None
    uinfo_len = mod_info[pos]
    pos += 1
    end = min(len(mod_info), pos + uinfo_len)
    while pos + 2 <= end:
        tag = mod_info[pos]
        dlen = mod_info[pos + 1]
        dstart = pos + 2
        if tag == 0x09 and dlen >= 5 and dstart + 5 <= end:
            return mod_info[dstart] == 0xF8
        pos = dstart + dlen
    return None


class DsmccMhegInputRegisterRewriter:
    """Stateful DSM-CC DII/DDB section rewriter for a single PID (``0x0B``)."""

    def __init__(
        self,
        crc32_fn: Callable[[bytes], int] = _default_crc32,
        hold_small_limit: int = 24576,
        hold_timeout_sec: float = 3.5,
        now_fn: Callable[[], float] = time.monotonic,
        mapping: Optional[Mapping[int, int]] = None,
    ):
        self._crc32 = crc32_fn
        self._hold_small_limit = max(0, int(hold_small_limit))
        self._hold_timeout_sec = max(0.0, float(hold_timeout_sec))
        self._now = now_fn
        self._mapping = mapping

        self._dii_modules: Dict[int, Dict[str, object]] = {}
        self._pending_dii: Dict[int, bytes] = {}
        self._dii_released: bool = False
        self._first_dii_at: Optional[float] = None
        self._dii_ver_bump: int = 0

        self._mod_blocks: Dict[Tuple[int, int], Dict[int, bytes]] = {}
        self._mod_templates: Dict[Tuple[int, int], bytes] = {}
        self._mod_pending_sections: Dict[Tuple[int, int], Dict[int, bytes]] = {}
        self._mod_decision: Dict[Tuple[int, int], Dict[str, object]] = {}
        self._rewritten_by_id: Dict[int, Dict[str, object]] = {}

    def process_section(self, section: bytes) -> List[bytes]:
        if len(section) < 12 or (section[1] & 0x80) == 0:
            return [section]
        if self._crc32(section) != 0:
            return [section]
        table_id = section[0]
        if table_id == 0x3B and len(section) >= 24 and section[8] == 0x11 and section[10:12] == b"\x10\x02":
            return self._handle_dii(section)
        if table_id == 0x3C and len(section) >= 26 and section[8] == 0x11 and section[10:12] == b"\x10\x03":
            return self._handle_ddb(section)
        return self._maybe_flush_initial_dii() + [section]

    def _parse_dii(self, section: bytes) -> Optional[Tuple[int, int, List[Tuple[int, int, int, bytes]]]]:
        adapt_len = section[17]
        pos = 8 + 12 + adapt_len
        end = len(section) - 4
        if pos + 18 > end:
            return None
        tid_ext = struct.unpack_from(">H", section, 3)[0]
        _dl_id, blk_sz = struct.unpack_from(">IH", section, pos)
        pos += 16
        compat_len = struct.unpack_from(">H", section, pos)[0]
        pos += 2 + compat_len
        if pos + 2 > end:
            return None
        num_mods = struct.unpack_from(">H", section, pos)[0]
        pos += 2
        mods: List[Tuple[int, int, int, bytes]] = []
        for _ in range(num_mods):
            if pos + 8 > end:
                return None
            mid, msz, mver, milen = struct.unpack_from(">HIBB", section, pos)
            mod_info = section[pos + 8:pos + 8 + milen]
            if pos + 8 + milen > end:
                return None
            mods.append((mid, msz, mver, mod_info))
            pos += 8 + milen
        return tid_ext, blk_sz, mods

    def _rewrite_dii_section(self, section: bytes) -> bytes:
        adapt_len = section[17]
        pos = 8 + 12 + adapt_len + 16
        compat_len = struct.unpack_from(">H", section, pos)[0]
        pos += 2 + compat_len
        num_mods = struct.unpack_from(">H", section, pos)[0]
        pos += 2
        buf = bytearray(section[:-4])
        changed = False
        if self._dii_ver_bump:
            orig_ver = (buf[5] >> 1) & 0x1F
            new_ver = (orig_ver + self._dii_ver_bump) & 0x1F
            buf[5] = (buf[5] & 0xC1) | (new_ver << 1)
            changed = True
        for _ in range(num_mods):
            mid, msz, mver, milen = struct.unpack_from(">HIBB", buf, pos)
            patch = self._rewritten_by_id.get(mid)
            if patch and int(patch["orig_ver"]) == mver:
                new_size = int(patch["new_size"])
                new_mver = int(patch["new_ver"])
                if new_size != msz:
                    struct.pack_into(">I", buf, pos + 2, new_size)
                    changed = True
                if new_mver != mver:
                    buf[pos + 6] = new_mver & 0xFF
                    changed = True
            pos += 8 + milen
        if not changed:
            return section
        raw = bytes(buf)
        return raw + self._crc32(raw).to_bytes(4, "big")

    def _small_modules_ready(self) -> bool:
        if not self._dii_modules:
            return False
        for mid, info in self._dii_modules.items():
            size = int(info["size"])
            ver = int(info["ver"])
            if 0 < size <= self._hold_small_limit and (mid, ver) not in self._mod_decision:
                return False
        return True

    def _maybe_flush_initial_dii(self) -> List[bytes]:
        if self._dii_released or not self._pending_dii:
            return []
        timed_out = (
            self._first_dii_at is not None
            and (self._now() - self._first_dii_at) >= self._hold_timeout_sec
        )
        if not self._small_modules_ready() and not timed_out:
            return []

        self._dii_released = True
        out: List[bytes] = []
        for tid_ext in sorted(self._pending_dii):
            out.append(self._rewrite_dii_section(self._pending_dii[tid_ext]))
        self._pending_dii.clear()

        for key in list(self._mod_pending_sections.keys()):
            if key in self._mod_decision:
                out.extend(self._flush_decided_pending(key))
        return out

    def _flush_decided_pending(self, key: Tuple[int, int]) -> List[bytes]:
        pending = self._mod_pending_sections.pop(key, None)
        dec = self._mod_decision.get(key)
        if not dec or not pending:
            return []
        if dec["status"] == "passthrough":
            return [pending[bno] for bno in sorted(pending)]
        total_blocks = int(dec["total_blocks"])
        ddb_sections: Dict[int, bytes] = dec["ddb_sections"]  # type: ignore[assignment]
        return [ddb_sections[i] for i in range(total_blocks)]

    def _handle_dii(self, section: bytes) -> List[bytes]:
        parsed = self._parse_dii(section)
        if parsed is None:
            return [section]
        tid_ext, blk_sz, mods = parsed
        for mid, msz, mver, mod_info in mods:
            self._dii_modules[mid] = {
                "size": msz,
                "ver": mver,
                "blk_sz": blk_sz,
                "is_zlib": _dii_modinfo_is_zlib(mod_info),
            }
            # Try completing any module whose blocks arrived before this DII.
            self._try_finalize_module((mid, mver))

        if not self._dii_released:
            if self._first_dii_at is None:
                self._first_dii_at = self._now()
            self._pending_dii[tid_ext] = section
            return self._maybe_flush_initial_dii()
        return [self._rewrite_dii_section(section)]

    def _build_ddb_sections(
        self,
        template: bytes,
        mod_id: int,
        new_ver: int,
        blk_sz: int,
        payload: bytes,
    ) -> Tuple[Dict[int, bytes], int]:
        adapt_len = template[17]
        mpos = 8 + 12 + adapt_len
        dl_id = template[12:16]
        adapt_bytes = template[20:20 + adapt_len]
        chunks = [payload[i:i + blk_sz] for i in range(0, len(payload), blk_sz)] or [b""]
        total_blocks = len(chunks)
        last_sec = (total_blocks - 1) & 0xFF
        ddb_map: Dict[int, bytes] = {}
        for bno, chunk in enumerate(chunks):
            msg_len = 6 + adapt_len + len(chunk)
            body = bytearray()
            body.extend(mod_id.to_bytes(2, "big"))
            body.append(0xC1 | ((new_ver & 0x1F) << 1))
            body.append(bno & 0xFF)
            body.append(last_sec)
            body.extend(b"\x11\x03\x10\x03")
            body.extend(dl_id)
            body.append(0xFF)
            body.append(adapt_len)
            body.extend(msg_len.to_bytes(2, "big"))
            body.extend(adapt_bytes)
            body.extend(struct.pack(">HBBH", mod_id, new_ver & 0xFF, 0xFF, bno))
            body.extend(chunk)
            sec_len = len(body) + 4
            head = bytes([0x3C]) + (0xB000 | sec_len).to_bytes(2, "big") + bytes(body)
            ddb_map[bno] = head + self._crc32(head).to_bytes(4, "big")
        return ddb_map, total_blocks

    def _try_finalize_module(self, key: Tuple[int, int]) -> None:
        if key in self._mod_decision:
            return
        mid, orig_ver = key
        info = self._dii_modules.get(mid)
        if not info or int(info["ver"]) != orig_ver:
            return
        orig_size = int(info["size"])
        blk_sz = int(info["blk_sz"])
        if orig_size <= 0 or blk_sz <= 0:
            self._mod_decision[key] = {"status": "passthrough"}
            self._mod_blocks.pop(key, None)
            self._mod_templates.pop(key, None)
            return
        expected_blocks = (orig_size + blk_sz - 1) // blk_sz
        blks = self._mod_blocks.get(key)
        if not blks or len(blks) < expected_blocks:
            return
        if not all(i in blks for i in range(expected_blocks)):
            return

        raw_mod = b"".join(blks[i] for i in range(expected_blocks))[:orig_size]
        template = self._mod_templates.pop(key, None)
        self._mod_blocks.pop(key, None)
        if len(raw_mod) < orig_size or template is None:
            self._mod_decision[key] = {"status": "passthrough"}
            return

        is_zlib = info.get("is_zlib")
        patched, changed = patch_biop_module_payload(
            raw_mod,
            is_zlib=is_zlib if isinstance(is_zlib, bool) else None,
            mapping=self._mapping,
        )
        if changed == 0:
            self._mod_decision[key] = {"status": "passthrough"}
            return

        if self._dii_released:
            self._dii_ver_bump = (self._dii_ver_bump + 1) & 0x1F
            new_ver = (orig_ver + 1) & 0xFF
        else:
            new_ver = orig_ver

        ddb_sections, total_blocks = self._build_ddb_sections(template, mid, new_ver, blk_sz, patched)
        dec = {
            "status": "rewritten",
            "orig_ver": orig_ver,
            "new_ver": new_ver,
            "new_size": len(patched),
            "ddb_sections": ddb_sections,
            "total_blocks": total_blocks,
            "orig_blocks": expected_blocks,
        }
        self._mod_decision[key] = dec
        self._rewritten_by_id[mid] = dec

    def _emit_rewritten_block(self, dec: Dict[str, object], blk_no: int) -> List[bytes]:
        total_blocks = int(dec["total_blocks"])
        orig_blocks = int(dec["orig_blocks"])
        ddb_sections: Dict[int, bytes] = dec["ddb_sections"]  # type: ignore[assignment]
        if blk_no < total_blocks and blk_no in ddb_sections:
            out = [ddb_sections[blk_no]]
            if blk_no == orig_blocks - 1 and total_blocks > orig_blocks:
                for extra in range(orig_blocks, total_blocks):
                    out.append(ddb_sections[extra])
            return out
        return []

    def _handle_ddb(self, section: bytes) -> List[bytes]:
        adapt_len = section[17]
        mpos = 8 + 12 + adapt_len
        if mpos + 6 > len(section) - 4:
            return [section]
        mid, mver, _resv, blk_no = struct.unpack_from(">HBBH", section, mpos)
        key = (mid, mver)
        blk_data = section[mpos + 6:-4]

        dec = self._mod_decision.get(key)
        if dec is not None:
            out = self._maybe_flush_initial_dii()
            if dec["status"] == "passthrough":
                return out + [section]
            return out + self._emit_rewritten_block(dec, blk_no)

        blks = self._mod_blocks.setdefault(key, {})
        # Evict any older incomplete version of the same moduleId so carousel updates stay bounded.
        stale_keys = [k for k in self._mod_blocks if k[0] == mid and k != key]
        for sk in stale_keys:
            self._mod_blocks.pop(sk, None)
            self._mod_templates.pop(sk, None)
            self._mod_pending_sections.pop(sk, None)
        blks.setdefault(blk_no, blk_data)
        self._mod_templates.setdefault(key, section)
        pending = self._mod_pending_sections.setdefault(key, {})
        pending.setdefault(blk_no, section)

        self._try_finalize_module(key)
        out = self._maybe_flush_initial_dii()
        if self._dii_released and key in self._mod_decision and key in self._mod_pending_sections:
            out.extend(self._flush_decided_pending(key))
        return out

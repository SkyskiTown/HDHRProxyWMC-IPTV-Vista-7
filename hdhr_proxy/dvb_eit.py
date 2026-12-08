import logging
import threading
import time
import xml.etree.ElementTree as ET
import zlib
from datetime import datetime, timedelta, timezone
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

from .m3u_parser import M3UChannel
from .xmltv import XMLTVData, load_xmltv, resolve_channel_xmltv_ids

logger = logging.getLogger(__name__)

DVB_EIT_PID = 0x0012
TS_PACKET_SIZE = 188
_MAX_EIT_SECTION_EVENT_BYTES = 3800


def mpeg_crc32(data: bytes) -> int:
    crc = 0xFFFFFFFF
    for byte in data:
        crc ^= byte << 24
        for _ in range(8):
            if crc & 0x80000000:
                crc = ((crc << 1) ^ 0x04C11DB7) & 0xFFFFFFFF
            else:
                crc = (crc << 1) & 0xFFFFFFFF
    return crc


def _to_bcd(value: int) -> int:
    value = max(0, min(99, int(value)))
    return ((value // 10) << 4) | (value % 10)


def encode_mjd_utc(dt: datetime) -> bytes:
    """Encode UTC datetime as 5-byte DVB MJD + BCD HHMMSS (ETSI EN 300 468 Annex C)."""
    utc = dt.astimezone(timezone.utc)
    year = utc.year
    month = utc.month
    day = utc.day
    l_val = 1 if month in (1, 2) else 0
    mjd = 14956 + day + int((year - 1900 - l_val) * 365.25) + int((month + 1 + l_val * 12) * 30.6001)
    return bytes([
        (mjd >> 8) & 0xFF,
        mjd & 0xFF,
        _to_bcd(utc.hour),
        _to_bcd(utc.minute),
        _to_bcd(utc.second),
    ])


def encode_duration_bcd(seconds: int) -> bytes:
    total = max(0, int(seconds))
    hours = min(99, total // 3600)
    minutes = (total % 3600) // 60
    secs = total % 60
    return bytes([_to_bcd(hours), _to_bcd(minutes), _to_bcd(secs)])


def parse_xmltv_timestamp(value: str) -> Optional[datetime]:
    raw = (value or "").strip()
    if not raw:
        return None
    parts = raw.split()
    base = parts[0]
    if len(base) < 12:
        return None
    if len(base) == 12:
        base += "00"
    try:
        naive = datetime.strptime(base[:14], "%Y%m%d%H%M%S")
    except ValueError:
        return None

    offset = timezone.utc
    if len(parts) >= 2:
        tz_str = parts[1].strip()
        if tz_str in ("UTC", "GMT", "Z"):
            offset = timezone.utc
        elif len(tz_str) in (5, 3) and tz_str[0] in ("+", "-"):
            sign = 1 if tz_str[0] == "+" else -1
            digits = tz_str[1:]
            if digits.isdigit():
                hours = int(digits[:2])
                minutes = int(digits[2:4]) if len(digits) == 4 else 0
                offset = timezone(sign * timedelta(hours=hours, minutes=minutes))
    return naive.replace(tzinfo=offset).astimezone(timezone.utc)


def _clean_text(value: str) -> str:
    if not value:
        return ""
    cleaned = " ".join(value.replace("\r", " ").replace("\n", " ").split())
    return "".join(ch for ch in cleaned if ord(ch) >= 0x20)


def _normalize_iso639_2(lang: str, text: str) -> bytes:
    code = (lang or "").strip().lower()
    if code in ("zh", "zho", "chi", "zh-hk", "zh-tw", "zh-cn", "cht", "chs"):
        return b"chi"
    if code in ("en", "eng", "en-us", "en-gb"):
        return b"eng"
    if len(code) == 3 and code.isalpha():
        return code.encode("ascii", errors="replace")
    if any(ord(ch) > 0x7F for ch in text):
        return b"chi"
    return b"eng"


def encode_dvb_text(text: str, max_bytes: int = 250) -> Tuple[bytes, str]:
    """Encode text for DVB descriptors using HK-standard UTF-16BE (0x11) for non-ASCII."""
    cleaned = _clean_text(text)
    if not cleaned or max_bytes <= 0:
        return b"", ""
    if all(0x20 <= ord(ch) <= 0x7E for ch in cleaned):
        raw = cleaned.encode("ascii")
        if len(raw) <= max_bytes:
            return raw, ""
        return raw[:max_bytes], cleaned[max_bytes:]

    if max_bytes < 3:
        return b"", cleaned
    char_limit = (max_bytes - 1) // 2
    head = cleaned[:char_limit]
    tail = cleaned[char_limit:]
    encoded = b"\x11" + head.encode("utf-16-be", errors="replace")
    while len(encoded) > max_bytes and head:
        head = head[:-1]
        tail = cleaned[len(head):]
        encoded = b"\x11" + head.encode("utf-16-be", errors="replace")
    return encoded, tail


class EitProgramme:
    def __init__(
        self,
        event_id: int,
        start: datetime,
        stop: datetime,
        lang_titles: List[Tuple[str, str]],
        text: str = "",
        desc_lang: str = "",
    ):
        self.event_id = event_id
        self.start = start
        self.stop = stop
        self.lang_titles = lang_titles
        self.text = text
        self.desc_lang = desc_lang

    @property
    def duration_seconds(self) -> int:
        return max(1, int((self.stop - self.start).total_seconds()))


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def parse_xmltv_programmes(xmltv_xml: str) -> Dict[str, List[EitProgramme]]:
    """Parse XMLTV <programme> entries into per-channel sorted EitProgramme lists."""
    if not xmltv_xml:
        return {}
    try:
        root = ET.fromstring(xmltv_xml)
    except ET.ParseError as exc:
        logger.warning("Unable to parse XMLTV for DVB EIT injection: %s", exc)
        return {}

    by_channel: Dict[str, List[EitProgramme]] = {}
    used_ids: Dict[str, set] = {}

    for node in root:
        if _local_name(node.tag) != "programme":
            continue
        channel_id = (node.attrib.get("channel") or "").strip()
        if not channel_id:
            continue
        start_dt = parse_xmltv_timestamp(node.attrib.get("start", ""))
        if start_dt is None:
            continue
        stop_dt = parse_xmltv_timestamp(node.attrib.get("stop", ""))
        if stop_dt is None:
            stop_dt = start_dt + timedelta(minutes=30)
        if stop_dt <= start_dt:
            continue

        titles_by_lang: List[Tuple[str, str]] = []
        subtitles: List[Tuple[str, str]] = []
        descs: List[Tuple[str, str]] = []
        for child in node:
            tag = _local_name(child.tag)
            text = _clean_text("".join(child.itertext()))
            if not text:
                continue
            lang = (child.attrib.get("lang") or "").strip()
            if tag == "title":
                titles_by_lang.append((lang, text))
            elif tag == "sub-title":
                subtitles.append((lang, text))
            elif tag == "desc":
                descs.append((lang, text))

        if not titles_by_lang:
            continue

        # Order Chinese/local titles first, keeping at most 2 distinct languages.
        def _lang_rank(item: Tuple[str, str]) -> Tuple[int, str]:
            iso = _normalize_iso639_2(item[0], item[1])
            if iso == b"chi":
                return (0, item[1])
            if iso == b"eng":
                return (1, item[1])
            return (2, item[1])

        ordered_titles: List[Tuple[str, str]] = []
        seen_lang = set()
        for lang, title_text in sorted(titles_by_lang, key=_lang_rank):
            iso = _normalize_iso639_2(lang, title_text).decode("ascii")
            if iso in seen_lang:
                continue
            seen_lang.add(iso)
            ordered_titles.append((iso, title_text))
            if len(ordered_titles) >= 2:
                break

        primary_iso = ordered_titles[0][0]
        primary_title = ordered_titles[0][1]
        text_parts: List[str] = []
        chosen_desc_lang = primary_iso

        for lang, sub_text in subtitles:
            iso = _normalize_iso639_2(lang, sub_text).decode("ascii")
            if iso == primary_iso or not text_parts:
                if sub_text != primary_title:
                    text_parts.append(sub_text)
                    chosen_desc_lang = iso
                break

        for lang, desc_text in descs:
            iso = _normalize_iso639_2(lang, desc_text).decode("ascii")
            if iso == primary_iso or not lang or len(descs) == 1:
                if desc_text not in text_parts and desc_text != primary_title:
                    text_parts.append(desc_text)
                    if not subtitles:
                        chosen_desc_lang = iso
                break

        seed = f"{channel_id}|{int(start_dt.timestamp())}|{primary_title}".encode("utf-8", errors="replace")
        event_id = (zlib.crc32(seed) % 65535) + 1
        chan_ids = used_ids.setdefault(channel_id, set())
        while event_id in chan_ids:
            event_id = (event_id % 65535) + 1
        chan_ids.add(event_id)

        by_channel.setdefault(channel_id, []).append(
            EitProgramme(
                event_id=event_id,
                start=start_dt,
                stop=stop_dt,
                lang_titles=ordered_titles,
                text=" ".join(text_parts),
                desc_lang=chosen_desc_lang,
            )
        )

    for items in by_channel.values():
        items.sort(key=lambda item: item.start)
    return by_channel


def _encode_short_event_descriptor(lang_iso: str, title: str, text: str) -> Tuple[bytes, str]:
    lang_bytes = _normalize_iso639_2(lang_iso, title or text)
    # 5 overhead bytes inside 0x4D descriptor payload: 3 lang + 1 name_len + 1 text_len
    title_bytes, _ = encode_dvb_text(title, max_bytes=200)
    remaining_for_text = max(0, 250 - len(title_bytes))
    short_text_bytes, overflow_text = encode_dvb_text(text, max_bytes=remaining_for_text)
    payload = (
        lang_bytes
        + bytes([len(title_bytes)])
        + title_bytes
        + bytes([len(short_text_bytes)])
        + short_text_bytes
    )
    return bytes([0x4D, len(payload)]) + payload, overflow_text


def _encode_extended_event_descriptors(lang_iso: str, overflow_text: str, max_chunks: int = 2) -> List[bytes]:
    if not overflow_text or max_chunks <= 0:
        return []
    lang_bytes = _normalize_iso639_2(lang_iso, overflow_text)
    chunks: List[bytes] = []
    rest = overflow_text
    while rest and len(chunks) < max_chunks:
        piece, rest = encode_dvb_text(rest, max_bytes=248)
        if not piece:
            break
        chunks.append(piece)
    if not chunks:
        return []
    last_desc = len(chunks) - 1
    out: List[bytes] = []
    for idx, piece in enumerate(chunks):
        payload = (
            bytes([((idx & 0x0F) << 4) | (last_desc & 0x0F)])
            + lang_bytes
            + bytes([0x00, len(piece)])
            + piece
        )
        out.append(bytes([0x4E, len(payload)]) + payload)
    return out


def encode_eit_event(prog: EitProgramme, running_status: int) -> bytes:
    descriptors = bytearray()
    primary_iso, primary_title = prog.lang_titles[0]
    short_desc, overflow = _encode_short_event_descriptor(primary_iso, primary_title, prog.text)
    descriptors.extend(short_desc)
    for ext_desc in _encode_extended_event_descriptors(prog.desc_lang or primary_iso, overflow, max_chunks=2):
        descriptors.extend(ext_desc)
    if len(prog.lang_titles) > 1:
        sec_iso, sec_title = prog.lang_titles[1]
        sec_desc, _ = _encode_short_event_descriptor(sec_iso, sec_title, "")
        if len(descriptors) + len(sec_desc) <= 3600:
            descriptors.extend(sec_desc)

    loop_len = len(descriptors) & 0x0FFF
    status_word = ((running_status & 0x07) << 13) | loop_len
    return (
        (prog.event_id & 0xFFFF).to_bytes(2, "big")
        + encode_mjd_utc(prog.start)
        + encode_duration_bcd(prog.duration_seconds)
        + status_word.to_bytes(2, "big")
        + bytes(descriptors)
    )


def _seal_eit_section(
    table_id: int,
    service_id: int,
    version: int,
    section_number: int,
    last_section_number: int,
    tsid: int,
    onid: int,
    segment_last_section_number: int,
    last_table_id: int,
    events_bytes: bytes,
    crc32_fn: Callable[[bytes], int] = mpeg_crc32,
) -> bytes:
    body_len = 11 + len(events_bytes) + 4  # bytes after section_length up to & incl CRC32
    header = (
        bytes([table_id & 0xFF])
        + (0xF000 | (body_len & 0x0FFF)).to_bytes(2, "big")
        + (service_id & 0xFFFF).to_bytes(2, "big")
        + bytes([
            0xC1 | ((version & 0x1F) << 1),
            section_number & 0xFF,
            last_section_number & 0xFF,
        ])
        + (tsid & 0xFFFF).to_bytes(2, "big")
        + (onid & 0xFFFF).to_bytes(2, "big")
        + bytes([segment_last_section_number & 0xFF, last_table_id & 0xFF])
        + events_bytes
    )
    return header + (crc32_fn(header) & 0xFFFFFFFF).to_bytes(4, "big")


def build_eit_sections_for_channel(
    service_id: int,
    tsid: int,
    onid: int,
    programmes: Sequence[EitProgramme],
    now_utc: Optional[datetime] = None,
    is_actual: bool = True,
    version: int = 1,
    include_schedule: bool = True,
    crc32_fn: Callable[[bytes], int] = mpeg_crc32,
) -> Tuple[List[bytes], List[bytes], Optional[datetime]]:
    """Build DVB EIT p/f (0x4E/0x4F) and schedule (0x50..0x51 / 0x60..0x61) sections.

    Returns ``(pf_sections, schedule_sections, next_pf_transition_utc)``.
    """
    now = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
    pf_tid = 0x4E if is_actual else 0x4F
    sched_base_tid = 0x50 if is_actual else 0x60

    present: Optional[EitProgramme] = None
    following: Optional[EitProgramme] = None
    for prog in programmes:
        if prog.start <= now < prog.stop:
            present = prog
        elif prog.start >= (present.stop if present else now):
            following = prog
            break

    next_boundary: Optional[datetime] = None
    if present is not None:
        next_boundary = present.stop
    elif following is not None:
        next_boundary = following.start

    present_bytes = encode_eit_event(present, running_status=4) if present else b""
    following_bytes = encode_eit_event(following, running_status=1) if following else b""
    pf_sections = [
        _seal_eit_section(
            pf_tid, service_id, version, 0, 1, tsid, onid, 1, pf_tid, present_bytes, crc32_fn=crc32_fn
        ),
        _seal_eit_section(
            pf_tid, service_id, version, 1, 1, tsid, onid, 1, pf_tid, following_bytes, crc32_fn=crc32_fn
        ),
    ]

    if not include_schedule:
        return pf_sections, [], next_boundary

    day0 = datetime(now.year, now.month, now.day, tzinfo=timezone.utc)
    horizon = day0 + timedelta(days=8)

    # Group programmes into ETSI EN 300 468 sub-tables (4 days each) and 3-hour segments (0..31).
    buckets: Dict[int, Dict[int, List[bytes]]] = {}
    for prog in programmes:
        if prog.stop <= now or prog.start >= horizon:
            continue
        effective_start = max(prog.start, day0)
        hours = max(0.0, (effective_start - day0).total_seconds() / 3600.0)
        tbl_offset = int(hours // 96)
        if tbl_offset > 1:
            continue
        seg_idx = min(31, int((hours % 96) // 3))
        ev_bytes = encode_eit_event(prog, running_status=1 if prog.start > now else 4)
        buckets.setdefault(sched_base_tid + tbl_offset, {}).setdefault(seg_idx, []).append(ev_bytes)

    if not buckets:
        return pf_sections, [], next_boundary

    last_table_id = max(buckets)
    schedule_sections: List[bytes] = []
    for tid in sorted(buckets):
        seg_map = buckets[tid]
        chunked_segments: Dict[int, List[bytes]] = {}
        for seg_idx in sorted(seg_map):
            chunks: List[bytes] = []
            cur = bytearray()
            for ev in seg_map[seg_idx]:
                if cur and len(cur) + len(ev) > _MAX_EIT_SECTION_EVENT_BYTES:
                    chunks.append(bytes(cur))
                    cur = bytearray()
                    if len(chunks) >= 8:
                        break
                if len(ev) <= _MAX_EIT_SECTION_EVENT_BYTES:
                    cur.extend(ev)
            if cur and len(chunks) < 8:
                chunks.append(bytes(cur))
            if chunks:
                chunked_segments[seg_idx] = chunks

        if not chunked_segments:
            continue
        max_seg = max(chunked_segments)
        last_sec_num = max_seg * 8 + (len(chunked_segments[max_seg]) - 1)
        for seg_idx in sorted(chunked_segments):
            chunks = chunked_segments[seg_idx]
            seg_last = seg_idx * 8 + (len(chunks) - 1)
            for idx, payload in enumerate(chunks):
                sec_num = seg_idx * 8 + idx
                schedule_sections.append(
                    _seal_eit_section(
                        tid,
                        service_id,
                        version,
                        sec_num,
                        last_sec_num,
                        tsid,
                        onid,
                        seg_last,
                        last_table_id,
                        payload,
                        crc32_fn=crc32_fn,
                    )
                )

    return pf_sections, schedule_sections, next_boundary


def packetize_eit_section_groups(
    sections: Iterable[bytes],
    pid: int = DVB_EIT_PID,
) -> List[List[bytes]]:
    groups: List[List[bytes]] = []
    for section in sections:
        pkts, _ = packetize_eit_sections((section,), continuity=0, pid=pid)
        if pkts:
            groups.append(pkts)
    return groups


def packetize_eit_sections(
    sections: Iterable[bytes],
    continuity: int = 0,
    pid: int = DVB_EIT_PID,
) -> Tuple[List[bytes], int]:
    packets: List[bytes] = []
    cc = continuity & 0x0F
    for section in sections:
        data = b"\x00" + section
        first = True
        while data:
            payload = data[:184]
            data = data[184:]
            header = bytes([
                0x47,
                (0x40 if first else 0x00) | ((pid >> 8) & 0x1F),
                pid & 0xFF,
                0x10 | (cc & 0x0F),
            ])
            cc = (cc + 1) & 0x0F
            first = False
            if len(payload) < 184:
                payload += b"\xFF" * (184 - len(payload))
            packets.append(header + payload)
    return packets, cc


class DvbEitService:
    """Thread-safe provider holding XMLTV EPG data and refreshing it periodically."""

    def __init__(
        self,
        lineup: List[Dict],
        channel_map: Dict[str, M3UChannel],
        xmltv_data: Optional[XMLTVData] = None,
        xmltv_file: Optional[str] = None,
        xmltv_url: Optional[str] = None,
        refresh_interval_seconds: float = 3600.0,
        rf_channels: Optional[List[Dict]] = None,
    ):
        self.lineup = list(lineup or [])
        self.channel_map = dict(channel_map or {})
        self.xmltv_file = xmltv_file
        self.xmltv_url = xmltv_url
        self.refresh_interval_seconds = max(60.0, float(refresh_interval_seconds))
        self._lock = threading.Lock()
        self._version = 0
        self._last_loaded_at: Optional[float] = None
        self._refresh_in_flight = False
        self._programmes_by_guide: Dict[str, List[EitProgramme]] = {}
        self._rf_by_guide: Dict[str, Dict] = {}
        for item in (rf_channels if rf_channels is not None else self.lineup):
            guide = str(item.get("channel_id") or item.get("guide_number") or item.get("GuideNumber") or "").strip()
            if guide:
                self._rf_by_guide[guide] = item
        if xmltv_data is not None:
            self.update_xmltv_data(xmltv_data)

    def set_rf_channels(self, rf_channels: List[Dict]) -> None:
        with self._lock:
            self._rf_by_guide = {}
            for item in rf_channels or []:
                guide = str(item.get("channel_id") or item.get("guide_number") or item.get("GuideNumber") or "").strip()
                if guide:
                    self._rf_by_guide[guide] = item

    @property
    def has_source(self) -> bool:
        return bool(self.xmltv_url or self.xmltv_file)

    @property
    def version(self) -> int:
        with self._lock:
            return self._version

    @property
    def has_programmes(self) -> bool:
        with self._lock:
            return any(self._programmes_by_guide.values())

    def update_xmltv_data(self, xmltv_data: XMLTVData) -> int:
        xml_text = xmltv_data.filtered_xml or xmltv_data.raw_xml or ""
        by_xmltv_id = parse_xmltv_programmes(xml_text)
        guide_to_xmltv = resolve_channel_xmltv_ids(xml_text, self.channel_map)
        mapped: Dict[str, List[EitProgramme]] = {}
        for guide, xmltv_id in guide_to_xmltv.items():
            progs = by_xmltv_id.get(xmltv_id)
            if progs:
                mapped[guide] = progs
        with self._lock:
            self._programmes_by_guide = mapped
            self._version += 1
            self._last_loaded_at = time.monotonic()
        logger.info(
            "Prepared DVB-T EIT guide data for %d/%d lineup channels",
            len(mapped),
            len(self._rf_by_guide),
        )
        return len(mapped)

    def maybe_refresh_async(self) -> None:
        if not self.has_source:
            return
        now_m = time.monotonic()
        with self._lock:
            due = (
                self._last_loaded_at is None
                or (now_m - self._last_loaded_at) >= self.refresh_interval_seconds
            )
            if not due or self._refresh_in_flight:
                return
            self._refresh_in_flight = True

        def _worker():
            try:
                refreshed = load_xmltv(self.xmltv_file, self.xmltv_url, self.channel_map)
                if refreshed is not None:
                    self.update_xmltv_data(refreshed)
            except Exception as exc:
                logger.warning("Background XMLTV refresh failed: %s", type(exc).__name__)
                with self._lock:
                    self._last_loaded_at = time.monotonic() - self.refresh_interval_seconds + 30.0
            finally:
                with self._lock:
                    self._refresh_in_flight = False

        threading.Thread(target=_worker, daemon=True, name="dvb-eit-refresh").start()

    def build_section_groups_for_rf(
        self,
        rf: Dict,
        now_utc: Optional[datetime] = None,
        include_other: bool = True,
        crc32_fn: Callable[[bytes], int] = mpeg_crc32,
        version_offset: int = 0,
    ) -> Tuple[List[List[bytes]], List[List[bytes]], int, Optional[datetime]]:
        """Build atomic packet groups per EIT p/f and schedule section for the tuned RF."""
        now = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
        with self._lock:
            raw_version = self._version
            version = (raw_version + max(0, int(version_offset))) % 32
            prog_snapshot = dict(self._programmes_by_guide)
            rf_snapshot = dict(self._rf_by_guide)

        if not prog_snapshot:
            return [], [], raw_version, None

        actual_guide = str(rf.get("channel_id") or rf.get("guide_number") or rf.get("GuideNumber") or "").strip()
        pf_sections: List[bytes] = []
        sched_sections: List[bytes] = []
        earliest_boundary: Optional[datetime] = None

        if actual_guide and actual_guide in prog_snapshot:
            actual_sid = int(rf.get("program") or rf.get("ProgramNumber") or 1) & 0xFFFF
            actual_tsid = int(rf.get("physical") or rf.get("PhysicalChannel") or 1) & 0xFFFF
            actual_onid = int(rf.get("onid") or rf.get("OriginalNetworkID") or 0x0001) & 0xFFFF
            pf, sched, bnd = build_eit_sections_for_channel(
                service_id=actual_sid,
                tsid=actual_tsid,
                onid=actual_onid,
                programmes=prog_snapshot[actual_guide],
                now_utc=now,
                is_actual=True,
                version=version,
                include_schedule=True,
                crc32_fn=crc32_fn,
            )
            pf_sections.extend(pf)
            sched_sections.extend(sched)
            earliest_boundary = bnd

        if include_other:
            for guide, item in sorted(rf_snapshot.items()):
                if guide == actual_guide:
                    continue
                progs = prog_snapshot.get(guide)
                if not progs:
                    continue
                sid = int(item.get("program") or item.get("ProgramNumber") or 1) & 0xFFFF
                tsid = int(item.get("physical") or item.get("PhysicalChannel") or 1) & 0xFFFF
                onid = int(item.get("onid") or item.get("OriginalNetworkID") or 0x0001) & 0xFFFF
                pf, sched, bnd = build_eit_sections_for_channel(
                    service_id=sid,
                    tsid=tsid,
                    onid=onid,
                    programmes=progs,
                    now_utc=now,
                    is_actual=False,
                    version=version,
                    include_schedule=True,
                    crc32_fn=crc32_fn,
                )
                pf_sections.extend(pf)
                sched_sections.extend(sched)
                if bnd is not None and (earliest_boundary is None or bnd < earliest_boundary):
                    earliest_boundary = bnd

        return (
            packetize_eit_section_groups(pf_sections),
            packetize_eit_section_groups(sched_sections),
            raw_version,
            earliest_boundary,
        )

    def build_packets_for_rf(
        self,
        rf: Dict,
        now_utc: Optional[datetime] = None,
        continuity: int = 0,
        include_other: bool = True,
        crc32_fn: Callable[[bytes], int] = mpeg_crc32,
    ) -> Tuple[List[bytes], List[bytes], int, int, Optional[datetime]]:
        """Build packetized EIT p/f and schedule TS packets for the tuned RF + lineup."""
        pf_groups, sched_groups, ver, earliest_boundary = self.build_section_groups_for_rf(
            rf,
            now_utc=now_utc,
            include_other=include_other,
            crc32_fn=crc32_fn,
        )
        cc = continuity & 0x0F
        pf_pkts: List[bytes] = []
        for grp in pf_groups:
            for pkt in grp:
                pf_pkts.append(_restamp_cc(pkt, cc))
                cc = (cc + 1) & 0x0F
        sched_pkts: List[bytes] = []
        for grp in sched_groups:
            for pkt in grp:
                sched_pkts.append(_restamp_cc(pkt, cc))
                cc = (cc + 1) & 0x0F
        return pf_pkts, sched_pkts, cc, ver, earliest_boundary


def _restamp_cc(pkt: bytes, cc: int) -> bytes:
    return pkt[:3] + bytes([(pkt[3] & 0xF0) | (cc & 0x0F)]) + pkt[4:]


class DvbEitCarousel:
    """Stateful per-stream PID 0x0012 packet emitter paced inside raw TS forwarding."""

    def __init__(
        self,
        service: DvbEitService,
        rf: Dict,
        crc32_fn: Callable[[bytes], int] = mpeg_crc32,
        include_other: bool = True,
    ):
        self.service = service
        self.rf = rf
        self.crc32_fn = crc32_fn
        self.include_other = include_other
        self._cc = 0
        self._pf_groups: List[List[bytes]] = []
        self._sched_groups: List[List[bytes]] = []
        self._sched_idx = 0
        self._source_version = -1
        self._boundary_bump = 0
        self._next_boundary_utc: Optional[datetime] = None
        self._started_at = time.monotonic()
        self._last_pf_at = 0.0
        self._last_sched_at = 0.0
        self.service.maybe_refresh_async()
        self._rebuild(now_monotonic=self._started_at)

    @property
    def active(self) -> bool:
        return bool(self._pf_groups or self._sched_groups)

    def _rebuild(self, now_monotonic: float, now_utc: Optional[datetime] = None) -> None:
        cur_utc = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
        pf_groups, sched_groups, ver, boundary = self.service.build_section_groups_for_rf(
            self.rf,
            now_utc=cur_utc,
            include_other=self.include_other,
            crc32_fn=self.crc32_fn,
            version_offset=self._boundary_bump,
        )
        self._pf_groups = pf_groups
        self._sched_groups = sched_groups
        if self._sched_idx >= len(self._sched_groups):
            self._sched_idx = 0
        self._source_version = ver
        self._next_boundary_utc = boundary
        self._last_pf_at = 0.0
        if now_monotonic - self._started_at > 5.0:
            self._last_pf_at = now_monotonic - 1.5

    def _emit_group(self, raw_pkts: List[bytes], out: List[bytes]) -> None:
        for raw_pkt in raw_pkts:
            out.append(_restamp_cc(raw_pkt, self._cc))
            self._cc = (self._cc + 1) & 0x0F

    def pop_due_packets(
        self,
        now_monotonic: Optional[float] = None,
        now_utc: Optional[datetime] = None,
    ) -> List[bytes]:
        now_m = time.monotonic() if now_monotonic is None else now_monotonic
        self.service.maybe_refresh_async()
        cur_utc = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
        boundary_crossed = self._next_boundary_utc is not None and cur_utc >= self._next_boundary_utc
        if boundary_crossed:
            self._boundary_bump = (self._boundary_bump + 1) % 32
        if self.service.version != self._source_version or boundary_crossed:
            self._rebuild(now_m, now_utc=cur_utc)

        if not self.active:
            return []

        out: List[bytes] = []
        if self._pf_groups and (self._last_pf_at == 0.0 or now_m - self._last_pf_at >= 1.5):
            for grp in self._pf_groups:
                self._emit_group(grp, out)
            self._last_pf_at = now_m

        if self._sched_groups:
            warmup = (now_m - self._started_at) <= 6.0
            interval = 0.025 if warmup else 0.05
            pkt_budget = 6 if warmup else 2
            if self._last_sched_at == 0.0 or now_m - self._last_sched_at >= interval:
                emitted_pkts = 0
                sections_emitted = 0
                total_groups = len(self._sched_groups)
                while sections_emitted < total_groups and (emitted_pkts == 0 or emitted_pkts < pkt_budget):
                    grp = self._sched_groups[self._sched_idx]
                    self._emit_group(grp, out)
                    self._sched_idx = (self._sched_idx + 1) % total_groups
                    emitted_pkts += len(grp)
                    sections_emitted += 1
                self._last_sched_at = now_m
        return out

"""Lightweight MPEG-TS packet sync, PSI/PMT parser, and HTTP stream prober.

Used when ``raw_ts_passthrough`` is enabled so real program numbers,
elementary PIDs, and DSM-CC/MHEG-5 data streams (``stream_type`` 0x0B-0x0E)
can be discovered and preserved without invoking ``ffmpeg`` or ``ffprobe``.
"""

import logging
import time
import urllib.parse
import urllib.request
from typing import Dict, Iterator, List, Optional, Tuple

from .http_utils import open_http_url, safe_url_origin

logger = logging.getLogger("hdhr_proxy.ts_probe")

TS_PACKET_SIZE = 188
TS_SYNC_BYTE = 0x47

VIDEO_STREAM_TYPES = {0x01, 0x02, 0x10, 0x1B, 0x24}
AUDIO_STREAM_TYPES = {0x03, 0x04, 0x0F, 0x11, 0x81, 0x87}
DSMCC_STREAM_TYPES = {0x0B, 0x0C, 0x0D, 0x0E}
AC3_DESCRIPTOR_TAGS = {0x6A, 0x7A, 0x81}


def find_ts_sync(buffer: bytes) -> Optional[int]:
    """Return the first byte offset aligned to 188-byte MPEG-TS packets."""
    buf_len = len(buffer)
    pos = buffer.find(TS_SYNC_BYTE)
    while pos != -1:
        next_pos = pos + TS_PACKET_SIZE
        if next_pos >= buf_len or buffer[next_pos] == TS_SYNC_BYTE:
            return pos
        pos = buffer.find(TS_SYNC_BYTE, pos + 1)
    return None


def iter_ts_packets(buffer: bytearray) -> Iterator[bytes]:
    """Yield complete 188-byte sync-aligned TS packets, trimming consumed bytes."""
    while len(buffer) >= TS_PACKET_SIZE:
        sync_offset = find_ts_sync(buffer)
        if sync_offset is None:
            buffer.clear()
            return
        if sync_offset > 0:
            del buffer[:sync_offset]
        if len(buffer) < TS_PACKET_SIZE:
            return
        if len(buffer) > TS_PACKET_SIZE and buffer[TS_PACKET_SIZE] != TS_SYNC_BYTE:
            del buffer[:1]
            continue
        packet = bytes(buffer[:TS_PACKET_SIZE])
        del buffer[:TS_PACKET_SIZE]
        yield packet


def _parse_descriptors(raw: bytes) -> Tuple[List[int], Optional[int], Optional[bytes]]:
    tags: List[int] = []
    data_broadcast_id: Optional[int] = None
    reg_format: Optional[bytes] = None
    pos = 0
    end = len(raw)
    while pos + 2 <= end:
        tag = raw[pos]
        desc_len = raw[pos + 1]
        pos += 2
        payload = raw[pos:pos + desc_len]
        if len(payload) < desc_len:
            break
        tags.append(tag)
        if tag == 0x66 and len(payload) >= 2 and data_broadcast_id is None:
            data_broadcast_id = (payload[0] << 8) | payload[1]
        elif tag == 0x05 and len(payload) >= 4 and reg_format is None:
            reg_format = payload[:4]
        pos += desc_len
    return tags, data_broadcast_id, reg_format


def _classify_es_stream(stream_type: int, desc_tags: List[int], reg_format: Optional[bytes]) -> str:
    if stream_type in VIDEO_STREAM_TYPES:
        return "video"
    if stream_type in AUDIO_STREAM_TYPES:
        return "audio"
    if stream_type in DSMCC_STREAM_TYPES:
        return "dsmcc"
    if stream_type == 0x06:
        if any(tag in AC3_DESCRIPTOR_TAGS for tag in desc_tags) or reg_format in (b"AC-3", b"EAC3"):
            return "audio"
        if 0x59 in desc_tags:
            return "subtitle"
    return "other"


class TsPsiCollector:
    """Incrementally collect PAT and PMT metadata from 188-byte MPEG-TS packets."""

    def __init__(self):
        self.pat: Dict[int, int] = {}
        self.pmt_to_program: Dict[int, int] = {}
        self.programs: Dict[int, Dict] = {}
        self._section_buffers: Dict[int, bytearray] = {}

    def feed_bytes(self, data: bytes) -> Dict[int, Dict]:
        """Feed raw TS bytes and return newly or already discovered programs."""
        buf = bytearray(data)
        for packet in iter_ts_packets(buf):
            self.feed_packet(packet)
        return self.programs

    def feed_packet(self, packet: bytes) -> None:
        if len(packet) != TS_PACKET_SIZE or packet[0] != TS_SYNC_BYTE:
            return
        if packet[1] & 0x80:  # transport_error_indicator
            return
        pid = ((packet[1] & 0x1F) << 8) | packet[2]
        if pid != 0x0000 and pid not in self.pmt_to_program:
            return
        pusi = bool(packet[1] & 0x40)
        afc = (packet[3] >> 4) & 0x03
        offset = 4
        if afc in (0, 2):
            return
        if afc == 3:
            offset = 5 + packet[4]
            if offset >= TS_PACKET_SIZE:
                return

        payload = packet[offset:]
        if not payload:
            return

        if pusi:
            pointer = payload[0]
            cont_end = 1 + pointer
            if cont_end > len(payload):
                return
            if pointer > 0 and pid in self._section_buffers:
                self._append_and_flush(pid, payload[1:cont_end])
            self._section_buffers[pid] = bytearray(payload[cont_end:])
            self._flush_complete_sections(pid)
        elif pid in self._section_buffers:
            self._append_and_flush(pid, payload)

    def _append_and_flush(self, pid: int, chunk: bytes) -> None:
        buf = self._section_buffers.get(pid)
        if buf is None:
            return
        buf.extend(chunk)
        self._flush_complete_sections(pid)

    def _flush_complete_sections(self, pid: int) -> None:
        buf = self._section_buffers.get(pid)
        if not buf or len(buf) < 3:
            return
        if buf[0] == 0xFF:
            self._section_buffers.pop(pid, None)
            return
        section_length = ((buf[1] & 0x0F) << 8) | buf[2]
        total_len = 3 + section_length
        if total_len < 12 or total_len > 4096:
            self._section_buffers.pop(pid, None)
            return
        if len(buf) < total_len:
            return
        section = bytes(buf[:total_len])
        self._section_buffers.pop(pid, None)
        if pid == 0x0000 and section[0] == 0x00:
            self._parse_pat(section)
        elif pid in self.pmt_to_program and section[0] == 0x02:
            self._parse_pmt(pid, section)

    def _parse_pat(self, section: bytes) -> None:
        end = len(section) - 4
        pos = 8
        while pos + 4 <= end:
            program_number = (section[pos] << 8) | section[pos + 1]
            pmt_pid = ((section[pos + 2] & 0x1F) << 8) | section[pos + 3]
            pos += 4
            if program_number > 0 and pmt_pid > 0:
                self.pat[program_number] = pmt_pid
                self.pmt_to_program[pmt_pid] = program_number

    def _parse_pmt(self, pmt_pid: int, section: bytes) -> None:
        end = len(section) - 4
        if end < 12:
            return
        program_number = (section[3] << 8) | section[4]
        pcr_pid = ((section[8] & 0x1F) << 8) | section[9]
        prog_info_len = ((section[10] & 0x0F) << 8) | section[11]
        pos = 12 + prog_info_len
        if pos > end:
            return

        streams: List[Dict] = []
        video_pid: Optional[int] = None
        audio_pid: Optional[int] = None
        extra_pids: List[int] = []
        while pos + 5 <= end:
            stream_type = section[pos]
            es_pid = ((section[pos + 1] & 0x1F) << 8) | section[pos + 2]
            es_info_len = ((section[pos + 3] & 0x0F) << 8) | section[pos + 4]
            pos += 5
            desc_bytes = section[pos:pos + es_info_len]
            if len(desc_bytes) < es_info_len:
                break
            pos += es_info_len

            desc_tags, data_broadcast_id, reg_format = _parse_descriptors(desc_bytes)
            category = _classify_es_stream(stream_type, desc_tags, reg_format)
            streams.append({
                "pid": es_pid,
                "stream_type": stream_type,
                "category": category,
                "data_broadcast_id": data_broadcast_id,
                "descriptors": desc_bytes.hex(),
            })
            if category == "video" and video_pid is None:
                video_pid = es_pid
            elif category == "audio" and audio_pid is None:
                audio_pid = es_pid
            elif es_pid not in extra_pids:
                extra_pids.append(es_pid)

        self.programs[program_number] = {
            "program": program_number,
            "pmt_pid": pmt_pid,
            "pcr_pid": pcr_pid,
            "video_pid": video_pid,
            "audio_pid": audio_pid,
            "extra_pids": extra_pids,
            "streams": streams,
        }


def parse_ts_psi_snapshot(data: bytes) -> Dict[int, Dict]:
    """Parse PAT and all PMTs found in ``data`` keyed by program number."""
    collector = TsPsiCollector()
    return collector.feed_bytes(data)


def select_primary_program(programs: Dict[int, Dict]) -> Optional[Dict]:
    """Pick the primary playable program (preferring one with video+audio and DSM-CC)."""
    if not programs:
        return None
    return max(
        programs.values(),
        key=lambda info: (
            1 if info.get("video_pid") else 0,
            1 if info.get("audio_pid") else 0,
            1 if any(s.get("category") == "dsmcc" for s in info.get("streams", [])) else 0,
            -int(info.get("program") or 0),
        ),
    )


def probe_mpegts_stream(
    source_url: str,
    timeout: float = 5.0,
    max_bytes: int = 2 * 1024 * 1024,
) -> Optional[Dict]:
    """Read the start of an HTTP/HTTPS/file TS stream and return primary PMT info."""
    parsed = urllib.parse.urlparse(source_url or "")
    if parsed.scheme.lower() not in ("http", "https", "file"):
        return None

    collector = TsPsiCollector()
    stream_buf = bytearray()
    deadline = time.monotonic() + max(timeout, 0.5)
    total_read = 0
    try:
        with open_http_url(
            source_url,
            headers={
                "User-Agent": "HDHRProxyWMC/1.0",
                "Accept": "*/*",
            },
            timeout=timeout,
            urlopen_fn=urllib.request.urlopen,
        ) as resp:
            while total_read < max_bytes and time.monotonic() < deadline:
                chunk = resp.read(TS_PACKET_SIZE * 64)
                if not chunk:
                    break
                total_read += len(chunk)
                stream_buf.extend(chunk)
                for packet in iter_ts_packets(stream_buf):
                    collector.feed_packet(packet)
                primary = select_primary_program(collector.programs)
                if primary and (primary.get("video_pid") or primary.get("audio_pid")):
                    return primary
    except Exception as exc:
        logger.debug("TS probe failed for %s: %s", safe_url_origin(source_url), type(exc).__name__)
        return None

    return select_primary_program(collector.programs)


def probe_lineup_mpegts(
    lineup: List[Dict],
    channel_map: Dict[str, object],
    timeout_per_channel: float = 4.0,
) -> int:
    """Best-effort probe of lineup HTTP/file TS streams to fill real PIDs/ProgramNumber.

    Updates matching lineup dicts in-place and returns the count of updated entries.
    """
    updated = 0
    for item in lineup:
        guide_number = item.get("GuideNumber")
        ch = channel_map.get(guide_number)
        source_url = getattr(ch, "url", None) if ch else None
        if not source_url:
            continue
        parsed_path = urllib.parse.urlparse(source_url).path.lower()
        if parsed_path.endswith((".m3u8", ".m3u")):
            continue
        info = probe_mpegts_stream(source_url, timeout=timeout_per_channel)
        if not info or not info.get("pmt_pid"):
            continue

        program_number = int(info["program"])
        pmt_pid = int(info["pmt_pid"])
        video_pid = int(info.get("video_pid") or item.get("VideoPID") or 0x41)
        audio_pid = int(info.get("audio_pid") or item.get("AudioPID") or 0x51)
        extra_pids = [
            int(pid)
            for pid in (info.get("extra_pids") or [])
            if pid not in (pmt_pid, video_pid, audio_pid)
        ]
        pid_list = [0, 16, 17, pmt_pid, video_pid, audio_pid] + extra_pids
        program_pids = ",".join(str(pid) for pid in pid_list)
        physical_channel = int(item.get("PhysicalChannel") or 1)
        scanned_call_sign = item.get("ScannedCallSign") or item.get("CallSign") or "VirtualHD"

        item["ProgramNumber"] = program_number
        item["PMTPID"] = pmt_pid
        item["VideoPID"] = video_pid
        item["AudioPID"] = audio_pid
        item["ExtraPIDs"] = extra_pids
        item["ProgramPIDs"] = program_pids
        item["ProgramTable"] = (
            f"[{program_number}:{pmt_pid}:{scanned_call_sign}:{program_pids}]"
            f"[tsid=0x{physical_channel:04x}]"
        )
        updated += 1
        dsmcc_pids = [s["pid"] for s in info.get("streams", []) if s.get("category") == "dsmcc"]
        logger.info(
            "Probed TS %s (%s): program=%s pmt=%s video=%s audio=%s extra=%s dsmcc=%s",
            guide_number,
            item.get("GuideName") or "",
            program_number,
            pmt_pid,
            video_pid,
            audio_pid,
            extra_pids,
            dsmcc_pids,
        )
    return updated

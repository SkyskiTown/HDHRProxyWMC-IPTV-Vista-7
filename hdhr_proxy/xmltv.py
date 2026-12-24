import copy
import logging
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Dict, Iterable, Optional, Set, Tuple

from .http_utils import decode_http_body
from .m3u_parser import M3UChannel

logger = logging.getLogger(__name__)


class XMLTVData:
    def __init__(self, raw_xml: str, filtered_xml: str, source: str, matched_ids: Optional[Set[str]] = None, export_xml: Optional[str] = None):
        self.raw_xml = raw_xml
        self.filtered_xml = filtered_xml
        self.export_xml = export_xml if export_xml is not None else filtered_xml
        self.source = source
        self.matched_ids = matched_ids or set()

    def restrict_export(self, channel_map):
        # Guide-only advertisement must not export entries for hidden channels.
        filtered, ids = _filter_xmltv(self.raw_xml, channel_map)
        self.export_xml = _build_export_xml(filtered, channel_map, ids, False)


def load_xmltv(xmltv_file: Optional[str], xmltv_url: Optional[str], channel_map: Dict[str, M3UChannel], include_unmatched: bool = False) -> Optional[XMLTVData]:
    source = ""
    raw_xml = ""
    if xmltv_url:
        source = _xmltv_log_label(xmltv_url)
        raw_xml = _fetch_xmltv_url(xmltv_url)
    elif xmltv_file:
        source = xmltv_file
        raw_xml = _read_xmltv_file(xmltv_file)
    else:
        return None

    filtered_xml, matched_ids = _filter_xmltv(raw_xml, channel_map)
    export_xml = _build_export_xml(filtered_xml, channel_map, matched_ids, include_unmatched)
    return XMLTVData(raw_xml=raw_xml, filtered_xml=filtered_xml, source=source, matched_ids=matched_ids, export_xml=export_xml)



def _build_export_xml(filtered_xml, channel_map, matched_ids, include_unmatched=False):
    """LCNs and optional empty channels are HTTP presentation only, not guide matches."""
    if not matched_ids:
        return filtered_xml
    root = ET.fromstring(filtered_xml)
    nodes = {node.get("id"): node for node in root.findall("channel")}
    resolved = resolve_channel_xmltv_ids(filtered_xml, channel_map)
    for node in nodes.values():
        for old in node.findall("lcn"):
            node.remove(old)
    for guide, channel in channel_map.items():
        xml_id = resolved.get(guide)
        if xml_id not in matched_ids or xml_id not in nodes:
            if not include_unmatched:
                continue
            xml_id = (channel.tvg_id or "").strip()
            if not xml_id or xml_id in nodes:
                xml_id = "__proxy_{}".format(guide)
                while xml_id in nodes:
                    xml_id += "_"
            node = ET.Element("channel", {"id": xml_id})
            ET.SubElement(node, "display-name").text = channel.name
            # XMLTV requires channels before programme elements.
            index = next((i for i, e in enumerate(root) if _local_name(e.tag) == "programme"), len(root))
            root.insert(index, node)
            nodes[xml_id] = node
        ET.SubElement(nodes[xml_id], "lcn").text = str(guide)
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode")

def _xmltv_log_label(url):
    # Never log userinfo, query tokens or fragments. Keep only the origin.
    parsed = urllib.parse.urlsplit(url)
    return "{}://{}".format(parsed.scheme, parsed.netloc.rsplit("@", 1)[-1])


def _xmltv_request(url):
    parsed = urllib.parse.urlsplit(url)
    opener = urllib.request.urlopen
    if parsed.username is not None or parsed.password is not None:
        if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname:
            raise ValueError("XMLTV URL credentials require HTTP or HTTPS")
        # Register credentials for the original server only. Let the server
        # challenge for Basic or Digest instead of adding a redirectable header.
        netloc = parsed.netloc.rsplit("@", 1)[-1]
        url = urllib.parse.urlunsplit(parsed._replace(netloc=netloc))
        manager = urllib.request.HTTPPasswordMgrWithDefaultRealm()
        manager.add_password(None, url,
                             urllib.parse.unquote(parsed.username or ""),
                             urllib.parse.unquote(parsed.password or ""))
        opener = urllib.request.build_opener(
            urllib.request.HTTPBasicAuthHandler(manager),
            urllib.request.HTTPDigestAuthHandler(manager),
        ).open
    request = urllib.request.Request(url, headers={
        "User-Agent": "VirtualHDHR/1.0",
        "Accept": "application/xml,text/xml,*/*",
        "Accept-Encoding": "gzip",
    })
    return opener, request


def _fetch_xmltv_url(url: str) -> str:
    label = _xmltv_log_label(url)
    logger.info("Fetching XMLTV guide from %s", label)
    opener, request = _xmltv_request(url)
    try:
        with opener(request, timeout=60) as response:
            data = response.read()
            headers = response.headers
    except urllib.error.HTTPError as exc:
        logger.error("XMLTV fetch failed (HTTP %s) at %s", exc.code, label)
        raise
    except urllib.error.URLError:
        logger.error("XMLTV connection failed at %s", label)
        raise
    return decode_http_body(data, headers=headers, name=request.full_url,
                            context="remote XMLTV guide").decode("utf-8-sig", errors="replace")


def _read_xmltv_file(path: str) -> str:
    logger.info("Reading XMLTV guide from file: %s", path)
    with open(path, "rb") as f:
        data = f.read()
    return decode_http_body(data, name=path, context="local XMLTV guide").decode(
        "utf-8-sig", errors="replace"
    )


def _filter_xmltv(raw_xml: str, channel_map: Dict[str, M3UChannel]) -> Tuple[str, Set[str]]:
    wanted_ids = {channel.tvg_id.strip() for channel in channel_map.values() if getattr(channel, "tvg_id", "").strip()}

    try:
        root = ET.fromstring(raw_xml)
    except ET.ParseError as exc:
        logger.warning("Unable to parse XMLTV guide; serving raw XML only: %s", exc)
        return raw_xml, set()

    matched_ids = _resolve_xmltv_channel_ids(root, channel_map)
    if not matched_ids:
        if not wanted_ids:
            logger.info("XMLTV guide loaded without filtering because no channels expose tvg-id values.")
        else:
            logger.warning("XMLTV guide did not match any playlist channels; serving raw XML only.")
        return raw_xml, set()

    filtered_root = ET.Element(root.tag, root.attrib)
    for child in list(root):
        tag = _local_name(child.tag)
        if tag == "channel" and child.attrib.get("id", "").strip() in matched_ids:
            filtered_root.append(copy.deepcopy(child))
        elif tag == "programme" and child.attrib.get("channel", "").strip() in matched_ids:
            filtered_root.append(copy.deepcopy(child))

    filtered_xml = ET.tostring(filtered_root, encoding="unicode")
    if not filtered_xml.lstrip().startswith("<?xml"):
        filtered_xml = '<?xml version="1.0" encoding="UTF-8"?>\n' + filtered_xml
    logger.info("Filtered XMLTV guide to %s matched channels.", len(matched_ids))
    return filtered_xml, matched_ids


def resolve_channel_xmltv_ids(raw_xml: str, channel_map: Dict[str, M3UChannel]) -> Dict[str, str]:
    try:
        root = ET.fromstring(raw_xml)
    except ET.ParseError:
        return {}
    display_name_map = _build_display_name_map(root)
    xml_ids = {channel.attrib.get("id", "").strip() for channel in root.findall("channel")}
    resolved: Dict[str, str] = {}
    for guide_number, channel in channel_map.items():
        xmltv_id = _pick_xmltv_channel_id(channel, xml_ids, display_name_map)
        if xmltv_id:
            resolved[guide_number] = xmltv_id
    return resolved


def _resolve_xmltv_channel_ids(root: ET.Element, channel_map: Dict[str, M3UChannel]) -> Set[str]:
    display_name_map = _build_display_name_map(root)
    xml_ids = {channel.attrib.get("id", "").strip() for channel in root.findall("channel")}
    matched_ids: Set[str] = set()
    for channel in channel_map.values():
        xmltv_id = _pick_xmltv_channel_id(channel, xml_ids, display_name_map)
        if xmltv_id:
            matched_ids.add(xmltv_id)
    return matched_ids


def _build_display_name_map(root: ET.Element) -> Dict[str, str]:
    display_name_map: Dict[str, str] = {}
    for channel in root.findall("channel"):
        xmltv_id = (channel.attrib.get("id") or "").strip()
        if not xmltv_id:
            continue
        display_names = []
        for node in channel.findall("display-name"):
            if node.text:
                display_names.append(node.text.strip())
        for name in display_names:
            display_name_map.setdefault(name, xmltv_id)
            normalized = _normalize_channel_name(name)
            if normalized:
                display_name_map.setdefault(normalized, xmltv_id)
    return display_name_map


def _pick_xmltv_channel_id(channel: M3UChannel, xml_ids: Set[str], display_name_map: Dict[str, str]) -> Optional[str]:
    tvg_id = (getattr(channel, "tvg_id", "") or "").strip()
    if tvg_id and tvg_id in xml_ids:
        return tvg_id

    candidates = [
        (getattr(channel, "tvg_name", "") or "").strip(),
        (getattr(channel, "name", "") or "").strip(),
    ]
    for candidate in candidates:
        if not candidate:
            continue
        if candidate in display_name_map:
            return display_name_map[candidate]
        normalized = _normalize_channel_name(candidate)
        if normalized and normalized in display_name_map:
            return display_name_map[normalized]
    return None


def _normalize_channel_name(value: str) -> str:
    text = value.lower().strip()
    text = re.sub(r"\s*\([^)]*\)\s*$", "", text)
    text = text.replace("&", "and")
    # Keep Unicode letters/digits (including CJK) so Chinese channel names do
    # not collapse into an empty string and collide with every other channel.
    text = re.sub(r"[^\w]+", "", text, flags=re.UNICODE)
    return text


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]

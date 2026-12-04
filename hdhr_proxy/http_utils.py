import base64
import gzip
import ipaddress
import logging
import urllib.parse
import urllib.request
from typing import Dict, Optional

logger = logging.getLogger(__name__)

GZIP_MAGIC = b"\x1f\x8b"
_GZIP_ENCODINGS = ("gzip", "x-gzip")
_HINT_SUFFIXES = (".gz", ".gzip", ".tgz")


class HTTPBodyError(Exception):
    pass


def content_encoding_is_gzip(headers: object) -> bool:
    """True if Content-Encoding header indicates gzip (handles io objects without .get too)."""
    value = None
    getter = getattr(headers, "get", None)
    if callable(getter):
        value = getter("Content-Encoding")
    else:
        getheader = getattr(headers, "getheader", None)
        if callable(getheader):
            value = getheader("Content-Encoding")
    if not value:
        return False
    parts = [p.split(";")[0].strip().lower() for p in str(value).split(",")]
    return any(p in _GZIP_ENCODINGS for p in parts)


def name_hints_gzip(name: Optional[str]) -> bool:
    lowered = (name or "").lower()
    return any(lowered.endswith(suffix) for suffix in _HINT_SUFFIXES)


def decode_http_body(
    data: bytes,
    headers: object = None,
    name: Optional[str] = None,
    context: str = "",
) -> bytes:
    """Decode a fetched HTTP body when it is gzip-encoded.

    Handles server responses where gzip may come from the Content-Encoding
    header, the file magic bytes, or merely the URL/file name (which can be
    wrong), never raising for mislabelled-but-plain payloads.
    """
    if len(data) >= 2 and data[:2] == GZIP_MAGIC:
        pass  # magic wins below
    elif content_encoding_is_gzip(headers):
        pass
    elif name_hints_gzip(name):
        pass
    else:
        return data

    label = context or name or "body"
    try:
        decoded = gzip.decompress(data)
    except (OSError, EOFError) as exc:
        if data[:2] == GZIP_MAGIC:
            logger.warning("Failed to decompress gzip body %s: %s", label, exc)
            raise HTTPBodyError(str(exc)) from exc
        logger.info(
            "%s was expected to be gzip but is plain data (%s); using as-is",
            label,
            exc,
        )
        return data
    logger.info("Decompressed gzip body from %s", label)
    return decoded


_CGNAT_NETWORK = ipaddress.IPv4Network("100.64.0.0/10")


def _is_private_or_cgnat_host(hostname: Optional[str]) -> bool:
    if not hostname:
        return False
    lowered = hostname.strip().lower()
    if lowered in ("localhost", "::1"):
        return True
    try:
        ip = ipaddress.ip_address(lowered)
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv4Address) and ip in _CGNAT_NETWORK:
        return True
    return ip.is_private or ip.is_loopback or ip.is_link_local


def open_http_url(
    url: str,
    headers: Optional[Dict[str, str]] = None,
    timeout: float = 15.0,
    urlopen_fn=None,
):
    """Open HTTP/HTTPS/file URL supporting embedded user:pass and private-IP proxy bypass."""
    parsed = urllib.parse.urlparse(url or "")
    req_headers = dict(headers or {})
    has_creds = parsed.username is not None or parsed.password is not None
    bypass_proxy = _is_private_or_cgnat_host(parsed.hostname) and bool(urllib.request.getproxies())

    if not has_creds and not bypass_proxy:
        req = urllib.request.Request(url, headers=req_headers)
        return (urlopen_fn or urllib.request.urlopen)(req, timeout=timeout)

    target_url = url
    handlers = []
    if bypass_proxy:
        handlers.append(urllib.request.ProxyHandler({}))
    if has_creds and parsed.scheme.lower() in ("http", "https"):
        user = urllib.parse.unquote(parsed.username or "")
        password = urllib.parse.unquote(parsed.password or "")
        host = parsed.hostname or ""
        if ":" in host and not host.startswith("["):
            host = f"[{host}]"
        netloc = f"{host}:{parsed.port}" if parsed.port else host
        target_url = urllib.parse.urlunparse(parsed._replace(netloc=netloc))
        token = base64.b64encode(f"{user}:{password}".encode("utf-8")).decode("ascii")
        req_headers.setdefault("Authorization", f"Basic {token}")
        mgr = urllib.request.HTTPPasswordMgrWithDefaultRealm()
        mgr.add_password(None, f"{parsed.scheme}://{netloc}/", user, password)
        handlers.extend([
            urllib.request.HTTPBasicAuthHandler(mgr),
            urllib.request.HTTPDigestAuthHandler(mgr),
        ])

    req = urllib.request.Request(target_url, headers=req_headers)
    opener = urllib.request.build_opener(*handlers)
    return opener.open(req, timeout=timeout)

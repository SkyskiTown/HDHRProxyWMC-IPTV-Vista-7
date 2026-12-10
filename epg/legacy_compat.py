"""Shared Python 3.6-compatible helpers for EPG automation."""
import datetime as dt
import os
import re
import sys
from pathlib import Path

def parse_iso(value):
    # Match the ISO timestamps produced by this project, with optional fractions
    # and timezone. Python 3.6 strptime %z needs the offset without a colon.
    m = re.fullmatch(r'(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2})(?::(\d{2})(?:\.(\d{1,6}))?)?(Z|[+-]\d{2}:?\d{2})?', value)
    if not m:
        raise ValueError('Invalid ISO datetime')
    date, hm, second, fraction, zone = m.groups()
    stamp = date+'T'+hm+':'+(second or '00')+'.'+(fraction or '0').ljust(6,'0')
    fmt = '%Y-%m-%dT%H:%M:%S.%f'
    if zone:
        stamp += '+0000' if zone == 'Z' else zone.replace(':','')
        fmt += '%z'
    return dt.datetime.strptime(stamp, fmt)

def unlink_if_exists(path):
    try:
        path.unlink()
    except FileNotFoundError:
        pass

def remove_prefix(value, prefix):
    return value[len(prefix):] if value.startswith(prefix) else value

def vista_backend():
    """Select native format only on the actual Vista OS, not a remote host."""
    if os.name != 'nt' or tuple(sys.getwindowsversion()[:2]) != (6, 0):
        return None
    ehome = Path(os.environ.get('WINDIR', r'C:\Windows'))/'ehome'
    if not (ehome/'ehshell.exe').is_file():
        raise RuntimeError('Windows Vista Media Center is not installed')
    if (ehome/'loadmxf.exe').is_file() and (ehome/'mcepg.dll').is_file():
        return 'vista_tv_pack'
    if (ehome/'ehepg.dll').is_file():
        return 'vista_ehepg'
    raise RuntimeError('No supported Vista guide store found')

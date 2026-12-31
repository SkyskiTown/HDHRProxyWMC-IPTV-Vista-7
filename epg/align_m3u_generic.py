#!/usr/bin/env python3
"""Offline M3U/XMLTV alignment; no built-in sources or channel rules."""
import argparse
import collections
import gzip
import os
import pathlib
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET

ATTR = re.compile(r'(?<![\w-])([\w-]+)\s*=\s*"([^"]*)"')
ID_ATTR = re.compile(r'(?<![\w-])tvg-id\s*=\s*"[^"]*"', re.I)
COMMA = re.compile(r',(?=(?:[^"]*"[^"]*")*[^"]*$)')


def norm(value):
    return ' '.join(unicodedata.normalize('NFKC', value or '').split()).casefold()


def index_guide(path):
    with path.open('rb') as stream:
        compressed = stream.read(2) == b'\x1f\x8b'
    opener = gzip.open if compressed else open
    ids = set()
    names = collections.defaultdict(set)
    with opener(str(path), 'rb') as stream:
        root = ET.parse(stream).getroot()
    if root.tag != 'tv':
        raise ValueError('Expected an XMLTV tv root')
    for channel in root.findall('channel'):
        cid = channel.get('id', '')
        if not cid.strip() or cid in ids:
            raise ValueError('Empty or duplicate XMLTV channel ID')
        ids.add(cid)
        for name in channel.findall('display-name'):
            if norm(name.text):
                names[norm(name.text)].add(cid)
    if not ids:
        raise ValueError('No XMLTV channels')
    return ids, names


def align(text, ids, names):
    if not text.lstrip().startswith('#EXTM3U'):
        raise ValueError('Expected an extended M3U playlist')
    stats = collections.Counter()
    result = []
    for line in text.splitlines(keepends=True):
        if not line.startswith('#EXTINF:'):
            result.append(line)
            continue
        body = line.rstrip('\r\n')
        ending = line[len(body):]
        comma = COMMA.search(body)
        if not comma:
            stats['invalid'] += 1
            result.append(line)
            continue
        header, title = body[:comma.start()], body[comma.end():]
        pairs = [(k.lower(), v) for k, v in ATTR.findall(header)]
        attrs = dict(pairs)
        if sum(k == 'tvg-id' for k, v in pairs) > 1 or header.count('"') % 2:
            stats['invalid'] += 1
            result.append(line)
            continue
        old = attrs.get('tvg-id', '')
        if old in ids:
            stats['existing'] += 1
            result.append(line)
            continue
        candidates = set()
        for name in (attrs.get('tvg-name'), title):
            candidates.update(names.get(norm(name), set()))
        if len(candidates) != 1:
            stats['ambiguous' if candidates else 'unmatched'] += 1
            result.append(line)
            continue
        cid = next(iter(candidates))
        if any(c in cid for c in '"\r\n'):
            stats['invalid'] += 1
            result.append(line)
            continue
        replacement = 'tvg-id="' + cid + '"'
        header = ID_ATTR.sub(lambda _: replacement, header, count=1) if ID_ATTR.search(header) else header + ' ' + replacement
        result.append(header + ',' + title + ending)
        stats['aligned'] += 1
    if not sum(stats.values()):
        raise ValueError('No EXTINF entries')
    return ''.join(result), stats


def run(playlist, guide, output, strict=False):
    if output.resolve() in (playlist.resolve(), guide.resolve()) or output.exists():
        raise ValueError('Refusing to overwrite input or existing output')
    ids, names = index_guide(guide)
    with playlist.open('r', encoding='utf-8-sig', newline='') as stream:
        original = stream.read()
    updated, stats = align(original, ids, names)
    if strict and any(stats[k] for k in ('unmatched', 'ambiguous', 'invalid')):
        raise ValueError('Strict alignment failed: {}'.format(dict(stats)))
    created = False
    try:
        with output.open('x', encoding='utf-8', newline='') as stream:
            created = True
            stream.write(updated)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        if created:
            output.unlink()
        raise
    return stats


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('playlist', 'guide', 'output'):
        parser.add_argument(name, type=pathlib.Path)
    parser.add_argument('--strict', action='store_true')
    args = parser.parse_args(argv)
    try:
        stats = run(args.playlist, args.guide, args.output, args.strict)
    except (OSError, ValueError, ET.ParseError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print('Alignment summary: ' + ', '.join('{}={}'.format(k, stats[k]) for k in ('existing', 'aligned', 'unmatched', 'ambiguous', 'invalid')))
    return 0


if __name__ == '__main__':
    sys.exit(main())

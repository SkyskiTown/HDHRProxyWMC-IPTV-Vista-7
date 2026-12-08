"""Validate channel-list pointer and document SHA256 using only Python 3.8 stdlib."""
import hashlib
import json
import pathlib
import re
import sys


def validate(directory):
    root = pathlib.Path(directory).resolve()
    with (root / 'current.json').open('r', encoding='utf-8-sig') as f:
        pointer = json.load(f)
    if pointer.get('version') != 1:
        raise ValueError('Unsupported channel list pointer')
    name = pointer.get('file', '')
    if not isinstance(name, str) or re.fullmatch(r'ChannelList-[0-9a-f]{64}-[0-9a-f]{12}\.docx', name) is None:
        raise ValueError('Invalid channel list filename')
    expected = pointer.get('sha256', '')
    if not isinstance(expected, str) or re.fullmatch(r'[0-9a-fA-F]{64}', expected) is None:
        raise ValueError('Invalid channel list SHA256')
    target = root / name
    if not target.is_file():
        raise FileNotFoundError('Start HDHRProxy to create the channel list first')
    digest = hashlib.sha256()
    with target.open('rb') as f:
        for buf in iter(lambda: f.read(1024*1024), b''):
            digest.update(buf)
    if digest.hexdigest().lower() != expected.lower():
        raise ValueError('Channel list changed or damaged; restart HDHRProxy to regenerate')
    return str(target)


def main():
    try:
        if len(sys.argv) != 2:
            raise ValueError('Usage: validate_current.py CHANNEL_LIST_DIRECTORY')
        print(validate(sys.argv[1]))
    except Exception as exc:
        print('HDHRProxy channel list: ' + str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())

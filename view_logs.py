"""Follow UTF-8 project logs without PowerShell 3+ or external modules."""
from collections import deque
import argparse
import pathlib
import sys
import time


def read_lines(path, position=0, last=None):
    """Close the file between polls so the writer can rotate it on Windows."""
    with path.open('rb') as f:
        if position:
            f.seek(position)
        lines = deque(maxlen=last)
        for line in f:
            if not line.endswith(b'\n'):
                # A writer may still be writing this line; read it next poll.
                return list(lines), f.tell() - len(line)
            lines.append(line)
        return list(lines), f.tell()


def follow(root, lines=40, interval=1):
    root = pathlib.Path(root)
    previous = None
    offset = 0
    while True:
        candidates = (root/'epg'/'auto_epg.log', root/'unified_runtime.log')
        try:
            path = next(p for p in candidates if p.is_file())
        except StopIteration:
            if previous is not None:
                previous = None
            time.sleep(interval)
            continue
        try:
            info = path.stat()
            identity = (path, info.st_dev, info.st_ino, info.st_ctime_ns if sys.platform == 'win32' else 0)
            reset = identity != previous or info.st_size < offset
            batch, offset = read_lines(path, 0 if reset else offset, lines if reset else None)
            previous = identity
        except OSError:
            time.sleep(interval)
            continue
        for row in batch:
            print(row.decode('utf-8', errors='replace').rstrip('\r\n'), flush=True)
        time.sleep(interval)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', default=str(pathlib.Path(__file__).resolve().parent))
    args = parser.parse_args()
    print('Following HDHRProxy log (Ctrl+C to exit)...', flush=True)
    try:
        follow(args.root)
    except KeyboardInterrupt:
        return 0
    return 0


if __name__ == '__main__':
    sys.exit(main())

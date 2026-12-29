"""Verify the actual FFmpeg/FFprobe pair before installing on Windows 7."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def run(exe, args):
    p = subprocess.run([str(exe)] + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       timeout=45, check=False)
    if p.returncode:
        raise RuntimeError('{} returned {}: {}'.format(exe.name, p.returncode,
                           p.stderr.decode('utf-8', errors='replace')[-2000:]))
    return p.stdout.decode('utf-8', errors='replace')


def validate_pair(ffmpeg, ffprobe, required_version='7.0.1'):
    ffmpeg, ffprobe = Path(ffmpeg).resolve(), Path(ffprobe).resolve()
    for exe in (ffmpeg, ffprobe):
        if not exe.is_file():
            raise FileNotFoundError(str(exe))
    a = run(ffmpeg, ['-version']).splitlines()[0].split()
    b = run(ffprobe, ['-version']).splitlines()[0].split()
    if len(a) < 3 or len(b) < 3 or a[:2] != ['ffmpeg','version'] or b[:2] != ['ffprobe','version'] or a[2] != b[2]:
        raise RuntimeError('FFmpeg/FFprobe must be from the same build')
    # Gyan release binaries include a build identifier after the release number.
    # Accept the exact Essentials release suffix only; keep the full-token
    # equality check above so different builds cannot be mixed.
    if required_version is not None and a[2] not in (
            required_version, required_version + '-essentials_build-www.gyan.dev'):
        raise RuntimeError('Windows 7 baseline requires FFmpeg/FFprobe version '+required_version)
    with tempfile.TemporaryDirectory() as tmp:
        for encoder, codec in [('libx264','h264'),('mpeg2video','mpeg2video')]:
            target = Path(tmp) / (codec + '.ts')
            run(ffmpeg, ['-hide_banner','-loglevel','error','-nostdin',
                '-f','lavfi','-i','testsrc2=size=320x240:rate=25',
                '-f','lavfi','-i','sine=frequency=1000:sample_rate=48000',
                '-t','1','-c:v',encoder,'-pix_fmt','yuv420p','-c:a','ac3',
                '-f','mpegts','-y',str(target)])
            streams = json.loads(run(ffprobe,['-v','error','-show_streams','-of','json',str(target)]))['streams']
            pairs = {(s.get('codec_type'),s.get('codec_name')) for s in streams}
            if not {('video',codec),('audio','ac3')}.issubset(pairs):
                raise RuntimeError('MPEG-TS smoke test failed for '+encoder)
    return a[2]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('ffmpeg'); p.add_argument('ffprobe')
    args=p.parse_args()
    if os.name == 'nt':
        import ctypes
        # Prevent loader-error dialogs from blocking an unattended smoke test.
        ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002 | 0x8000)
    try:
        print('FFmpeg pair passed local H.264/MPEG-2 + AC3 MPEG-TS tests: '+validate_pair(args.ffmpeg,args.ffprobe))
    except Exception as exc:
        print('FFmpeg preflight failed: '+str(exc),file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())

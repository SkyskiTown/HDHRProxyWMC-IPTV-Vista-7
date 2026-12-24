"""Loopback-only end-to-end smoke test; requires FFmpeg/FFprobe on PATH.

Runs the real main entry point with synthetic media, validates HTTP, UDP
discovery, persistent layout, and clean termination. Do not run alongside an
existing HDHomeRun service (UDP/TCP 65001).
"""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

from hdhr_proxy.discovery import (
    HDHR_TYPE_DISCOVER_REQ, HDHR_TYPE_DISCOVER_RPY, HDHR_TAG_DEVICE_TYPE,
    HDHR_TAG_DEVICE_ID, HDHR_TAG_TUNER_COUNT, _encode_u32_tlv,
    _seal_frame, _parse_frame,
)
from hdhr_proxy.probe import probe_stream


def main():
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        with socket.socket() as listener:
            listener.bind(('127.0.0.1', 0))
            port = listener.getsockname()[1]
        clip = work / 'source.mpg'
        subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error',
                        '-f', 'lavfi', '-i', 'testsrc2=size=320x240:rate=25',
                        '-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo',
                        '-t', '2', '-c:v', 'mpeg2video', '-c:a', 'mp2', str(clip)],
                       check=True, timeout=60)
        (work / 'channels.m3u').write_text('#EXTM3U\n#EXTINF:-1,Smoke\nsource.mpg\n', encoding='utf-8')
        config = {'listen_ip': '127.0.0.1', 'http_port': port,
                  'm3u_file': str(work / 'channels.m3u'), 'device_id': '104FFFFF',
                  'tuner_count': 2, 'force_vista_mode': True, 'ffmpeg_copy_video': 'off',
                  'ffmpeg_hw_accel': 'off', 'ffmpeg_hw_decode': 'off'}
        (work / 'config.json').write_text(json.dumps(config), encoding='utf-8')
        base = 'http://127.0.0.1:%d' % port
        with open(str(work / 'proxy.log'), 'w+') as log:
            proc = subprocess.Popen([sys.executable, str(root / 'main.py'), '--config',
                                     str(work / 'config.json')], cwd=str(work), stdout=log,
                                    stderr=subprocess.STDOUT)
            try:
                deadline = time.monotonic() + 15
                while True:
                    if proc.poll() is not None:
                        raise RuntimeError('Proxy exited before readiness: %s' % proc.returncode)
                    try:
                        with urllib.request.urlopen(base+'/lineup.json', timeout=1) as response:
                            lineup = json.load(response)
                        break
                    except OSError:
                        if time.monotonic() >= deadline:
                            raise
                        time.sleep(.1)
                assert len(lineup) == 1
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
                    udp.settimeout(2)
                    req = _seal_frame(HDHR_TYPE_DISCOVER_REQ,
                                      _encode_u32_tlv(HDHR_TAG_DEVICE_TYPE, 0xffffffff)
                                      + _encode_u32_tlv(HDHR_TAG_DEVICE_ID, 0xffffffff))
                    udp.sendto(req, ('127.0.0.1', 65001))
                    frame, tags = _parse_frame(udp.recv(4096))
                assert frame == HDHR_TYPE_DISCOVER_RPY and tags[HDHR_TAG_TUNER_COUNT][0] == b'\x02'
                with socket.create_connection(('127.0.0.1',65001), timeout=2):
                    pass
                with urllib.request.urlopen(lineup[0]['URL'], timeout=25) as response:
                    payload = response.read()
                assert len(payload) > 1880 and payload[0] == 0x47, len(payload)
                dest = work / 'served.ts'
                dest.write_bytes(payload)
                info = probe_stream(str(dest), 'ffprobe')
                assert info and info['video_codec']=='mpeg2video' and info['audio_codec']=='ac3', info
                assert (work / 'channel_layout.json').is_file()
                print('HTTP/UDP discovery, TCP listener, channel layout, MPEG-2/AC3 payload:', len(payload))
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
                    raise
                print('Proxy exit code:', proc.returncode)
                if proc.returncode not in (0, -15):
                    log.seek(0)
                    print(log.read())
                    raise RuntimeError('Unexpected proxy shutdown status')


if __name__ == '__main__':
    main()

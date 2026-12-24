"""Exercise real FFmpeg and FFprobe against a generated local clip, not IPTV."""
import argparse
import pathlib
import subprocess
import tempfile
from unittest import mock
from hdhr_proxy.discovery import DiscoveryServer
from hdhr_proxy.probe import probe_stream
from hdhr_proxy.streamer import ffmpeg_available, ffmpeg_transcode_stream
from hdhr_proxy.hardware import ffmpeg_encoder_list

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('ffmpeg')
    ap.add_argument('ffprobe')
    args = ap.parse_args()
    assert ffmpeg_available(args.ffmpeg)
    assert 'mpeg2video' in ffmpeg_encoder_list(args.ffmpeg)
    with tempfile.TemporaryDirectory() as temp:
        src = str(pathlib.Path(temp) / 'test.mpg')
        subprocess.run([args.ffmpeg, '-hide_banner', '-loglevel', 'error', '-y',
                        '-f', 'lavfi', '-i', 'testsrc2=size=320x240:rate=25',
                        '-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo',
                        '-t', '2', '-c:v', 'mpeg2video', '-c:a', 'mp2', src],
                       check=True, timeout=60)
        info = probe_stream(src, args.ffprobe)
        assert info and info['video_codec'] == 'mpeg2video', info
        server = DiscoveryServer(device_id='104FFFFF', base_url='http://127.0.0.1:5004', tuner_count=1)
        server.ffmpeg_path = args.ffmpeg
        server.ffprobe_path = args.ffprobe
        server.hw_accel = 'off'
        server.hw_decode = 'off'
        server.output_codec = 'mpeg2video'
        server.force_vista_mode = True
        with mock.patch.object(server, '_should_copy_video', return_value=False):
            command = server._build_udp_ffmpeg_cmd(src)
        print('Command:', command, flush=True)
        out = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
        if out.returncode:
            raise RuntimeError(out.stderr.decode('utf-8', 'replace'))
        assert len(out.stdout) >= 1880 and out.stdout[0] == 0x47, len(out.stdout)
        dest = pathlib.Path(temp) / 'output.ts'
        dest.write_bytes(out.stdout)
        result = probe_stream(str(dest), args.ffprobe)
        assert result and result['video_codec'] == 'mpeg2video' and result['audio_codec'] == 'ac3', result
        print('Real local MPEG-2/AC3 transport stream validated:', len(out.stdout))
        # Exercise the HTTP stream generator as well, not only legacy UDP argv.
        http_ts = b''.join(ffmpeg_transcode_stream(src, args.ffmpeg, vista_mode=True, hw_accel='off'))
        assert len(http_ts) >= 1880 and http_ts[0] == 0x47, len(http_ts)
        dest.write_bytes(http_ts)
        result = probe_stream(str(dest), args.ffprobe)
        assert result and result['video_codec'] == 'mpeg2video' and result['audio_codec'] == 'ac3', result
        print('Real HTTP MPEG-2/AC3 stream generator validated:', len(http_ts))

if __name__ == '__main__':
    main()

# Local compatibility changes

Snapshot from the actual working installation. The two fixes are already in `hdhr_proxy/discovery.py`; do not apply the reference patches again.

- EOF: disable `reconnect_at_eof` on the UDP bridge input path.
- Tune Wait: wait for a unique ATSC subchannel when program=0 is ambiguous, and avoid premature/repeated stream startup.
- User reported successful switching after the Tune Wait patch.
- Actual configuration uses `ffmpeg_copy_video: off`, `ffmpeg_output_codec: mpeg2video`, `ffmpeg_hw_accel: auto`, `ffmpeg_hw_decode: off`, AC-3 and 4000k. This is a compatibility baseline, not a guarantee for every channel.
- EPG: 1,959 mapping records, 860 fixed source preferences, 21 verified backup rules. V17 updater, V20 preparation, V21 import. MCE import and unattended end-to-end operation are not yet validated.
- Original Windows build scripts and their small Vista guide-import helper are retained. Scheduled GitHub release builds are disabled; manual workflow remains available.

## Local setup

Copy `config.example.json` to `config.json`. Supply your own M3U file at `playlists/channels.m3u`, or set `m3u_file` to null and `m3u_url` to your private URL. Install FFmpeg/FFprobe separately, and set paths if needed. For a normal proxy-only launch use `python main.py --config config.json`. The upstream `run_proxy_wmc.bat` also requests guide mapping.

For EPG see `epg/README.txt`. Generated guide files, logs, and local subscriptions are excluded. Keep this snapshot private unless redistribution rights are confirmed.

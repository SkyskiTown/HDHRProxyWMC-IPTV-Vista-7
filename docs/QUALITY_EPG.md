# v0.2.0-rc1 — MCE video quality and EPG automation

Based on the user's tested v0.1.0 snapshot; EOF and Tune Wait fixes retained.

## Video

The Windows 7+ H.264 UDP tuner encoder no longer passes `-r 30000/1001`. FFmpeg CFR mode chooses the nominal input frame rate. This avoids forced 25/50-to-29.97 conversion for normal CFR inputs; damaged timestamps, variable-frame-rate sources and live buffering may still cause drops/duplicates. H.264 Level 4.2 is used for up to 1080p60; compatibility with the actual MCE decoder and GPU is not yet confirmed. The current 1920x1080 output, 16:9, short GOP, no B frames, AC-3, TS mux rate, PID mapping and hardware decoding policy remain unchanged. Vista MPEG-2 and HTTP direct streaming are unchanged. 4K and native-resolution/aspect adaptation are deliberately deferred.

- 8000k default / example; existing local configuration is not read from GitHub. HLS quality profile can add 500k as before. Keep `ffmpeg_copy_video: off` because 4.9 and 4.10 were audio-only with auto. Keep `ffmpeg_hw_decode: off`.
- Modern UDP H.264 encoding presets: libx264 veryfast, QSV fast, NVENC p3, AMF balanced. Hardware driver availability and realtime performance are unverified. If a GPU fails to encode or cannot keep up, restore the prior video source files rather than altering tuner logic. No claim of lossless conversion.
- Existing startup command-line options override config. Check for `--bitrate` and `--copy-video` overrides.

## EPG (Python 3.9+, Windows admin)

V17 source rules, 1959 fixed rows, V20 audited MXF generator and V21 EPG123 importer are retained. Use `epg/enable_auto_epg.cmd` as administrator after starting HDHRProxy, closing MCE/EPG123, confirming no ongoing/upcoming recording, and backing up guide settings in EPG123. First refreshes or uses an existing valid guide, validates MXF, prompts YES for a manual import. Verify actual listings and times in MCE, close it, type OK. The script then registers one task (replaces `TH67 EPG Daily Update`) at :15/:45 and logon. Task runs in the signed-in admin user's session; it does not wake the PC or run when logged off. It attempts catch-up for the latest missed download slot; four slots 00:15/06:15/12:15/18:15 local time. Download failure retries at next tick. It checks input and MXF SHA256 and avoids identical imports, uses one OS file lock shared by manual CMD entry points. Unattended import is paused if lineup changes, if MCE/EPG123/import processes are open, or if an import outcome is uncertain. EPG123 is never invoked with -F. No Clean Start, rescan, database deletion or forced process termination. A new import requires a verified current lineup. Actual recording state is also guarded by EPG123 itself, not by process names alone.

A zero client return code is not proof of MCE guide success: automatic runs additionally look for fresh EPG123 client log confirmation. If unavailable or an error is reported, `inflight` remains set; investigate MCE and report before reauthorizing. No blind retry. A manual first import can be verified visually even without client log confirmation. `epg/disable_auto_epg.cmd` disables the task and automatic imports. `epg/install_task.cmd` registers the task after initial verification if registration fails. Disable competing EPG123/import tasks if detected; arbitrary third-party wrappers may not be detectable. Do not invoke worker scripts directly. Runtime logs, state, guide, MXF and task backup XML stay local. `auto_epg.log`, `EPG_V20_Report.zip`, `EPG_V21_Report.zip` are troubleshooting files.

EPG123 scheduling reference: https://garyan2.github.io/task.html

## Validation

Linux unittest suite: 127 tests run, 1 skipped, no failures. FFmpeg/libx264 test with 8000k and 1920x1080 output: 25 fps -> 50 frames/2s; 29.97 fps -> 60; 50 fps -> 100; 60 fps -> 120. Synthetic CFR streams only. GPU, Windows task registration, EPG123 client log format, real WMC playback and guide import require Windows machine validation.

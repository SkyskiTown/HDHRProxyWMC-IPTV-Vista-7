# v0.2.0-rc2 development snapshot — 2026-11-26

This source snapshot combines the RC1 video/EPG update, Stable Channel Layout V1, and EPG Name Fix V1. It preserves the EOF and Tune Wait fixes, 8000k example bitrate, source-rate H.264 encoding, and fixed 1959-row EPG mapping. It is not a formal stable release.

## Stable channel layout

ATSC channel assignments are stored in local `channel_layout.json`. Retain it across upgrades. Existing slots and guide numbers are reserved even when channels disappear; metadata identities and hashed stream URLs distinguish channels. Unknown/corrupt layout or a changed tuner plan is rejected rather than silently renumbered. Identical metadata with changed URLs can be ambiguous and may be treated as new channels. DVB-T is unchanged. New channels may still require MCE discovery.

## EPG names and service identity

The V20 generator retains the original tuner matching identity and channel number, but publishes real channel names as MXF service callSign. A local `epg/mxf_service_ids.json` registry preserves service UIDs and their related channel UIDs, including reserved slots. The unchanged approved lineup updates existing services without EPG123 -MATCH; an initial or changed lineup still requires matching and manual review. Unattended import pauses on lineup changes. YES, OK and REVIEWED confirmations are case-insensitive.

For a fresh installation, copy config.example.json to config.json, fill in local playlist settings, install the required Python dependencies and FFmpeg/FFprobe (see README). start.cmd/run_proxy_wmc.bat expect ffmpeg.exe and ffprobe.exe beside main.py; alternatively launch main.py with the appropriate paths. Python 3.9+ is required for the integrated EPG tools. Do not commit config.json, generated state, reports or credentials.

For an existing installation, keep channel_layout.json, epg/mxf_service_ids.json and EPG state together with the existing config. If upgrading from an already-imported RC1 without a service UID registry, use the tested EPG Name Fix V1 installer to seed from the last verified MXF before replacing the old EPG scripts. Do not create an empty registry, delete the prior MXF, or use Clean Start to bypass the guard. The migration helper seed_registry in epg/mxf_names.py validates the previous MXF digest and lineup. Back up the guide settings, disable automatic EPG tasks and close MCE/EPG123 before guide import. Keep HDHRProxy running and ensure no recording is in progress or imminent. See docs/QUALITY_EPG.md for the scheduling design; run epg/enable_auto_epg.cmd as administrator and verify listings and names before authorizing automation.

## Validation

- User-reported Windows MCE playback: main playback cases and original source-rate optimization verified; Hebei 4K audio issue was reproduced in copied original audio (source/read path suspected, no global audio changes).
- Actual playlist validation report: 12/12 checks passed, 2678 active channels and 2684 reserved slots, original local files unchanged.
- User verified English and Chinese channel name restoration with original EPG listings in MCE, then confirmed the full name-fix import was normal.
- Repeated MCE restart/no-rescan behavior and unattended scheduled EPG imports remain pending end-to-end verification.
- Local combined-source unittest run: 134 tests, 133 passed, 1 skipped. Updated the test mock for the new match argument and checked same-lineup no-MATCH behavior.

This repository intentionally excludes the user's live subscription, config, FFmpeg binaries, locally generated registries, guide data and reports. Existing CI and upstream tracking remain intact.

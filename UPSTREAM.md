# Upstream tracking

## Baseline

- Upstream: [jns630/HDHRProxyWMC-IPTV-Vista-7](https://github.com/jns630/HDHRProxyWMC-IPTV-Vista-7), branch main.
- Last reviewed upstream commit: [3806efd6e843d3ec9a738c1115e2f4114e1a9d2f](https://github.com/jns630/HDHRProxyWMC-IPTV-Vista-7/commit/3806efd6e843d3ec9a738c1115e2f4114e1a9d2f).
- Enhanced stable snapshot: `f49a2b13b2da150ab134a09a9384e56d438eeacc` (v0.1.0).
- RC1 candidate: `7ecd2f3c55bf022eb62915867e03cd50908b037b`.
- Review date: 2026-11-25. Enhanced was created from a ZIP, not a Git fork. The initial Enhanced commit has no parent; upstream and Enhanced do not share Git ancestry. The baseline is established by comparing file blobs, not by a Git merge base.

At the stable baseline, 40 shared files were byte-identical to upstream, 6 shared paths differed, 28 were Enhanced-only and 5 upstream-only. The old upstream agent/fix-ffmpeg-compatibility branch was 36 commits behind main and had no unique commits.

## Maintenance procedure

1. Check upstream main and releases; record the exact old/new SHA and review the upstream diff.
2. Create a temporary integration branch from develop. Use the recorded upstream baseline, new upstream tree and Enhanced tree for a three-way content comparison. Do not use an unrelated-history merge or force-push main.
3. Prefer upstream fixes where equivalent or better, but preserve the verified EOF and Tune Wait changes, Chinese TVCT names, ATSC service/PID mapping, and local privacy exclusions.
4. Protect RC1's source-rate encoding, 8000k default, copy-video off example, and 1,959 EPG mappings, 860 source preferences, 21 backup rules, update and import safeguards. Do not include actual M3U URLs, local configuration, guide artifacts, logs or binaries that are not required.
5. Run the regression suite from the repository root: python -m unittest discover -s tests -v. Verify 3.1/3.3 continuous switching, 4.9/4.10 picture/audio, 25/50 fps, long playback, and EPG123 import on real Windows MCE before merging into main.
6. Record reviewed SHA, imported changes, conflicts and test outcomes here; advance the tracked baseline only after integration. The stable main branch remains unchanged until validation.

## History

| Date | Upstream SHA | Action |
| --- | --- | --- |
| 2026-11-25 | 3806efd | Compared upstream main with stable Enhanced snapshot; no later main commit observed. RC1 prepared independently on develop. |

Repository is private; confirm third-party redistribution permissions before any public release. Automated monitoring is read-only; no automatic merge or publication.

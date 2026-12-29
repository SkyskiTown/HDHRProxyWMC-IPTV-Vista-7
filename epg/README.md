# TH67 EPG v0.2.0-rc1

[Original TXT](README.txt) · [Current RC2 notes](../docs/RC2.md) · [简体中文使用指南](README.zh-CN.md) · [简体中文 TXT](README.zh-CN.txt)

> Historical RC1 instructions, reformatted from README.txt. For current RC2 behavior and migration, use the RC2 notes and the current Chinese user guide.

V17 updater + V20 MXF + V21 import + single-task automation.

**Requirements:** Python 3.9+. See [video quality and EPG automation](../docs/QUALITY_EPG.md) for details.

## Initial setup

1. Start HDHRProxy. Do not rescan the existing working lineup.
2. Close MCE and EPG123, ensure no recording, back up EPG123 settings.
3. Right-click `enable_auto_epg.cmd`, **Run as administrator**. Type `YES` at manual import prompt.
4. Open MCE, check actual guide and programme times, close it, type `OK` only if correct.
5. A single scheduled task is registered. If conflicts are detected, resolve in Task Scheduler and run `install_task.cmd` as administrator.

## Schedule

| Operation | Frequency / condition |
| --- | --- |
| Downloads | 00:15 / 06:15 / 12:15 / 18:15 |
| Import check | Each 30 min |
| Execution | When current user is logged in |

## Manual operation and disabling

- Run `disable_auto_epg.cmd` as administrator to disable automatic updates.
- Manual `update.cmd`, `prepare_mce.cmd`, `prepare_and_import.cmd` use the same lock.
- Do not invoke worker scripts directly.

## Safeguards and troubleshooting

Source mapping and provider rules unchanged. Logs/reports/state are local only. No forced imports or database resets. Automatic import pauses when busy, lineup changes, or uncertain result.

See `auto_epg.log` and `EPG_V21_Report.zip`.

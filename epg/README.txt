TH67 EPG v0.2.0-rc1 (V17 updater + V20 MXF + V21 import + single-task automation)
Python 3.9+ required. See ../docs/QUALITY_EPG.md for details.
1. Start HDHRProxy. Do not rescan the existing working lineup.
2. Close MCE and EPG123, ensure no recording, back up EPG123 settings.
3. Right-click enable_auto_epg.cmd, Run as administrator. Type YES at manual import prompt.
4. Open MCE, check actual guide and programme times, close it, type OK only if correct.
5. Single scheduled task is registered. Downloads at 00:15/06:15/12:15/18:15, import check each 30 min; runs when current user is logged in. If conflicts are detected, resolve in Task Scheduler and run install_task.cmd as administrator.
6. disable_auto_epg.cmd as administrator disables automatic updates. Manual update.cmd, prepare_mce.cmd, prepare_and_import.cmd use same lock. Do not invoke worker scripts directly.
Source mapping and provider rules unchanged. Logs/reports/state are local only. No forced imports or database resets. Automatic import pauses when busy, lineup changes, or uncertain result. See auto_epg.log and EPG_V21_Report.zip.

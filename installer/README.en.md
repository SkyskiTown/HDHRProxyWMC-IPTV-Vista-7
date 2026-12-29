# Windows 7 + HDHRProxy Deployment and Compatibility

> **IMPORTANT:** If a dependency version causes a compatibility error (for example, EPG123), provide the AI coding assistant with the complete CMD error screenshot or text and the actual installed version. Ask the AI to rewrite the affected code based on the error. Redact private M3U URLs and credentials before sharing.

Target: Windows 7 Professional SP1 x64 with native Windows Media Center. This repository's main branch is based on deployed source snapshot `0c9a178`. **Windows 7 hardware acceptance passed on December 28, 2026 (user-confirmed):** installation, tuner and TV signal detection, channel playback, EPG123 guide import, and manual guide verification. Unattended import was authorized for the current lineup; subsequent scheduled runs still require log verification.

## Original installer reference versions

The versions below are the original installer baseline, not mandatory permanent versions for every working installation. Dependency versions were adjusted on the actual installation; the final version of each component was not recorded here. The current source snapshot still contains version checks and preflight safeguards. A different version may require a targeted compatibility change.

| Component | Reference version or compatibility requirement | Extra install? |
| --- | --- | --- |
| OS | Windows 7 Professional SP1 x64, UEFI/GPT | Windows ISO |
| Media Center | Built-in Windows 7 Media Center | No community port |
| PowerShell | Native Windows PowerShell **2.0 minimum** | **No WMF 5.1 / PowerShell 7** |
| Python | CPython **3.8.10 x64**, `C:\Program Files\Python38` | Yes; **PATH is not required** |
| .NET Framework | **4.8**, registry Release >= 528040 | Yes |
| EPG123 | **1.8.4.3 Client Only (original version check)** | Yes; other compatible versions may need changes |
| FFmpeg + FFprobe | **7.0.1 Essentials x64, same build** | Yes; original preflight version; other matching builds need compatibility testing |
| HDHomeRun/BDA driver | Vendor-supported Windows 7 x64 release for actual hardware | Yes; no guessed universal version |
| Word | Word 2013 SP1 | Optional: collapsible headings and print dialog |
| Windows AIK | Windows 7 AIK / WinPE 3.0 | Build computer only |
| UltraISO | UEFI optical catalog and DVD DL capable release | Build computer only |

**The Windows 7 TARGET requires only its built-in PowerShell 2.0.** The standalone installer uses Python 3.8 for JSON and file hashing and the native Task Scheduler COM API. Windows 10/11 ISO preparation machines may use the Windows PowerShell 5.1 they already ship with; this is NOT a target machine dependency.

The bundled installer installs to `C:\HDHRProxy`; Python goes to `C:\Program Files\Python38`; a single Task Scheduler 2.0 job launches the unified proxy/EPG runtime after first OOBE login. Avoid independent EPG tasks.

Local snapshot regression: 184 tests run (183 passed, 1 skipped). Prior hosted CI covered Python 3.8, script parsing, and Task Scheduler COM checks. Hardware acceptance applies to the user's actual installation, not every version combination, fresh SP1 system, other OS, scheduled import cycle, or Sysprep/WinPE recovery.

## Dependency compatibility and AI-assisted troubleshooting

1. If EPG123, Python, FFmpeg/FFprobe, .NET, or another dependency triggers a version check or runtime error, stop the failed installation or update. Capture the complete CMD message, the command, and the actual installed version.
2. Share a redacted screenshot or text of the CMD output, the dependency versions, and the current repository revision with an AI coding assistant. Ask it to identify the specific version check, executable path, invocation argument, or interface mismatch and update the relevant code and tests. Review `installer/install.ps1`, `project_python.cmd`, `win7_preflight.py`, and, for EPG imports, `epg/import_mce_v21.py`. Do not arbitrarily downgrade or bypass safeguards.
3. Back up the existing installation, configuration, channel layout, and EPG state. Rerun the preflight and regression tests, then verify playback, channel matching, and the guide in Media Center before deploying the fix. An exit code of zero alone does not establish a successful guide match.
4. Remove real M3U/M3U8 subscription URLs, access tokens, usernames, passwords, and private configuration before sharing logs. Never commit raw local logs or subscription files to the public repository.

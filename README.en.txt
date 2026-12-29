Windows 7 + HDHRProxy - Deployment and Compatibility

IMPORTANT: If a dependency version causes a compatibility error (for example, EPG123), provide the AI coding assistant with the complete CMD error screenshot or text and the actual installed version. Ask the AI to rewrite the affected code based on the error. Redact private M3U URLs and credentials before sharing.

Hardware acceptance: December 28, 2026. The user confirmed Windows 7 installation, tuner detection, TV signal detection, channel playback, and EPG123 guide import. Unattended import was authorized for the current lineup; later scheduled runs still require log verification.
Version note: The versions below are the original installer reference baseline. Actual dependency versions were adjusted; exact final versions were not recorded. The source still contains version checks, so alternative versions may require code changes.
Troubleshooting: On EPG123, Python, FFmpeg/FFprobe, or other version errors, give an AI coding assistant the complete redacted CMD output, installed versions, and repository revision. Ask it to adapt the relevant check or invocation and add tests. Back up the installation, retain safety checks, and verify the fix on the actual machine. Remove real M3U URLs, tokens, and passwords before sharing logs.

Reference versions and compatibility requirements:
OS: Windows 7 Professional SP1 x64, UEFI/GPT
Media Center: native Windows 7 edition
PowerShell: built-in 2.0, minimum 2.0, no WMF 5.1
Python: CPython 3.8.10 x64, C:\Program Files\Python38, PATH not required
.NET Framework: 4.8 (Release >= 528040)
EPG123: 1.8.4.3 Client Only (original version check)
FFmpeg / FFprobe: matching 7.0.1 Essentials x64 (original preflight version; other builds need testing)
HDHomeRun BDA: official compatible driver specific to hardware
Word 2013 SP1: optional, for interactive DOCX view/print
Windows AIK (WinPE 3.0): ISO preparation computer only
UltraISO: UEFI boot catalog and DVD DL capable, preparation computer only

Install HDHRProxy into C:\HDHRProxy, Python into C:\Program Files\Python38.
Use native Task Scheduler 2.0 and one unified runtime. Do not create extra EPG tasks.
Acceptance covers the actual installation, not every dependency combination or WinPE recovery.

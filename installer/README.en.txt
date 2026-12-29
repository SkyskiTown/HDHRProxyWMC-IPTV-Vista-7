Windows 7 + HDHRProxy - Unified Dependency Baseline

OS: Windows 7 Professional SP1 x64, UEFI/GPT
Media Center: native Windows 7 edition
PowerShell: built-in 2.0, minimum 2.0, no WMF 5.1
Python: CPython 3.8.10 x64, C:\Program Files\Python38, PATH not required
.NET Framework: 4.8 (Release >= 528040)
EPG123: 1.8.4.3 Client Only
FFmpeg / FFprobe: matching 7.0.1 Essentials x64 (UNVERIFIED candidate on Win7)
HDHomeRun BDA: official compatible driver specific to hardware
Word 2013 SP1: optional, for interactive DOCX view/print
Windows AIK (WinPE 3.0): ISO preparation computer only
UltraISO: UEFI boot catalog and DVD DL capable, preparation computer only

Install HDHRProxy into C:\HDHRProxy, Python into C:\Program Files\Python38.
Use native Task Scheduler 2.0 and one unified runtime. Do not create extra EPG tasks.
CI does not replace actual Windows 7 hardware and MCE/EPG/restore tests.

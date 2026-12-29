# Single Windows 7 + HDHRProxy Version Baseline

Target: Windows 7 Professional SP1 x64 with native Windows Media Center. Source branch: `compat/windows-7`. Source/CI checks pass; Windows 7 hardware acceptance remains pending.

| Component | One required target version | Extra install? |
| --- | --- | --- |
| OS | Windows 7 Professional SP1 x64, UEFI/GPT | Windows ISO |
| Media Center | Built-in Windows 7 Media Center | No community port |
| PowerShell | Native Windows PowerShell **2.0 minimum** | **No WMF 5.1 / PowerShell 7** |
| Python | CPython **3.8.10 x64**, `C:\Program Files\Python38` | Yes; **PATH is not required** |
| .NET Framework | **4.8**, registry Release >= 528040 | Yes |
| EPG123 | **1.8.4.3 Client Only** | Yes for MCE EPG import |
| FFmpeg + FFprobe | **7.0.1 Essentials x64, same build** | Yes; candidate, MUST pass real Windows 7 smoke checks |
| HDHomeRun/BDA driver | Vendor-supported Windows 7 x64 release for actual hardware | Yes; no guessed universal version |
| Word | Word 2013 SP1 | Optional: collapsible headings and print dialog |
| Windows AIK | Windows 7 AIK / WinPE 3.0 | Build computer only |
| UltraISO | UEFI optical catalog and DVD DL capable release | Build computer only |

**The Windows 7 TARGET requires only its built-in PowerShell 2.0.** The standalone installer uses Python 3.8 for JSON and file hashing and the native Task Scheduler COM API. Windows 10/11 ISO preparation machines may use the Windows PowerShell 5.1 they already ship with; this is NOT a target machine dependency.

The bundled installer installs to `C:\HDHRProxy`; Python goes to `C:\Program Files\Python38`; a single Task Scheduler 2.0 job launches the unified proxy/EPG runtime after first OOBE login. Avoid independent EPG tasks.

CI proves only Python 3.8 regression compatibility and parser/COM tests. It does not prove Windows 7/FFmpeg 7.0.1/EPG123/Media Center/WinPE hardware interoperability. Stop on failures; do not silently substitute different versions.

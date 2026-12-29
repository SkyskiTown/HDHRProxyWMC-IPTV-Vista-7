# Native automatic EPG import without EPG123 — technical analysis

[Home](../README.en.md) · [简体中文](NATIVE_EPG.zh-CN.md) · [TXT](NATIVE_EPG.en.txt)

Status: planned development; not implemented or tested on Windows.

## 1. Objective and conclusion

Keep the 1959 fixed mappings, V17 downloads, V20 MXF generation, real channel names, persistent channel assignments and Service UIDs. Remove the runtime dependency on epg123Client.exe; do not merely repackage EPG123.

Prefer the operating system's own Media Center import capability, supplemented by channel association, recording safeguards and post-import verification. Database import success does not establish that listings appear on the scanned TV channels.

## 2. Existing implementation

| File | Current capability | Remaining work |
| --- | --- | --- |
| [epg/auto_epg.py](../epg/auto_epg.py) | Scheduling, input hash, shared lock, inflight and duplicate protection | Select native backend; adapt legacy Python and scheduling |
| [epg/import_mce_v21.py](../epg/import_mce_v21.py) | MXF and lineup validation, process checks, EPG123 invocation/log checks, reindex request | Replace EPG123 with verified native import and association |
| [epg/mxf_names.py](../epg/mxf_names.py) | Real callSign and persistent Service/Channel UIDs | Verify name and UID preservation through native backend |
| [hdhr_proxy/mxf.py](../hdhr_proxy/mxf.py) | import_mxf, native LoadMXF, Vista TV Pack path and reindex request | Distinguish data import from association; tighten retry safeguards |
| [hdhr_proxy/vista_guide.py](../hdhr_proxy/vista_guide.py) | Legacy Vista guide XML and helper invocation | Adapt current mappings and verify the legacy guide store |
| [vista_helper/VistaGuideImport.cs](../vista_helper/VistaGuideImport.cs) | System ehepg types and legacy XML loading | Real Vista testing, recording and association checks |

V21 currently locates EPG123 Client, passes -I and optional -MATCH, and relies on fresh client logs. Changing the executable name alone will not remove the functional dependency.

## 3. Options

| Option | Capability and risk | Recommendation |
| --- | --- | --- |
| Native LoadMXF.exe | Microsoft documents MXF import and target-store selection on Windows 7; first-import channel association is not guaranteed | First prove native updates for already associated channels |
| Native import plus independent small association helper | Use local Media Center assemblies to inspect and manage associations; internal interfaces differ across versions | Preferred complete solution without EPG123 binaries |
| Direct database edits | Can damage relations, recordings, indexing and recovery | Reject |
| ATSC PSIP EIT/ETT in-band EPG | Requires event tables, clock, carousel and capacity strategy; WMC collection on scanned/untuned channels needs testing | Separate alternative research, not the primary route |
| Stock Vista ehepg | Different legacy guide format; existing helper is a starting point | Separate implementation and testing |

Microsoft's Windows 7 guide-format documentation establishes native import and persistent UID update semantics. Illustrative command for research only, **not a ready-to-use replacement for RC2**:

~~~bat
"%WINDIR%\ehome\LoadMXF.exe" -i "C:\HDHRProxy\epg\mce_v20\TH67_AutoMatch_V20.mxf"
~~~

If present, request the system reindex task:

~~~bat
schtasks.exe /run /tn "\Microsoft\Windows\Media Center\ReindexSearchRoot"
~~~

Reindexing makes guide data searchable but does not verify channel association or programme content. The public EPG SDK is principally read-oriented; do not assume stable cross-version write/association interfaces. Historical reports demonstrate imported MXF data can exist without appearing in MCE.

## 4. Proposed independent backend

Add an explicitly selected experimental native backend, leaving the current default unchanged. These are design proposals, not implemented features.

1. Detect actual MCE version, target store, local tools and assemblies; validate administrator rights, MXF, programme validity and live tuner lineup identity.
2. Read actual MCE channel associations and recording state using an independent read-only probe. Detect active/imminent recording and other imports. An absent ehshell.exe process is not sufficient; do not forcibly stop recording services.
3. Back up and capture before-state: lineup, tunable channels, Service/Channel UIDs, names, associations and recording schedule. Use the existing lock; persist inflight before writing.
4. Invoke native loader. On Windows 7+ first test the default store; on Vista TV Pack confirm the target rather than looping blindly through candidates; stock Vista uses dedicated XML/ehepg. Do not retry against another store automatically after an uncertain write.
5. Compare actual associations before/after. For first import or changed lineup, associate only unambiguous virtual channels from this project using device ID, scanned identity, frequency, programme and virtual channel number, not names alone. Leave unrelated tuners untouched.
6. For an unchanged approved lineup, update existing programme data without rebuilding associations where possible. Preserve names, UIDs, channel numbers and recording plans; unmatched channels remain tunable.
7. Request reindex and read back actual MCE data to verify listings, names, associations and recordings. Exit codes and logs are supporting evidence. If verification is incomplete, retain inflight and pause until manual review. Restore backups only with explicit approval; no automatic database reset.

Integrate with the existing single scheduled task (four daily downloads and checks every 30 minutes) only after validation. Do not run native and EPG123 imports in parallel. Legacy Python APIs and task registration require separate adaptation; removing EPG123 does not solve Python compatibility by itself.

## 5. System-specific validation

| OS | Native path | Status |
| --- | --- | --- |
| Stock Vista SP2 | Legacy ehepg XML and existing Vista helper | Real-machine test pending |
| Vista SP2 + TV Pack 2008 | System LoadMXF and confirmed mcepg store | Pending |
| Windows 7 SP1 | LoadMXF and local association helper | Priority native platform |
| Windows 8.0 / 8.1 | Native MCE LoadMXF and local helper | Validate assemblies and scheduler separately |
| Windows 10 / 11 | Community MCE loader and matching assemblies | Validate each port; Win11 has EPG123 comparison baseline |

## 6. Implementation and acceptance sequence

- Stage A: back up an isolated test store; use a small set of real test channels. Prove updating an existing associated lineup without launching EPG123.
- Stage B: test a clean MCE environment where EPG123 has never been installed. Verify first import, automatic association, Chinese and English names, channels with no guide data, numbers and preserved recording plans.
- Stage C: test repeated imports, changed listings, reordered/removed/restored/added channels, failures/interruption, active and imminent recordings. Uncertain results must not cause repeated database writes.
- Stage D: test full deployment per OS, scheduling, logon catch-up, locking and recovery. Only after passing should native import become the default and EPG123 be removed from required software.

Acceptance must include a machine without EPG123, not only one previously mapped by EPG123. The latter proves incremental updates at most, not first-time automatic association.

## 7. References

- [Microsoft: Windows Media Center Guide Listings Format (LoadMXF, UID, reindex)](https://learn.microsoft.com/en-us/previous-versions/windows/desktop/windows-media-center-sdk-technical-articles/dd776338(v=msdn.10))
- [Microsoft: Electronic Program Guide SDK](https://learn.microsoft.com/en-us/previous-versions/windows/desktop/windows-media-center-sdk/bb189103(v=msdn.10))
- [Microsoft Q&A: historical report of imported listings not appearing](https://learn.microsoft.com/en-us/answers/questions/2471732/import-windows-media-center-7-epg-by-using-loadmxf)
- [EPG123 1.8.4.4: client workflow, behavioral reference only](https://github.com/garyan2/epg123/blob/1.8.4.4/src/epg123Client/Program.cs)
- [EPG123 1.8.4.4: lineup association management, behavioral reference](https://github.com/garyan2/epg123/blob/1.8.4.4/src/GaRyan2.WmcUtilities/WmcLineups.cs)

RC2's user-verified import path remains unchanged. No runtime code is modified. Implement independently under applicable permissions; do not copy third-party implementations or redistribute system DLLs.

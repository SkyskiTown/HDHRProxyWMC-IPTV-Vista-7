# Windows 7 + HDHRProxy 实机部署与兼容性说明

> **重要提示：** 如果出现版本兼容性问题（例如 EPG123），请将完整的 CMD 报错截图或文本及实际安装版本交给 AI，让 AI 根据报错进行代码改写。分享前请隐藏真实 M3U 地址及凭据等敏感信息。

适用范围：Windows 7 专业版 SP1 x64、原生 Windows Media Center；本仓库 main 基于已部署的 0c9a178 源码快照。**Windows 7 实机验收通过（2026-12-28，用户确认）：** 安装、调谐器识别与电视信号检测、频道播放、EPG123 节目单导入及人工核对通过。已批准当前频道列表的无人值守导入；后续定时执行结果仍需结合实际日志确认。

## 原始安装器参考版本（可按实际兼容情况适配）

下列版本是原始安装器的参考基线，不是所有实机必须永久使用的唯一版本。已部署环境曾按实际兼容情况调整依赖版本，最终组件版本未逐一记录；不要把表中的版本都宣称为实机验收时的版本。当前仓库快照中的安装器仍有版本和预检限制，使用不同版本前可能需要针对性适配。

| 组件 | 参考版本或兼容要求 | 是否需要额外安装 |
| --- | --- | --- |
| Windows | **Windows 7 Professional SP1 x64**，UEFI/GPT | 原版安装 ISO |
| Windows Media Center | **Windows 7 内置版** | 不需要社区移植版本 |
| PowerShell | **Windows 自带的 2.0 即可**，最低 2.0 | **不安装 WMF 5.1、PowerShell 7** |
| Python | **CPython 3.8.10 x64** | 需要，固定安装到 `C:\Program Files\Python38`；不要求修改 PATH |
| .NET Framework | **4.8**（注册表 Release 至少 528040） | 需要；当前安装器检查最低 Release 值 |
| EPG123 | **1.8.4.3 Client Only（原检查值）** | 需要，其他兼容版本可能需适配 |
| FFmpeg / FFprobe | **7.0.1 Essentials x64，两者必须同一构建** | 需要；原预检版本，其他匹配构建需适配并通过实机预检 |
| HDHomeRun / BDA 驱动 | 设备对应的 **Windows 7 x64 官方兼容驱动** | 需要；按具体设备型号选择，不编造统一驱动版本 |
| Word | **Word 2013 SP1**（仅查看折叠标题及打印频道单时） | 可选；生成 DOCX 不需要 Word |
| Windows AIK | **Windows 7 AIK（WinPE 3.0）** | 仅制作安装光盘的电脑需要 |
| UltraISO | 支持打开、保留 UEFI 光盘启动记录及刻录 DVD DL 的版本 | 仅制作安装光盘的电脑需要 |

**PowerShell 的结论只有一个：目标 Windows 7 最低 2.0，不需要 5.1。** 原独立安装器中不兼容 2.0 的 JSON、哈希和对象代码已改造，复杂配置由 Python 3.8 处理。Windows 11 制盘电脑可以使用其自带 PowerShell 5.1；这不是目标 Windows 7 的依赖。

## 系统前置更新及手动入口

Python 3.8 在 Windows 7 SP1 上需要 KB2533623 或包含相同 API 的后续更新（例如 KB3063858），并确保 UCRT（KB2999226 或后续更新）及 SHA-2 签名支持已安装；不要求重复安装已经被取代的更新。安装 Python 后实际运行固定路径的 python.exe 验证。参见 https://docs.python.org/3.8/using/windows.html 。

所有日常批处理通过 project_python.cmd 在 Windows 7 上使用默认的 Python 安装路径，无需 PATH。日志监视采用 Python UTF-8 读取，不依赖 PowerShell 3.0 的 -Tail。安装器在任何退出路径清理暂存配置。

## 推荐部署方式

一体化 Windows 7 ISO 在审计模式部署至 `C:\HDHRProxy`；Python 固定在 `C:\Program Files\Python38`；FFmpeg 和 FFprobe 固定在 `C:\HDHRProxy`；任务计划使用 Windows 7 自带的 Task Scheduler 2.0。首次 OOBE 前不启动代理。节目单与频道设置使用现有统一进程，不额外创建重复 EPG 定时任务。

独立安装包默认采用以上目录和原始版本检查。构建包的制作电脑可运行 Python 来生成安装 ZIP，但**目标系统不需要添加 Python PATH 或安装 WMF**。

## 必须区分的验证状态

- **已验证：** 2026-12-28 用户确认 Windows 7 实机安装、直播及 EPG 导入通过。迁移快照本地回归共 184 项（183 通过、1 跳过）；此前托管 CI 覆盖 Python 3.8、PowerShell 语法与计划任务 COM 注册等。
- **未单独验收：** 表中每个精确版本组合、所有全新 SP1 环境、其他硬件及操作系统、后续定时导入和 Sysprep/WinPE 恢复。不要把本次成功推广为全部组合已通过。

## 依赖版本不兼容时：使用 CMD 提示辅助修复

1. 如果 EPG123、Python、FFmpeg/FFprobe、.NET 等版本不匹配或运行失败，先停止当前安装或更新操作，保留完整 CMD 错误提示、运行命令和实际已安装版本。不要直接跳过预检或强行导入。
2. 将已脱敏的 CMD 提示（截图或文本）、实际依赖版本与本仓库当前提交交给 AI 编程助手分析。要求它定位版本检查、路径、调用参数或第三方接口差异，并根据实际错误修改相应代码及测试，而不是盲目降级或更换版本。当前版本检查主要位于 `installer/install.ps1`、`project_python.cmd` 和 `win7_preflight.py`；EPG 导入问题还需检查 `epg/import_mce_v21.py`。
3. 修改前备份安装目录、配置、频道布局和 EPG 状态；修复后复测安装预检、播放、频道匹配和节目单导入。保留 WMC/EPG123 导入安全检查，不能只凭退出码判定成功；确认修复与回归测试通过后再部署。
4. 分享日志前删除真实 M3U/M3U8 订阅地址、访问令牌、用户名、密码以及私人配置。不要将原始日志或订阅文件提交到公开仓库。

官方参考：
- Python 3.8.10: https://www.python.org/downloads/release/python-3810/
- EPG123: https://github.com/garyan2/epg123/releases/tag/1.8.4.3
- FFmpeg 候选: https://github.com/GyanD/codexffmpeg/releases/tag/7.0.1

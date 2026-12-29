# Windows 7 + HDHRProxy 唯一版本基线

适用范围：Windows 7 专业版 SP1 x64、原生 Windows Media Center、HDHRProxyWMC-IPTV-Enhanced 的 `compat/windows-7` 分支。状态：源码及托管 CI 验证通过；Windows 7 实机尚未验收。

## 只需要使用下面这一套版本

| 组件 | 唯一部署要求 | 是否需要额外安装 |
| --- | --- | --- |
| Windows | **Windows 7 Professional SP1 x64**，UEFI/GPT | 原版安装 ISO |
| Windows Media Center | **Windows 7 内置版** | 不需要社区移植版本 |
| PowerShell | **Windows 自带的 2.0 即可**，最低 2.0 | **不安装 WMF 5.1、PowerShell 7** |
| Python | **CPython 3.8.10 x64** | 需要，固定安装到 `C:\Program Files\Python38`；不要求修改 PATH |
| .NET Framework | **4.8**（注册表 Release 至少 528040） | 需要，版本统一为 4.8 |
| EPG123 | **1.8.4.3 Client Only** | 需要，专用于 Windows Media Center 节目单导入 |
| FFmpeg / FFprobe | **7.0.1 Essentials x64，两者必须同一构建** | 需要。**目前只是候选版**，必须在真正的 Windows 7 上通过预检 |
| HDHomeRun / BDA 驱动 | 设备对应的 **Windows 7 x64 官方兼容驱动** | 需要；按具体设备型号选择，不编造统一驱动版本 |
| Word | **Word 2013 SP1**（仅查看折叠标题及打印频道单时） | 可选；生成 DOCX 不需要 Word |
| Windows AIK | **Windows 7 AIK（WinPE 3.0）** | 仅制作安装光盘的电脑需要 |
| UltraISO | 支持打开、保留 UEFI 光盘启动记录及刻录 DVD DL 的版本 | 仅制作安装光盘的电脑需要 |

**PowerShell 的结论只有一个：目标 Windows 7 最低 2.0，不需要 5.1。** 原独立安装器中不兼容 2.0 的 JSON、哈希和对象代码已改造，复杂配置由同一个 Python 3.8.10 处理。Windows 11 制盘电脑可以使用其自带 PowerShell 5.1；这不是目标 Windows 7 的依赖。

## 系统前置更新及手动入口

Python 3.8 在 Windows 7 SP1 上需要 KB2533623 或包含相同 API 的后续更新（例如 KB3063858），并确保 UCRT（KB2999226 或后续更新）及 SHA-2 签名支持已安装；不要求重复安装已经被取代的更新。安装 Python 后实际运行固定路径的 python.exe 验证。参见 https://docs.python.org/3.8/using/windows.html 。

所有日常批处理通过 project_python.cmd 在 Windows 7 上使用固定的 Python 3.8.10 安装路径，无需 PATH。日志监视采用 Python UTF-8 读取，不依赖 PowerShell 3.0 的 -Tail。安装器在任何退出路径清理暂存配置。

## 推荐部署方式

一体化 Windows 7 ISO 在审计模式部署至 `C:\HDHRProxy`；Python 固定在 `C:\Program Files\Python38`；FFmpeg 和 FFprobe 固定在 `C:\HDHRProxy`；任务计划使用 Windows 7 自带的 Task Scheduler 2.0。首次 OOBE 前不启动代理。节目单与频道设置使用现有统一进程，不额外创建重复 EPG 定时任务。

独立安装包同样采用以上版本及目录。构建包的制作电脑可运行 Python 来生成安装 ZIP，但**目标系统不需要添加 Python PATH 或安装 WMF**。

## 必须区分的验证状态

- **已在托管 CI 验证：** Python 3.8 源码编译和回归用例、PowerShell 语法、Windows 任务计划 COM 注册、共享源码一致性。
- **尚未在 Windows 7 实机验证：** Python 和 .NET 在全新 SP1 环境中的先决更新、FFmpeg 7.0.1 二进制启动及 H.264/MPEG-2/AC3 转码、EPG123 1.8.4.3 安装及 MXF 导入、HDHomeRun BDA/MCE 频道扫描和直播、Sysprep/WinPE 恢复。

如果某个固定版本不能在实机运行，**先停止部署并修复兼容性**，再统一修改这份基线和两个项目。不能随意换版本或只更新一份 README。

官方参考：
- Python 3.8.10: https://www.python.org/downloads/release/python-3810/
- EPG123: https://github.com/garyan2/epg123/releases/tag/1.8.4.3
- FFmpeg 候选: https://github.com/GyanD/codexffmpeg/releases/tag/7.0.1

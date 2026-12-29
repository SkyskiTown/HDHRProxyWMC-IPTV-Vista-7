Windows 7 + HDHRProxy 实机部署与兼容性说明

重要提示：如果出现版本兼容性问题（例如 EPG123），请将完整的 CMD 报错截图或文本及实际安装版本交给 AI，让 AI 根据报错进行代码改写。分享前请隐藏真实 M3U 地址及凭据等敏感信息。

实机验收: 2026-12-28，用户确认 Windows 7 安装、调谐器识别与电视信号检测、频道播放及 EPG123 节目单导入通过。已批准当前列表的自动导入，后续定时执行仍需查看日志。
版本说明: 以下是原始安装器的参考版本；实际部署曾调整依赖版本，最终具体版本未逐项记录。当前源码仍有版本检查，使用不同版本可能需要代码适配。
故障排查: 如果 EPG123、Python、FFmpeg/FFprobe 等版本报错，保留完整 CMD 提示和实际安装版本，脱敏后交给 AI 编程助手，定位对应源码和版本检查并修改代码、补充测试。不要盲目降级、跳过检查或强制导入。分享前删除真实 M3U 地址、令牌和密码；修复前备份，修复后实机复测。

参考版本与兼容要求:
目标系统: Windows 7 Professional SP1 x64, UEFI/GPT
Media Center: Windows 7 系统自带版本
PowerShell: 系统自带 2.0; 最低要求 2.0; 不安装 WMF 5.1
Python: 3.8.10 x64, C:\Program Files\Python38, 不需要修改 PATH
.NET Framework: 4.8, Release >= 528040
EPG123: 1.8.4.3 Client Only（原检查值）
FFmpeg/FFprobe: 7.0.1 Essentials x64, 同一构建, 其他构建须通过实机预检
HDHomeRun/BDA: 使用适用于具体型号的 Windows 7 x64 驱动
Word: 2013 SP1, 仅查看折叠分类和打印时可选
Windows AIK: Windows 7 AIK (WinPE 3.0), 仅制盘电脑
UltraISO: 支持 UEFI 光盘启动记录和 DVD DL 刻录, 仅制盘电脑

HDHRProxy 自动安装在 C:\HDHRProxy, Python 在 C:\Program Files\Python38。
使用 Windows 7 原生 Task Scheduler 2.0, 不创建重复的 EPG 任务。
配置、EPG 和 MXF 使用同一项目代码, 不使用第二份代理实现。

完整版详见 docs/WIN7_VERSION_BASELINE.md。

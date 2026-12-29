Windows 7 + HDHRProxy 统一版本基线

目标系统: Windows 7 Professional SP1 x64, UEFI/GPT
Media Center: Windows 7 系统自带版本
PowerShell: 系统自带 2.0; 最低要求 2.0; 不安装 WMF 5.1
Python: 3.8.10 x64, C:\Program Files\Python38, 不需要修改 PATH
.NET Framework: 4.8, Release >= 528040
EPG123: 1.8.4.3 Client Only
FFmpeg/FFprobe: 7.0.1 Essentials x64, 同一构建, Windows 7 兼容候选版
HDHomeRun/BDA: 使用适用于具体型号的 Windows 7 x64 驱动
Word: 2013 SP1, 仅查看折叠分类和打印时可选
Windows AIK: Windows 7 AIK (WinPE 3.0), 仅制盘电脑
UltraISO: 支持 UEFI 光盘启动记录和 DVD DL 刻录, 仅制盘电脑

注意: 以上版本为统一部署目标, 不代表所有组件已通过 Windows 7 实机验收。
HDHRProxy 自动安装在 C:\HDHRProxy, Python 在 C:\Program Files\Python38。
使用 Windows 7 原生 Task Scheduler 2.0, 不创建重复的 EPG 任务。
配置、EPG 和 MXF 使用同一项目代码, 不使用第二份代理实现。
若固定版本在实机不能运行, 先停止安装并统一修复版本基线。

完整版详见 docs/WIN7_VERSION_BASELINE.md。

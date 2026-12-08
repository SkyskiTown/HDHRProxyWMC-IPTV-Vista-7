# 旧版 Windows 代码兼容性测试

本测试使用 Windows Server 2022 托管运行器上的官方 CPython 嵌入式发行版，覆盖以下版本的 32 位和 64 位解释器。

| 目标系统 | 代码测试解释器 |
| --- | --- |
| Windows Vista SP2 | Python 3.6.8 |
| Windows 7 SP1 | Python 3.8.10 |
| Windows 8 | Python 3.8.10 |
| Windows 8.1 | Python 3.12.10 |

检查准确的解释器版本和位数、源码编译、完整单元/模拟回归测试及代理和 EPG 对齐工具的命令行入口。

这些是解释器级测试，不是旧版 Windows 虚拟机或实体机器测试。不能证明 FFmpeg 二进制、系统 DLL、TLS/证书、HDHomeRun/BDA、WMC 识别与播放、EPG 导入或录制在旧系统上正常。所有解释器版本均为兼容性验证用途，不是安全更新建议。

Vista 和 Windows 7/8 的系统更新、运行库及 FFmpeg 需另行选择并验证。Windows 8/8.1 的 WMC 需要带 Media Center 的相应版本。

结果见 GitHub Actions 的 Legacy Windows Python compatibility 工作流。未完成前不得标记为通过。

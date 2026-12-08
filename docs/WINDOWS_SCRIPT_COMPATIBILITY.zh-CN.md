# Windows 脚本兼容性检查

- PowerShell: 六个上游脚本在 Windows PowerShell 5.1 中执行语法解析，不执行真实注册表或网络修改；目标尽量使用 PowerShell 2.0 语法，但未在 2.0/3.0/4.0 引擎实测。
- CMD: 在 Windows Server 2022 的 cmd.exe 中，以临时模拟项目及 Python 3.6.8 测试两个 BAT 的配置缺失处理、参数传递、含空格路径和退出码。Vista 启动脚本不再内置直播源。
- C#: 使用 .NET Framework 4.x 编译器的 C# 3 语言模式编译 Vista 辅助程序，并测试正确及错误 XML。此项不是 .NET 2.0/3.5 CLR 或 Vista ehepg 实测。
- WinNAT: repair_hdhr_port.ps1 只适用于具备 WinNAT 的较新 Windows；旧系统直接退出，不应执行端口修改。
- 注册表、BDA 调谐器缓存、Nuitka 实际打包、旧版 cmd.exe、PowerShell 2/3/4、WMC 导入和 FFmpeg 二进制仍需独立验证。上游注册表脚本带有固定示例调谐器标识，不应未经核对直接执行。

测试工作流：Windows script compatibility。测试未完成前不标为通过。

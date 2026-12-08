# 真实媒体与打包兼容性验证

在 Windows Server 2022 中使用实际 FFmpeg/FFprobe 3.4 x86、4.2.1 x86、4.4.1 x64、6.1 x64 进行本地合成视频测试，验证探测、真实调谐命令、MPEG-2/AC3 MPEG-TS 输出。下载来源为 ffbinaries 的指定版本归档；这些版本仅用于兼容性测试，并不代表已确认支持任何旧 Windows 或适合生产环境。打印下载文件 SHA256，但旧归档未提供上游校验值。

使用 Python 3.6.8 x86、3.8.10 x64 实际尝试 Nuitka 4.3.5 单文件构建、EXE 命令行启动和 ZIP 打包；仅在测试工作流内运行，不发布 Release。打包程序不再复制本地 playlists 目录，测试验证只包含示例配置和说明文件。

此阶段不测试真实旧 Windows 内核、旧 PowerShell 引擎、WMC、BDA、GPU、TLS 或真实电视源。待运行结果返回后再确认测试是否通过。

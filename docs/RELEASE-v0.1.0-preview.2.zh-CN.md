# v0.1.0-preview.2（个人自用测试版）

本版本为原作者项目的个人 Fork，不是原作者的官方发布版本，仅供自用测试。不提供技术支持，不回复 Issues。

## 下载

- HDHRProxyWMC-IPTV-Windows-x86.zip：Python 3.6.8 x86 编译，优先用于 Vista SP2 / Windows 7 / 8 / 8.1 的 32 位环境测试。
- HDHRProxyWMC-IPTV-Windows-Vista-x64.zip：Python 3.6.8 x64 原生 64 位编译，优先用于 Vista SP2 x64 测试，不依赖 WOW64 运行代理本体。
- HDHRProxyWMC-IPTV-Windows-x64.zip：Python 3.8.10 x64 编译，用于 Windows 7 SP1 / 8 / 8.1 的 64 位环境测试。
- Source code：完整源代码及 EPG 对齐工具。

以上为兼容性测试目标，不是旧系统运行保证。x86 版本也可在支持 WOW64 的 64 位系统上尝试。压缩包不包含 FFmpeg、FFprobe、IPTV 播放列表或 EPG 数据。

## 使用

解压后编辑 config.json，自行准备合法授权的 M3U 和兼容系统的 FFmpeg/FFprobe；填写本地路径，再在 CMD 中运行：

```cmd
HDHRProxyWMC-IPTV.exe --config config.json
```

Vista 可按需添加 --vista。EPG 对齐工具见源代码 epg/align_m3u.py。不要直接运行未经核对的注册表修改脚本。

## 本次更新

补齐 Vista 原生 64 位安装包；纳入通用频道目录完整性校验源码。保留上一测试版供回退。

## 已验证

- Python 3.6.8 / 3.8.10 / 3.12.10 x86、x64 的代码回归测试。
- Windows Server 2022、Ubuntu 22.04 核心回归。
- Windows PowerShell 5.1 语法检查、CMD 启动测试、C# 3 语言模式编译和 XML 验证。
- FFmpeg/FFprobe 3.4 x86、4.2.1 x86、4.4.1 x64、6.1 x64 的本地真实转码。
- Nuitka 的 EXE 编译、PE 架构核验、启动及 ZIP 内容检查（含新增 Vista x64 构建，发布以全部构建通过为前提）。

以上旧版本解释器和媒体程序在现代 Windows 托管运行器上测试，尚未进行 Vista、7、8、8.1 实机验证。原作者尚未提供明确许可证，公开 Fork 不构成额外的再分发授权。旧操作系统及旧软件有安全风险，请勿暴露服务端口至互联网。

测试记录：[Python](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/actions/runs/47989287436)、[脚本](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/actions/runs/47988199810)、[真实媒体和打包](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/actions/runs/47989287485)。

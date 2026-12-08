# HDHRProxyWMC-IPTV-Vista-7（个人自用版）

> 本项目仅供个人自用，不提供技术支持，不回复 Issues，也不保证持续更新。
>
> 本仓库是 [jns630/HDHRProxyWMC-IPTV-Vista-7](https://github.com/jns630/HDHRProxyWMC-IPTV-Vista-7) 的个人 Fork，并非原作者的官方发布版本。

## 下载与安装

[前往 Releases 下载 Python 源码部署包](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/releases)。

不再提供编译成 EXE 的代理程序。四种系统及 x86/x64 共用同一个源码包，根据系统和位数安装 Python。

| 系统 | 建议测试的 Python |
| --- | --- |
| Vista SP2 x86/x64 | 3.6.8 |
| Windows 7 SP1 x86/x64 | 3.8.10 |
| Windows 8 x86/x64 | 3.8.10 |
| Windows 8.1 x86/x64 | 3.8.10 或 3.12.10 |

以上是测试目标，不是旧系统实机兼容保证。自行安装与系统兼容的 FFmpeg/FFprobe。

1. 解压到独立目录，运行 install.cmd 初始化配置及播放列表目录，不覆盖已有 config.json，不修改系统注册表或安装服务。
2. 将自己的合法 M3U 文件放入 playlists，编辑 config.json，填写播放列表、设备标识及 FFmpeg/FFprobe 路径。
3. Vista 运行 run_proxy_vista_py36.bat；Windows 7/8/8.1 可在 CMD 中执行：

```cmd
python main.py --config config.json
```

可设置 HDHR_PYTHON 指定批处理所用解释器。run_proxy_wmc.bat 启用 WMC 指南映射参数，请先备份 WMC 数据。Vista 可添加 --vista 强制 Vista 模式。

## EPG 与频道对齐

```cmd
python epg/align_m3u.py input.m3u guide.xml aligned.m3u
python main.py --m3u-file aligned.m3u --xmltv-file guide.xml --write-auto-match-mxf
```

优先保留有效 tvg-id，否则按名称唯一匹配。不修改原文件、频道编号、排序或直播地址。支持普通及 gzip XMLTV，--strict 要求全部匹配。无私人来源或匹配规则。

## 兼容性与安全

- Vista EPG 导入依赖原有 C# 辅助程序 HDHRProxyWMC-VistaGuideImport.exe；它不是编译的代理程序。保留辅助程序及源码，避免破坏 Vista 导入功能。
- 旧系统的 WMC 播放、录制、注册表、BDA 和 EPG 导入仍需实机验证。不要未经核对直接执行注册表脚本。
- 不要将调谐器端口暴露至互联网，不要提交实际配置、日志、订阅地址和生成的节目单。
- 原作者尚未提供明确许可证；公开 Fork 不构成额外再分发授权。

## 测试记录

[Python](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/actions/runs/47993135931)；[Windows 脚本](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/actions/runs/47988199810)；[真实 FFmpeg](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/actions/runs/47989287485)。均在现代托管运行器执行；历史代理 EXE 构建不再用于发布。

不包含私密版的个人 EPG 自动下载、导入调度及统一任务。详细 WMC 功能见[原作者说明](https://github.com/jns630/HDHRProxyWMC-IPTV-Vista-7#readme)。

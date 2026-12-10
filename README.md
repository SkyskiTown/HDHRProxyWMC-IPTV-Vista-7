# HDHRProxyWMC-IPTV-Vista-7（个人自用版）

> 本项目仅供个人自用，不提供技术支持，不回复 Issues，也不保证持续更新。
>
> 本仓库是 [jns630/HDHRProxyWMC-IPTV-Vista-7](https://github.com/jns630/HDHRProxyWMC-IPTV-Vista-7) 的个人 Fork，并非原作者的官方发布版本。

## 当前分支：experimental/akra3523-integration（实验集成 / 待测试）

> 此分支不是正式发行版，也不是日常部署推荐版本。不要将其作为 main 的直接替代品。

基于 main 合并 [akra3523 的 Fork](https://github.com/akra3523/HDHRProxyWMC-IPTV-Vista-7)，保留双方提交历史，用于评估以下实验性改进：

- Tvheadend 和 HTTP 流 Basic/Digest challenge 鉴权。
- DVB-T 调谐及原始 MPEG-TS 透传、启动时 TS 探测。
- DSM-CC/MHEG-5 数据处理及 DVB EIT 实时注入。
- 保留 main 的频道稳定布局、EPG123 无调谐器处理、XMLTV 鉴权、旧 FFmpeg 参数适配和启动脚本。

默认仍为 ATSC，raw_ts_passthrough、probe_ts_on_startup、dvb_eit_enabled 均为 false。新增功能需要按需开启。详细来源、限制和合并基线见 [实验集成说明](docs/EXPERIMENTAL-AKRA3523.zh-CN.md)。未确认独立再分发许可，因此仅保留 GitHub Fork 内的实验合并，不另行发布 Release、源码部署包或代理 EXE。

## 分支选择

| 分支 | 用途 | 建议 |
| --- | --- | --- |
| [main](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/tree/main) | 主分支：日常部署、兼容性改进、Python 源码预览版发布 | 优先选择；旧系统仍需实机验证 |
| [sanitized-migration](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/tree/sanitized-migration) | 历史脱敏迁移：早期核心增强及通用 EPG 工具的迁移基线 | 仅用于回溯、比较和审查，不建议新部署 |
| [experimental/akra3523-integration](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/tree/experimental/akra3523-integration) | 实验集成：Tvheadend、DVB-T、原始 TS、DSM-CC/MHEG-5、EIT | 待实机测试；不要替换日常使用环境 |

## 实验环境准备与启动

此分支没有独立发行版。仅在已获相应授权且需要审查或测试时，在独立测试环境中使用本分支代码；仓库 Releases 中的 Python 源码部署包属于 main，并不包含本实验合并内容。不要覆盖现有目录、配置或节目单。

以下为继承自 main 的解释器测试目标，不代表实验分支已通过旧系统实机验证。

| 系统 | 建议测试的 Python |
| --- | --- |
| Vista SP2 x86/x64 | 3.6.8 |
| Windows 7 SP1 x86/x64 | 3.8.10 |
| Windows 8 x86/x64 | 3.8.10 |
| Windows 8.1 x86/x64 | 3.8.10 或 3.12.10 |

以上是测试目标，不是旧系统实机兼容保证。自行安装与系统兼容的 FFmpeg/FFprobe。

1. 在独立测试目录准备本分支代码，运行 install.cmd 初始化配置及播放列表目录，不覆盖已有 config.json，不修改系统注册表或安装服务。
2. 将自己的合法 M3U 文件放入 playlists，编辑 config.json，填写播放列表、设备标识及 FFmpeg/FFprobe 路径。
3. 配置完成后，直接双击 start.bat 启动代理，不需要手动输入命令。Vista 如果默认 Python 不是 3.6，请双击 run_proxy_vista_py36.bat。

可设置 HDHR_PYTHON 指定批处理所用解释器。普通启动不会主动执行 WMC 指南映射；如需此功能，再使用 run_proxy_wmc.bat，并先备份 WMC 数据。

## DVB-T 实验配置

在独立的 config.json 中，根据测试目标将 tuner_type 设为 dvbt，并按需将 raw_ts_passthrough、probe_ts_on_startup、dvb_eit_enabled 设为 true。建议逐项开启并记录结果，不要在日常 ATSC 配置中直接启用这些功能。使用自己有权使用的 IPTV 及 XMLTV 数据；不要上传凭据。HTTP Basic 不提供传输加密，优先使用 HTTPS。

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

## 测试范围与状态

本分支有独立的 [Experimental akra3523 legacy regression](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/actions/workflows/experimental-akra3523.yml) 工作流，在现代 Windows 托管运行器上覆盖 Python 3.6.8、3.8.10、3.12.10 的 x86/x64 编译及回归测试。真实 Vista/7/8/8.1 + WMC、Tvheadend、DVB-T、MHEG-5 和 EIT 仍待实机验收。以下链接是 main 的历史测试记录，不是本实验分支的验收结论。

[Python](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/actions/runs/47993135931)；[Windows 脚本](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/actions/runs/47988199810)；[真实 FFmpeg](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/actions/runs/47989287485)。均在现代托管运行器执行；历史代理 EXE 构建不再用于发布。

不包含私密版的个人 EPG 自动下载、导入调度及统一任务。详细 WMC 功能见[原作者说明](https://github.com/jns630/HDHRProxyWMC-IPTV-Vista-7#readme)。

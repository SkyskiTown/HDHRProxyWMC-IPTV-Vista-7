# HDHRProxyWMC-IPTV-Vista-7（个人自用版）

> 本项目仅供个人自用，不提供技术支持，不回复 Issues，也不保证持续更新。
>
> 本仓库是 [jns630/HDHRProxyWMC-IPTV-Vista-7](https://github.com/jns630/HDHRProxyWMC-IPTV-Vista-7) 的个人 Fork，并非原作者的官方发布版本。

## 当前分支：main（主分支 / 源码预览版）

这是本 Fork 的默认分支，也是日常使用和源码预览版的发布基线。通过虚拟 HDHomeRun 调谐器将 IPTV 接入 Windows Media Center（WMC），保留稳定频道编号、频道目录生成、M3U/XMLTV 对齐等功能，并在脱敏迁移基线上增加旧系统解释器及启动脚本适配、EPG123 无调谐器处理、XMLTV Basic/Digest challenge 鉴权和 FFmpeg 参数兼容性改进。Digest 服务端 challenge 尚未实测，真实 WMC 环境也仍需验收。此分支不包含 akra3523 的大范围实验性 DVB-T/TS/MHEG-5/EIT 合并。

本分支是相对稳定的日常使用选择，并不意味着已经正式稳定发布。目前公开发行版仍为预览版，最新为 [v0.1.0-preview.4](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/releases/tag/v0.1.0-preview.4)。

## 分支选择

| 分支 | 用途 | 建议 |
| --- | --- | --- |
| [main](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/tree/main) | 主分支：日常部署、兼容性改进、Python 源码预览版发布 | 优先选择；旧系统仍需实机验证 |
| [sanitized-migration](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/tree/sanitized-migration) | 历史脱敏迁移：早期核心增强及通用 EPG 工具的迁移基线 | 仅用于回溯、比较和审查，不建议新部署 |
| [experimental/akra3523-integration](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/tree/experimental/akra3523-integration) | 实验集成：Tvheadend、DVB-T、原始 TS、DSM-CC/MHEG-5、EIT | 待实机测试；不要替换日常使用环境 |

## 项目来源、贡献者与成果归属

本 Fork 感谢原作者及其他 Fork 维护者的贡献。以下区分通过上游继承的代码、本 Fork 独立适配的改进，以及未合并的实验功能。

### jns630（原作者）

- 原始项目：[jns630/HDHRProxyWMC-IPTV-Vista-7](https://github.com/jns630/HDHRProxyWMC-IPTV-Vista-7)。
- 本 Fork 基于上游 [3806efd（build-3806efd）](https://github.com/jns630/HDHRProxyWMC-IPTV-Vista-7/commit/3806efd6e843d3ec9a738c1115e2f4114e1a9d2f)，该提交包含 1.4.0 之后的上游改进，并已合并 DestoryG 的 PR #6。
- 继承原有虚拟 HDHomeRun 调谐器、IPTV 接入 WMC、FFmpeg 转码、XMLTV/MXF 节目单、Vista 指南导入及上游基础 DVB-T 支持（默认仍为 ATSC）。

### DestoryG（上游合并及后续参考适配）

- 项目：[DestoryG/HDHRProxyWMC-IPTV-Vista-7](https://github.com/DestoryG/HDHRProxyWMC-IPTV-Vista-7)。
- 通过上游 [PR #6](https://github.com/jns630/HDHRProxyWMC-IPTV-Vista-7/pull/6) 继承 GPU 硬件加速与可选硬件解码、H.264 直拷探测及失败后转码回退、中文频道名及 XMLTV 匹配改进、EPG123 的 UTF-8 BOM MXF 兼容性、过期 EPG 导入保护、未匹配 EPG 频道保留选项等成果。原 PR 还包括 Nuitka 构建流程；本 Fork 后续已移除代理 EXE 发布流程，改为 Python 源码部署。
- 另参考 [2728809](https://github.com/DestoryG/HDHRProxyWMC-IPTV-Vista-7/commit/272880918ef1408de107c260bbb5a91f808b7d13)，独立适配 EPG123 无调谐器时停止导入回退和索引重建，并提示先完成 WMC 电视设置；不影响其他正常导入和错误回退路径。

### akra3523（部分功能参考适配）

- 项目：[akra3523/HDHRProxyWMC-IPTV-Vista-7](https://github.com/akra3523/HDHRProxyWMC-IPTV-Vista-7)。
- 参考 [638e258](https://github.com/akra3523/HDHRProxyWMC-IPTV-Vista-7/commit/638e2588e5a0991b73370955bc2d6263912d196c) 和 [bbe164b](https://github.com/akra3523/HDHRProxyWMC-IPTV-Vista-7/commit/bbe164bfb7cce60555ea9f2a2fd4f99d8de59db5)，main 按需求独立实现 XMLTV HTTP Basic/Digest challenge 鉴权、尊重系统代理及常规 URL 日志脱敏，保留无鉴权加载方式。Basic challenge/gzip 有本地测试，Digest 服务端 challenge 尚未实测。
- 对方新增的 DVB-T 原始 MPEG-TS 透传、启动时 TS 探测、DSM-CC/MHEG-5、EIT 实时注入及扩展的 HTTP 流鉴权等代码合并仅位于 [experimental/akra3523-integration](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/tree/experimental/akra3523-integration)，尚未合入 main。此处不指上游原有的基础 DVB-T 支持。

### SkyskiTown（本 Fork）

- 从 sanitized-migration 合并脱敏后的核心代理增强、ATSC 调谐修复、稳定频道编号、频道目录生成和通用 M3U/XMLTV 离线对齐工具；见 [迁移合并提交](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/commit/f1ab8fdc62169b9ebd88f0581c01b860e4aa8444)。
- 增加旧版 Python/FFmpeg 参数兼容性改进、Windows 脚本测试、一键初始化和启动、频道目录校验及 Python 源码部署流程。
- 对 DestoryG、akra3523 后续成果进行上述独立适配；见 [适配提交 ad99c4a](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/commit/ad99c4ac2c60b82f802a90b04ee6384a2eb49a7e)。

另审查了 eden-chen3 的 Fork，当时未发现需要合入的独有提交，因此不列为本 Fork 新增成果来源。完整审查记录见 [第三方 Fork 审查](docs/FORK_REVIEW.zh-CN.md)。

以上归属以 main 当前源码及其 Git 历史为准。上游及第三方项目未提供明确再分发许可证，列出贡献者不等于获得额外授权。v0.1.0-preview.4 发布基线早于 ad99c4a，现有发行包不应被视为已经包含该提交的两项后续适配。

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
3. 配置完成后，直接双击 start.bat 启动代理，不需要手动输入命令。Vista 如果默认 Python 不是 3.6，请双击 run_proxy_vista_py36.bat。

可设置 HDHR_PYTHON 指定批处理所用解释器。普通启动不会主动执行 WMC 指南映射；如需此功能，再使用 run_proxy_wmc.bat，并先备份 WMC 数据。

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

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
| [experimental/epg-automation](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/tree/experimental/epg-automation) | EPG 来源、1959 条映射、多源下载、自动导入与调度 | 迁移实验版；Python 3.6.8/3.8.10 回移兼容目标，待验收 |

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

## 安全与兼容性（2026-12-24 审计候选）

- 监听地址默认面向局域网。请只在可信局域网部署，勿将代理端口直接映射至公网。
- Vista HLS 中继默认验证 HTTPS 证书；建议修复系统信任根证书。旧系统确实无法建立可信连接且自行承担风险时，可显式设置 `"vista_insecure_tls": true`（仅 Vista 模式生效）。不要用于不可信网络。
- HTTP 播放路径现在按指定编码器及直拷策略处理输入；不再因为 URL 的 .ts 后缀而默认绕过转码。
- 自动导入需要有效且与当前频道匹配的 XMLTV 节目时段。空/错误节目单不自动导入。
- 审计报告见 [2026-12-24 代码质量及 Fork 审计](docs/CODE_AUDIT_2026-12-24.zh-CN.md)。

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
2. 将自己的合法 M3U 文件放入 playlists，编辑 config.json，填写播放列表、设备标识及 FFmpeg/FFprobe 路径；如需节目单，按下文配置 XMLTV 来源。
3. 配置完成后，直接双击 start.bat 启动代理，不需要手动输入命令。Vista 如果默认 Python 不是 3.6，请双击 run_proxy_vista_py36.bat。

可设置 HDHR_PYTHON 指定批处理所用解释器。普通启动不会主动执行 WMC 指南映射；如需此功能，再使用 run_proxy_wmc.bat，并先备份 WMC 数据。

## EPG 节目单配置、频道对齐与导入

### EPG 来源与完整自动化迁移

公开仓库另提供 [EPG 节目单来源、1959 条映射及自动化说明](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/blob/experimental/epg-automation/epg/README.md)，其中包括 EPG.PW 地区节目单、其他 XMLTV 补充来源、频道匹配与备用规则、时区处理、多源下载、MXF 校验、EPG123 导入保护和定时调度。这些是 EPG 数据及其处理方式，不是 IPTV 直播来源。原始 IPTV 播放列表、直播流地址、订阅、账户与实际配置不公开。

上述固定映射和自动化源码位于 [experimental/epg-automation](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/tree/experimental/epg-automation)，已针对 Python 3.6.8/3.8.10 回移，并增加 Vista 原生节目单导入路径；未合入本分支、未发布独立 Release，也未完成旧 Windows/WMC 实机验收。Vista 可按时段自动下载，但原生数据库导入仍须人工确认。固定映射只适用于匹配的频道号与名称，普通自定义 IPTV 列表仍建议使用本分支的通用对齐工具。

### 1. 准备 XMLTV 节目单

EPG 节目单与 IPTV 播放列表是两种独立的数据：M3U/M3U8 提供频道及直播地址，XMLTV 提供频道标识、节目名称和播出时间。用户自行准备有权使用的 XMLTV 数据（普通 XML 或 gzip 压缩 XML）。本分支可按需要使用上方公开的 EPG 地址及匹配资料；不提供私人 IPTV 播放列表或订阅。

编辑项目目录的 config.json，只修改以下相关字段，保留原有其他设置。以下是配置片段，不是完整的 config.json；example.com 为示例域名，不是可用节目单来源。

在线 XMLTV（启动时从指定 URL 读取）：

```json
{
  "m3u_file": "playlists/channels.m3u",
  "xmltv_url": "https://example.com/guide.xml.gz",
  "xmltv_file": null,
  "include_unmatched_channels": true
}
```

本地 XMLTV（将 guide.xml 或 guide.xml.gz 放在项目目录）：

```json
{
  "m3u_file": "playlists/channels.m3u",
  "xmltv_url": null,
  "xmltv_file": "guide.xml",
  "include_unmatched_channels": true
}
```

xmltv_file 虽未列在默认 config.example.json 中，但程序支持该字段。若同时填写 xmltv_url 和 xmltv_file，优先读取在线来源，并不会在在线读取失败时自动切换到本地。两者均为 null 时不加载 XMLTV。不要将实际订阅、凭据或 config.json 提交到仓库。

当前分支支持 XMLTV HTTP Basic/Digest challenge 鉴权。若服务需要账号，可在本地配置使用类似 https://USERNAME:PASSWORD@example.com/guide.xml 的占位格式（实际凭据不得公开，特殊字符应进行 URL 编码）。优先使用 HTTPS；Basic challenge/gzip 有本地测试，Digest 服务端 challenge 尚未实测。该鉴权改进位于 ad99c4a 及后续源码，早于它发布的 preview.4 不包含该改进。

### 2. 频道匹配与输出

M3U 中的 tvg-id 应与 XMLTV 的 channel id 对应，节目记录的 channel 属性也应使用同一标识。可先使用通用离线对齐工具：

```cmd
python epg/align_m3u.py playlists/channels.m3u guide.xml playlists/aligned.m3u
```

优先保留有效 tvg-id，否则按名称唯一匹配。添加 --strict 可要求全部匹配；不会改写原文件、频道编号、排序或直播地址，也不会覆盖已存在的输出文件。确认输出无误后，将 config.json 的 m3u_file 改为 playlists/aligned.m3u。使用压缩节目单时将命令中的 guide.xml 替换为实际文件名。

| config.json 字段 | 说明 |
| --- | --- |
| xmltv_url / xmltv_file | 在线地址 / 本地文件，选其一 |
| include_unmatched_channels | true 时在自动匹配 MXF 中保留无节目单匹配的频道；false 时不加入这些未匹配频道 |
| guide_only_lineup | true 时只向 WMC 提供已匹配节目单的频道；通常保持 false，以免隐藏其他频道 |
| write_mxf / mxf_file | 生成普通 MXF；默认文件名 guide.mxf |
| write_auto_match_mxf / auto_match_mxf_file | 生成频道匹配 MXF；默认文件名 HDHRProxyWMC_AutoMatch.generated.mxf；加载 XMLTV 后程序本身也会尝试生成自动匹配 MXF |
| import_mxf / import_auto_match_mxf | 导入普通 MXF / 自动匹配 MXF，默认均为 false |
| map_guide_wmc | 配合 import_auto_match_mxf 使用；非 Vista 模式下尝试 EPG123 自动映射 |
| force_vista_mode | true 时启用 Vista 专用处理；命令行也可使用 --vista |

仅生成节目单、不主动导入时，将 import_mxf、import_auto_match_mxf、map_guide_wmc 保持为 false，然后执行：

```cmd
python main.py --config config.json --write-auto-match-mxf
```

该命令会启动代理，并非仅生成文件后自动退出。检查生成的 MXF 和频道对应关系。

### 3. 首次配置 WMC 并导入节目单

先以普通模式启动代理（不要启用自动导入），在实际运行 WMC 的电脑上完成电视信号设置、调谐器识别及频道扫描。确认频道可以播放，并备份 WMC 数据。导入操作针对运行导入命令的本机 WMC 数据库，不会自动写入另一台电脑；若代理与 WMC 分开部署，应在 WMC 电脑上通过适用的工具导入匹配的节目单。按需使用管理员权限。

**Windows 7 / 8 / 8.1（已安装 WMC）**

安装适合该系统的 EPG123 客户端（可参考 [EPG123 官方网站](https://epg123.garyan2.net/)）。程序会在 Program Files 或 Program Files (x86) 下的 epg123 目录查找 epg123Client.exe。如果 EPG123 不可用，可尝试 WMC 自带 loadmxf.exe 导入，但不保证自动映射成功。

```cmd
python main.py --config config.json --map-guide-wmc
```

也可双击 run_proxy_wmc.bat（指定解释器时使用 HDHR_PYTHON）。若代理已在同一目录运行，先停止原实例，避免端口冲突。--map-guide-wmc 会启用自动匹配 MXF 导入并尝试 EPG123 映射。若 EPG123 提示未配置调谐器，当前源码会停止回退导入和索引重建，应先完成 WMC 电视设置；该保护不包含在较早的 preview.4 发行包中。

**Windows Vista（含 TV Pack 与未安装 TV Pack 的系统）**

Vista 不使用上述 EPG123 自动映射路径。采用适合 Vista 的 Python 3.6 环境并明确启用 Vista 模式：

```cmd
python main.py --config config.json --vista --import-auto-match-mxf
```

程序优先尝试 Vista TV Pack 的 loadmxf.exe；如果找不到该工具，则尝试生成并导入旧版 Vista 的 ehepg 指南 XML（依赖原有 Vista 指南导入辅助程序）。应检查日志及实际频道对应关系，不能保证两种 Vista 环境均已实机验收。

### 4. 节目单更新与注意事项

更换本地 XMLTV 文件或等待远程源更新后，重新执行对应导入步骤。普通模式启动仅加载节目单及生成相应输出，不会在默认导入选项关闭时主动写入 WMC。本分支未合入完整 EPG 自动更新及导入调度；相关迁移代码见上述 EPG 实验分支。XMLTV 地址配置本身不等于定时更新。程序会拒绝导入已全部过期的匹配节目单，以保护已有 WMC 指南。若频道无节目单，检查 tvg-id、XMLTV 标识、频道扫描结果及日志。

## 兼容性与安全

- Vista EPG 导入依赖原有 C# 辅助程序 HDHRProxyWMC-VistaGuideImport.exe；它不是编译的代理程序。保留辅助程序及源码，避免破坏 Vista 导入功能。
- 旧系统的 WMC 播放、录制、注册表、BDA 和 EPG 导入仍需实机验证。不要未经核对直接执行注册表脚本。
- 不要将调谐器端口暴露至互联网，不要提交实际配置、日志、订阅地址和生成的节目单。
- 原作者尚未提供明确许可证；公开 Fork 不构成额外再分发授权。

## 测试记录

[Python](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/actions/runs/47993135931)；[Windows 脚本](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/actions/runs/47988199810)；[真实 FFmpeg](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/actions/runs/47989287485)。均在现代托管运行器执行；历史代理 EXE 构建不再用于发布。

本分支不包含完整 EPG 自动下载、导入调度及统一任务；相关公开迁移见 EPG 实验分支。详细 WMC 功能见[原作者说明](https://github.com/jns630/HDHRProxyWMC-IPTV-Vista-7#readme)。


## 12 月 17 日 Fork 整合候选（审计分支）

详见 [整合与测试记录](docs/FORK_INTEGRATION_2026-12-17.zh-CN.md)。
项目原有 ATSC / MPEG-2 / AC3 / Vista 兼容路径默认不变。

- 多列表：保留旧 `m3u_file` / `m3u_url`（URL 优先），可另外配置 `m3u_files`、`m3u_urls` 两个字符串数组；任何来源下载失败时停止启动，不静默丢频道。列表顺序为旧来源、额外本地文件、额外 URL。
- `atsc_expand_rf: true`：当超过 736 频道时新增 RF 60–69、2–13；只在标准 14–59 RF 计划下适用。既有 V1 布局不会重新编号；V2 扩展布局会持久保留。旧 WMC 实际扫描这些频段仍需验收。
- `jiotv_hls_rewrite: true`：仅为明确使用兼容 JioTV-Go 接口的部署打开；将精确的 `/live/mpd/<id>` 路径转换到 HLS，保留 query。普通 DASH 不改动。
- `raw_ts_passthrough`、`probe_ts_on_startup`、`dvb_eit_enabled` 默认 false。DVB-T / Tvheadend 实验设置见 [AKRA 集成说明](docs/EXPERIMENTAL-AKRA3523.zh-CN.md)。
- [固定 1959 频道 EPG 自动化](epg/README.md) 已迁入候选源码。单独运行时按原有首次审核及录制安全要求；非固定频道列表不要使用该固定映射。Vista 不开放无人看守数据库导入。通用源码 ZIP 仍不包含固定数据及自动更新套件，使用本审计分支完整源码运行固定映射功能。

候选尚未合入 main；不发布 EXE 或正式 Release。升级前备份本地 config、频道布局和 WMC 数据库。

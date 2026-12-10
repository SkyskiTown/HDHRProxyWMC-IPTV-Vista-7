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
| [experimental/epg-automation](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/tree/experimental/epg-automation) | EPG 来源、1959 条映射、多源下载、自动导入与调度 | 迁移实验版；Python 3.6.8/3.8.10 回移兼容目标，待验收 |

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
2. 将自己的合法 M3U 文件放入 playlists，编辑 config.json，填写播放列表、设备标识及 FFmpeg/FFprobe 路径；如需节目单，按下文配置 XMLTV 来源。
3. 配置完成后，直接双击 start.bat 启动代理，不需要手动输入命令。Vista 如果默认 Python 不是 3.6，请双击 run_proxy_vista_py36.bat。

可设置 HDHR_PYTHON 指定批处理所用解释器。普通启动不会主动执行 WMC 指南映射；如需此功能，再使用 run_proxy_wmc.bat，并先备份 WMC 数据。

## DVB-T 实验配置

在独立的 config.json 中，根据测试目标将 tuner_type 设为 dvbt，并按需将 raw_ts_passthrough、probe_ts_on_startup、dvb_eit_enabled 设为 true。建议逐项开启并记录结果，不要在日常 ATSC 配置中直接启用这些功能。使用自己有权使用的 IPTV 及 XMLTV 数据；不要上传凭据。HTTP Basic 不提供传输加密，优先使用 HTTPS。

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

当前分支支持 XMLTV HTTP Basic/Digest challenge 鉴权。若服务需要账号，可在本地配置使用类似 https://USERNAME:PASSWORD@example.com/guide.xml 的占位格式（实际凭据不得公开，特殊字符应进行 URL 编码）。优先使用 HTTPS；Basic challenge/gzip 有本地测试，Digest 服务端 challenge 尚未实测。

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

也可双击 run_proxy_wmc.bat（指定解释器时使用 HDHR_PYTHON）。若代理已在同一目录运行，先停止原实例，避免端口冲突。--map-guide-wmc 会启用自动匹配 MXF 导入并尝试 EPG123 映射。若 EPG123 提示未配置调谐器，当前源码会停止回退导入和索引重建，应先完成 WMC 电视设置；本实验分支不单独发行。

**Windows Vista（含 TV Pack 与未安装 TV Pack 的系统）**

Vista 不使用上述 EPG123 自动映射路径。采用适合 Vista 的 Python 3.6 环境并明确启用 Vista 模式：

```cmd
python main.py --config config.json --vista --import-auto-match-mxf
```

程序优先尝试 Vista TV Pack 的 loadmxf.exe；如果找不到该工具，则尝试生成并导入旧版 Vista 的 ehepg 指南 XML（依赖原有 Vista 指南导入辅助程序）。应检查日志及实际频道对应关系，不能保证两种 Vista 环境均已实机验收。

### 4. 节目单更新与注意事项

更换本地 XMLTV 文件或等待远程源更新后，重新执行对应导入步骤。普通模式启动仅加载节目单及生成相应输出，不会在默认导入选项关闭时主动写入 WMC。本分支未合入完整 EPG 自动更新及导入调度；相关迁移代码见上述 EPG 实验分支。XMLTV 地址配置本身不等于定时更新。程序会拒绝导入已全部过期的匹配节目单，以保护已有 WMC 指南。若频道无节目单，检查 tvg-id、XMLTV 标识、频道扫描结果及日志。

### 5. 实验性 DVB EIT

本分支另有 DVB-T EIT 实时注入实验功能，默认关闭。仅在独立测试配置中将 tuner_type 设为 dvbt，并按需启用 dvb_eit_enabled；该功能不同于 WMC MXF 导入，不能作为已验证的 WMC 定时导入机制。相关实机兼容性仍待测试，参见 [实验集成说明](docs/EXPERIMENTAL-AKRA3523.zh-CN.md)。

## 兼容性与安全

- Vista EPG 导入依赖原有 C# 辅助程序 HDHRProxyWMC-VistaGuideImport.exe；它不是编译的代理程序。保留辅助程序及源码，避免破坏 Vista 导入功能。
- 旧系统的 WMC 播放、录制、注册表、BDA 和 EPG 导入仍需实机验证。不要未经核对直接执行注册表脚本。
- 不要将调谐器端口暴露至互联网，不要提交实际配置、日志、订阅地址和生成的节目单。
- 原作者尚未提供明确许可证；公开 Fork 不构成额外再分发授权。

## 测试范围与状态

本分支有独立的 [Experimental akra3523 legacy regression](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/actions/workflows/experimental-akra3523.yml) 工作流，在现代 Windows 托管运行器上覆盖 Python 3.6.8、3.8.10、3.12.10 的 x86/x64 编译及回归测试。真实 Vista/7/8/8.1 + WMC、Tvheadend、DVB-T、MHEG-5 和 EIT 仍待实机验收。以下链接是 main 的历史测试记录，不是本实验分支的验收结论。

[Python](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/actions/runs/47993135931)；[Windows 脚本](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/actions/runs/47988199810)；[真实 FFmpeg](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/actions/runs/47989287485)。均在现代托管运行器执行；历史代理 EXE 构建不再用于发布。

本分支不包含完整 EPG 自动下载、导入调度及统一任务；相关公开迁移见 EPG 实验分支。详细 WMC 功能见[原作者说明](https://github.com/jns630/HDHRProxyWMC-IPTV-Vista-7#readme)。

# HDHRProxyWMC-IPTV-Vista-7（个人自用版）

> 本项目仅供个人自用，不提供技术支持，不回复 Issues，也不保证持续更新。
>
> 本仓库是 [jns630/HDHRProxyWMC-IPTV-Vista-7](https://github.com/jns630/HDHRProxyWMC-IPTV-Vista-7) 的个人 Fork，并非原作者的官方发布版本。

## 当前分支：sanitized-migration（历史脱敏迁移分支）

本分支保留从原始增强工作迁移到公开 Fork 的早期脱敏基线，用于回溯功能、审查脱敏范围和比较后续改进。包含核心代理、ATSC 调谐修复、稳定频道编号、频道目录生成及通用离线 M3U/XMLTV 对齐工具。未迁入个人配置、实际播放列表、EPG 来源或固定频道规则；详情见 [MIGRATION.md](MIGRATION.md)。

本分支不是当前发布或日常部署分支。main 已在此基础上新增安装及启动脚本、兼容性测试和源码发布流程；本分支仍保留早期构建流程，仅供历史审查，不应据此构建或分发代理 EXE。若要新安装或更新，请使用 main 对应的源码预览版。以下命令只用于复现本分支已有功能，不代表具备 main 后续的安装脚本或兼容性修复。

## 分支选择

| 分支 | 用途 | 建议 |
| --- | --- | --- |
| [main](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/tree/main) | 主分支：日常部署、兼容性改进、Python 源码预览版发布 | 优先选择；旧系统仍需实机验证 |
| [sanitized-migration](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/tree/sanitized-migration) | 历史脱敏迁移：早期核心增强及通用 EPG 工具的迁移基线 | 仅用于回溯、比较和审查，不建议新部署 |
| [experimental/akra3523-integration](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/tree/experimental/akra3523-integration) | 实验集成：Tvheadend、DVB-T、原始 TS、DSM-CC/MHEG-5、EIT | 待实机测试；不要替换日常使用环境 |
| [experimental/epg-automation](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/tree/experimental/epg-automation) | EPG 来源、1959 条映射、多源下载、自动导入与调度 | 迁移实验版；Python 3.6.8/3.8.10 回移兼容目标，待验收 |

## 项目简介

通过虚拟 HDHomeRun 网络电视调谐器，将 IPTV 播放列表接入 Windows Media Center（WMC）。支持 M3U/M3U8、XMLTV 节目单、FFmpeg 转码及 WMC MXF 节目单生成。

## 安装与使用

1. 安装适合当前操作系统的 Python 和 FFmpeg。旧版 Windows 需要选择兼容版本；Vista 的上游方案使用 Python 3.6。
2. 下载本仓库源码，将自己合法取得的 M3U/M3U8 播放列表放在本地。
3. 将 config.example.json 复制为 config.json，填写自己的播放列表路径、设备标识及 FFmpeg 路径。
4. 在项目目录运行：

```cmd
python main.py --config config.json
```

也可直接指定播放列表和本地 XMLTV：

```cmd
python main.py --m3u-file playlists/channels.m3u --xmltv-file guide.xml
```

需要生成与当前频道列表匹配的 WMC MXF 时：

```cmd
python main.py --m3u-file playlists/channels.m3u --xmltv-file guide.xml --write-auto-match-mxf
```

先在 WMC 内完成调谐器识别和频道扫描，核对频道编号及节目单对应关系，再进行导入。不同 Windows 版本的导入方式不同，请参考原作者说明。导入前备份 WMC 数据。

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

历史迁移分支没有 main 后续的 XMLTV Basic/Digest challenge 鉴权适配或 EPG123 无调谐器保护；不要将后续分支的功能当成本分支已具备的功能。建议使用 main 的当前源码进行新部署。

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

若代理已在同一目录运行，先停止原实例，避免端口冲突。--map-guide-wmc 会启用自动匹配 MXF 导入并尝试 EPG123 映射。

**Windows Vista（含 TV Pack 与未安装 TV Pack 的系统）**

Vista 不使用上述 EPG123 自动映射路径。采用适合 Vista 的 Python 3.6 环境并明确启用 Vista 模式：

```cmd
python main.py --config config.json --vista --import-auto-match-mxf
```

程序优先尝试 Vista TV Pack 的 loadmxf.exe；如果找不到该工具，则尝试生成并导入旧版 Vista 的 ehepg 指南 XML（依赖原有 Vista 指南导入辅助程序）。应检查日志及实际频道对应关系，不能保证两种 Vista 环境均已实机验收。

### 4. 节目单更新与注意事项

更换本地 XMLTV 文件或等待远程源更新后，重新执行对应导入步骤。普通模式启动仅加载节目单及生成相应输出，不会在默认导入选项关闭时主动写入 WMC。本分支未合入完整 EPG 自动更新及导入调度；相关迁移代码见上述 EPG 实验分支。XMLTV 地址配置本身不等于定时更新。程序会拒绝导入已全部过期的匹配节目单，以保护已有 WMC 指南。若频道无节目单，检查 tvg-id、XMLTV 标识、频道扫描结果及日志。

## 兼容性与安全

- 旧系统与不同 FFmpeg 版本的完整播放、录制及节目单导入需分别实机验证。
- 不要把调谐器端口直接暴露到互联网。
- 不要提交实际播放列表、订阅地址、config.json、生成的节目单、日志或本地频道映射数据。
- 原作者尚未提供明确的项目许可证；请勿将公开 Fork 视为获得额外的再分发授权。

详细的原始功能、命令行参数及系统兼容说明见[原作者 README](https://github.com/jns630/HDHRProxyWMC-IPTV-Vista-7#readme)。

## 开发状态

本分支是历史脱敏迁移基线，并非当前开发或发布推荐分支。依赖个人规则的 EPG 自动下载、导入调度和一体化安装未迁移。不能将 main 后续的回归测试结果视为本分支的实机验证结果。

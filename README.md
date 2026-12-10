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

## EPG 与频道对齐

本仓库不提供任何个人使用的 IPTV 源、M3U 列表、EPG 源地址、频道对应表或预设匹配规则。用户自行选择有权使用的播放列表和节目单。

使用通用离线对齐工具：

```cmd
python epg/align_m3u.py input.m3u guide.xml aligned.m3u
```

优先保留能匹配 XMLTV 的已有 tvg-id；否则按 tvg-name 或频道名称进行唯一匹配。遇到无法匹配或名称歧义时保留原记录并输出统计。添加 --strict 可要求全部匹配。工具不改写频道编号、排序、直播地址或原始文件，不联网，不使用预设频道规则。输出文件已存在时拒绝覆盖。支持普通 XMLTV 和 gzip 压缩 XMLTV。

```cmd
python main.py --m3u-file aligned.m3u --xmltv-file guide.xml --write-auto-match-mxf
```

## 兼容性与安全

- 旧系统与不同 FFmpeg 版本的完整播放、录制及节目单导入需分别实机验证。
- 不要把调谐器端口直接暴露到互联网。
- 不要提交实际播放列表、订阅地址、config.json、生成的节目单、日志或本地频道映射数据。
- 原作者尚未提供明确的项目许可证；请勿将公开 Fork 视为获得额外的再分发授权。

详细的原始功能、命令行参数及系统兼容说明见[原作者 README](https://github.com/jns630/HDHRProxyWMC-IPTV-Vista-7#readme)。

## 开发状态

本分支是历史脱敏迁移基线，并非当前开发或发布推荐分支。依赖个人规则的 EPG 自动下载、导入调度和一体化安装未迁移。不能将 main 后续的回归测试结果视为本分支的实机验证结果。

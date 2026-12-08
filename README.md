# HDHRProxyWMC-IPTV-Vista-7（个人自用版）

> 本项目仅供个人自用，不提供技术支持，不回复 Issues，也不保证持续更新。
>
> 本仓库是 [jns630/HDHRProxyWMC-IPTV-Vista-7](https://github.com/jns630/HDHRProxyWMC-IPTV-Vista-7) 的个人 Fork，并非原作者的官方发布版本。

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

本仓库包含脱敏后的核心代理改进、稳定频道编号、频道目录生成和通用对齐工具。不包含依赖个人规则的 EPG 自动下载、导入调度及一体化安装。Windows Server 2022 与 Ubuntu 22.04 的 Python 3.9 自动回归测试已通过（[测试记录](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/actions/runs/47989287499)）。尚未完成 WMC 实机验证。测试版构建包含 Python 3.6.8 x86、Python 3.6.8 x64（Vista 原生 64 位）以及 Python 3.8.10 x64 三种方案，发布状态以 [Releases](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/releases) 为准。

## 测试版下载

[前往 Releases](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/releases)。旧系统实际运行仍需验证；压缩包仅包含程序、空白来源配置和播放列表说明，不附带 FFmpeg 或订阅。EPG 对齐工具请使用源代码中的 epg/align_m3u.py。

Vista x64 应优先选择 Windows-Vista-x64.zip，而不是基于 Python 3.8 的 Windows-x64.zip。新版发布需通过编译、PE 架构检查及现代 Windows 启动测试；不代表 Vista 实机已验证。

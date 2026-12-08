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

通用对齐工具及脱敏增强功能正在独立开发分支验证，当前 main 尚未包含该工具。现有代理可使用用户自己的 XMLTV 文件进行节目单匹配。

## 兼容性与安全

- 旧系统与不同 FFmpeg 版本的完整播放、录制及节目单导入需分别实机验证。
- 不要把调谐器端口直接暴露到互联网。
- 不要提交实际播放列表、订阅地址、config.json、生成的节目单、日志或本地频道映射数据。
- 原作者尚未提供明确的项目许可证；请勿将公开 Fork 视为获得额外的再分发授权。

详细的原始功能、命令行参数及系统兼容说明见[原作者 README](https://github.com/jns630/HDHRProxyWMC-IPTV-Vista-7#readme)。

## 开发状态

main 当前保留上游基础版本。个人增强功能在 [sanitized-migration](https://github.com/SkyskiTown/HDHRProxyWMC-IPTV-Vista-7/tree/sanitized-migration) 分支进行验证，尚未正式合并或发布。

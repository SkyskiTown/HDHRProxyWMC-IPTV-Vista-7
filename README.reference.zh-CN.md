# HDHRProxyWMC-IPTV-Enhanced 简体中文使用说明

[English / 上游英文参考](README.upstream.md) · [RC2 版本说明](docs/RC2.zh-CN.md) · [EPG 使用指南](epg/README.zh-CN.md) · [配置及命令行参考](docs/CONFIG.zh-CN.md) · [故障排查](docs/TROUBLESHOOTING.zh-CN.md)

当前版本：**v0.2.0-rc2（develop 开发测试版）**。main 仍保留 v0.1.0 稳定快照。本项目基于 [HDHRProxyWMC-IPTV-Vista-7](https://github.com/jns630/HDHRProxyWMC-IPTV-Vista-7)，保留上游作者与原始说明。项目为私有开发仓库，不代表已取得公开再分发授权。

## 1. 项目用途

将 M3U/M3U8 IPTV 直播列表模拟为 SiliconDust HDHomeRun 网络电视调谐器，使 Windows Media Center（WMC，下文也简称 MCE）能够使用原生电视、遥控器、节目指南及录制功能。无需将 Kodi 作为主播放器。代理也提供兼容 HDHomeRun 的 HTTP API。

工作原理：读取播放列表 → 分配虚拟频道号码、频率、节目编号及 PID → 通过 SSDP 和 HDHomeRun 协议公布调谐器 → 根据 MCE 请求精确选择子频道 → FFmpeg 转码与 MPEG-TS 封装 → MCE 播放。

MCE 可能先请求整个物理频率，再请求大量 PMT PID，最后才确定实际节目。代理会保持锁定并发送 PSIP 信息，等待明确的节目/PID 请求，而不是立即播放该频率下第一个频道。这就是 Tune Wait 修复的用途。

[上游 Vista MCE 演示](https://jns630.github.io/HDHRProxyWMC-IPTV-Vista-7/)

### 本分支的增强功能

- EOF 重连修复、连续换台修复。
- Windows 7 及更新系统的 H.264 UDP 调谐器输出采用 8000k 默认码率，保留输入标称帧率，优化编码预设；目前该路径仍输出 1920×1080、16:9、AC-3，不是原生 4K 或无损播放。
- ATSC 虚拟频道持久化；重排、增删或恢复频道时尽量保留原有分配。
- 基于 1959 条固定映射的 EPG 多源更新、V20 MXF 生成及 V21 EPG123 导入。
- 恢复中英文频道显示名称；持久化 MXF Service UID；相同已批准频道列表避免重复 MATCH。
- 单一 EPG 计划任务、重复导入保护及人工审核机制。

当前实际测试结果及尚待验证的项目见 [RC2 版本说明](docs/RC2.zh-CN.md)。请勿把模拟测试等同于所有 Windows 版本的实机验证。

## 2. 安装环境

| 组件 | 要求 |
| --- | --- |
| Windows Media Center | 已安装且能够正常启动；Windows 7 或较新 Windows 上的兼容 MCE 环境需自行准备 |
| HDHomeRun | MCE 所需的 SiliconDust 驱动/组件须已安装并可识别调谐器 |
| Python | 当前集成启动及 EPG 自动化使用 3.9 或更新版本；核心旧 Vista 路径另见下文 |
| FFmpeg / FFprobe | 自行准备与系统、显卡驱动兼容的版本；源码仓库不附带这些二进制 |
| EPG123 | 使用集成 EPG 导入时，须在 MCE 电脑上安装，Client 位于程序支持的默认路径 |
| 网络 | 可访问有权使用的 M3U 及 EPG 数据源 |
| 权限 | EPG 导入、计划任务及注册表操作需管理员权限 |

核心 Python 代理使用标准库，不需要额外 pip 依赖；Windows 服务实验功能可选 pywin32（须兼容目标系统）。HTTP 代理可在 Linux/macOS 等系统运行，但本地 MCE 导入只能在 Windows 完成。

## 3. 全新安装（Windows 7 及更新系统的集成路径）

1. 在 GitHub 私有仓库选择 develop 分支并下载 ZIP，或用 Git 克隆后切换 develop。解压到例如 C:\HDHRProxy。确保 main.py 和 hdhr_proxy 文件夹直接位于该目录，而不是多套一层目录。
2. 安装适用的 Python，并确认命令提示符中 python --version 可用。
3. 放入 ffmpeg.exe、ffprobe.exe。FFplay 并非代理必需。
4. 将 config.example.json 复制为 config.json；使用纯文本编辑器保存合法 JSON。
5. 如使用在线订阅，将 m3u_file 改为 null，m3u_url 填入自己的真实地址；如使用本地列表，保留 m3u_file 为 playlists/channels.m3u 并将文件放入该处，m3u_url 为 null。
6. 双击 start.cmd（如涉及注册表及发现权限，使用管理员身份）。也可在目录内运行下列命令。
7. 检查代理状态与频道列表，再打开 MCE 完成首次电视信号设置及频道扫描。以后不应为了日常 EPG 更新反复扫描。

```powershell
cd C:\HDHRProxy
python --version
.\ffmpeg.exe -version
.\ffprobe.exe -version
python main.py --config config.json --ffmpeg ffmpeg.exe --ffprobe ffprobe.exe
```

浏览器检查：

- http://127.0.0.1:5004/ ：代理状态。
- http://127.0.0.1:5004/discover.json ：设备信息。
- http://127.0.0.1:5004/lineup.json ：当前频道列表。
- http://127.0.0.1:5004/stream/2.1 ：HTTP 播放示例，请使用实际存在的 GuideNumber。HTTP 播放路径不完全等同于 MCE 的 UDP 调谐器路径。

如果 MCE 已能识别虚拟调谐器，不需要重复安装驱动或运行注册表修复脚本。初次设置选择实际配置对应的调谐器标准；默认是 ATSC 数字天线。不同系统版本、驱动和地区的界面有差异，不能保证同一套地区设置适用于所有机器。

## 4. 配置示例

仓库的 config.example.json 是本分支推荐起点。在线订阅仅需修改以下两个键（不是完整 JSON 文件）：

```json
{
  "m3u_file": null,
  "m3u_url": "https://example.invalid/playlist.m3u"
}
```

不要将占位地址当成实际可用直播源。请勿把订阅 token、账号密码或 config.json 上传到 Git。

默认示例：设备 ID 104ABCDA、2 个调谐器、ATSC、HTTP 5004、视频码率 8000k、硬件编码 auto、硬件解码 off、视频直通 off、AC-3 音频、包含无 EPG 匹配的频道。程序内部默认值与示例不完全相同，显式命令行参数优先。详见 [配置及命令行参考](docs/CONFIG.zh-CN.md)。

## 5. 频道持久化与升级

首次启动时 ATSC 分配会写入 channel_layout.json。该文件记录已有频道的位置及经过哈希处理的身份信息。源地址续期、顺序调整、暂时下架和恢复不应导致可识别频道重新编号；同名且多地址同时改变等情况可能无法可靠识别。新增频道仍可能需要 MCE 扫描发现；DVB-T 不采用这套持久化。

已有安装升级时先关闭 MCE/代理，确保没有 EPG 导入或录制，并备份整个旧目录和 MCE 设置。不要直接删除旧安装。保留：

- config.json 和自己的播放列表。
- channel_layout.json。
- epg/mxf_service_ids.json、epg/auto_epg_state.json、最近导入的 MXF 及对应校验摘要。
- 本机节目单和相关状态；在升级成功后再处理旧备份。

设备 ID、频率方案或已保留的频道号码不要随意改动。损坏或不兼容的持久化记录应先备份并排查，不能靠删除记录强制重建。如果旧 RC1 已导入节目单但尚无 Service UID 注册表，必须先使用经过测试的 EPG Name Fix V1 安装程序，以最近一次已验证 MXF 初始化 UID；仓库不包含该历史安装 ZIP，也不要使用空注册表绕过校验。详见 [RC2 迁移说明](docs/RC2.zh-CN.md)。

## 6. EPG 自动更新与导入

完整步骤见 [EPG 中文使用指南](epg/README.zh-CN.md)。已有正常频道列表且 HDHRProxy 正在运行时，关闭 MCE 与 EPG123 Client，确认无进行中或即将开始的录制，备份节目指南设置，再以管理员身份运行 epg/enable_auto_epg.cmd。

首次导入时输入 yes，导入后打开 MCE 检查频道名称、节目对应关系和时间，关闭 MCE 后仅在正确时输入 ok。当前 V3.1 完整包已注册统一启动任务，无需另设 EPG 计划任务。若出现异常，输入 no，不批准无人值守导入。

下载时间为本机时间 00:15、06:15、12:15、18:15；每半小时检查更新导入，登录后补查。任务只在当前管理员用户登录会话中运行，不唤醒电脑。频道列表变化、程序占用或导入结果不确定时暂停。不要同时启用另一套自动 EPG 导入任务。

没有匹配节目数据的频道仍应显示原名并可供选择，指南可能显示“没有可用数据”。1959 是固定映射记录数，并非保证所有记录均有当前及未来节目，也不是实际直播频道总数。

## 7. Vista、DVB-T 和上游功能

原项目保留 Vista/Python 3.6 启动入口 run_proxy_vista_py36.bat 与 --vista 测试选项。Vista MPEG-2 路径与现代 H.264 路径不同。当前集成 EPG 自动化要求 Python 3.9+，且使用现代计划任务与 EPG123；不能把这套流程直接视作原版 Vista 可用的方案。Vista TV Pack 使用 loadmxf.exe；更早期 Vista 使用 ehepg XML 载入方式。上游提供了对应的引导与辅助程序，实际 RC2 兼容性仍需实机验证。

DVB-T 可通过 tuner_type: dvbt 或 --tuner-type dvbt 选择，默认欧洲 UHF 21–69、8 MHz 带宽、首频率 474 MHz；ATSC 为默认且有频道持久化。更改标准应当视为新调谐器方案，需要重新配置 MCE。

上游还有原生 XMLTV HTTP、MXF、指南匹配、仅扫描有节目数据频道等独立功能，见 [配置及命令行参考](docs/CONFIG.zh-CN.md)。集成 EPG 使用 V17/V20/V21 入口，不要混用上游全量 MATCH 导入命令，以免覆盖修复后的名称或关联。

## 8. 项目目录

| 路径 | 用途 |
| --- | --- |
| main.py / hdhr_proxy/ | 代理核心、发现控制、HTTP、播放及频道分配 |
| config.example.json | 无私人信息的配置模板 |
| start.cmd / run_proxy_wmc.bat | 现代 Windows 集成启动入口 |
| run_proxy_vista_py36.bat | 上游 Vista/Python 3.6 启动入口 |
| epg/ | 固定映射、来源规则、更新、MXF、导入与计划任务 |
| playlists/ | 私人列表存放位置，实际列表不提交 |
| collect.cmd / collect.py | 收集经过初步脱敏的诊断报告 |
| docs/ | 版本、配置、维护和故障排查说明 |
| tests/ | 自动化回归测试 |
| vista_helper/ | 上游 Vista 指南辅助程序 |
| *.ps1 / tools/ | 注册表、调谐器、打包等维护工具 |

## 9. 故障排查与安全

先看 [中文故障排查指南](docs/TROUBLESHOOTING.zh-CN.md)，不要为单个异常频道盲目改变所有编码参数。若需分享诊断报告，运行 collect.cmd，并人工确认 ZIP 内没有私人信息。

代理没有认证、授权、TLS、播放列表沙箱或流地址过滤机制。仅用于可信局域网；不要直接暴露到公网。尊重直播源及 EPG 数据的使用授权，不公开转发私人订阅。

## 10. 更多中文文档

- [RC2 版本说明及迁移注意事项](docs/RC2.zh-CN.md)
- [RC1 画质与自动化设计](docs/QUALITY_EPG.zh-CN.md)
- [v0.1.0 历史本地修改](docs/LOCAL_CHANGES.zh-CN.md)
- [上游同步及维护方法](UPSTREAM.zh-CN.md)
- [配置、协议、命令行及原生指南功能](docs/CONFIG.zh-CN.md)
- [开发、辅助脚本与 Nuitka 打包](docs/DEVELOPMENT.zh-CN.md)
- [EPG 详细操作](epg/README.zh-CN.md)
- [播放列表存放说明](playlists/README.zh-CN.md)

英文原文保留作为上游资料；历史数值与流程以当前分支配置、RC2 说明和实际测试为准。未提供项目许可证文件，未经核实权利不要公开再分发。

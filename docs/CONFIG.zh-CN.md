# 配置、命令行与协议参考（简体中文）

[中文主页](../README.zh-CN.md) | [上游英文参考](../README.upstream.md)

## 配置方法

复制 config.example.json 为 config.json。JSON 的键、布尔值 true/false、null、标点必须保持原格式，不支持注释；不要将键翻译成中文。未知键会有警告，非法配置会导致启动失败。显式指定的命令行参数优先于配置。以下内部默认值依据 RC2 的 hdhr_proxy/config.py；示例值与内部默认不同时另列。

| 键 | 含义 | 内部默认值 / 示例区别 |
| --- | --- | --- |
| device_id | 8 位十六进制设备 ID，已配置 MCE 后保持不变 | 104FFFFF；示例 104ABCDA |
| device_name | 发现时显示的设备名称 | Virtual HDHR Proxy |
| model_number | 广播的设备型号 | HDHR4-2US |
| firmware_version | 广播的固件版本 | 20140101 |
| tuner_count | 并发虚拟调谐器数量 | 4；示例 2 |
| tuner_type | atsc 或 dvbt | atsc |
| dvb_first_channel / dvb_last_channel | DVB-T 首末物理频道 | 21 / 69 |
| dvb_bandwidth | DVB-T 带宽 MHz | 8 |
| dvb_start_frequency | DVB-T 首频道中心频率 Hz | 474000000 |
| max_physical_channel | ATSC 物理频率方案上限 | 59 |
| programs_per_physical | 每物理频道节目数，null 自动分配 | null |
| http_port | HTTP 接口端口 | 5004 |
| listen_ip | 监听地址，0.0.0.0 表示全部接口 | 0.0.0.0 |
| m3u_url / m3u_file | 远程订阅地址 / 本地播放列表路径 | null / null；示例本地 playlists/channels.m3u |
| hls_base_url | 本地保存 HLS 主列表时，相对路径的原始基准 URL | null |
| xmltv_file / xmltv_url | 本地 / 远程 XMLTV 指南（上游原生路径） | null |
| mxf_file | 原生 MXF 输出路径 | guide.mxf |
| auto_match_mxf_file | 原生自动匹配 MXF 输出 | HDHRProxyWMC_AutoMatch.generated.mxf |
| write_mxf / import_mxf | 原生生成 / 导入 MXF | false |
| write_auto_match_mxf / import_auto_match_mxf | 原生生成 / 导入自动匹配 MXF | false |
| map_guide_wmc | 原生 WMC 指南匹配 | false |
| guide_only_lineup | 只公布有指南匹配的频道 | false |
| include_unmatched_channels | 保留无 EPG 的频道 | false；示例 true |
| force_vista_mode | 强制 Vista 编码模式 | false |
| ffmpeg_path / ffprobe_path | 程序名称或完整路径 | ffmpeg / ffprobe |
| ffmpeg_enabled | 启用 FFmpeg 转码 | true |
| ffmpeg_output_codec | 配置视频编码器；运行时 WMC 模式可依据系统调整 | mpeg2video |
| ffmpeg_audio_codec | HTTP 转码音频编码 | ac3 |
| ffmpeg_bitrate | 视频目标码率 | 8000k |
| ffmpeg_hw_accel | auto/off/nvenc/qsv/amf/vaapi/videotoolbox | auto |
| ffmpeg_hw_decode | auto/off | off |
| ffmpeg_copy_video | auto/off，兼容源直通或重新编码 | auto；示例 off |
| udp_bind_ip | UDP 处理保留参数 | 0.0.0.0 |
| fallback_channel_duration | 保留的回退时长 | 60 |
| channel_mapping | 按名称覆盖指南号码 | {} |
| lineup_source | WMC 天线来源 | Antenna |
| config_file | 运行时配置文件路径信息 | null；不建议手动设置 |

持久化启用后原有频道已保留号码，不可依靠改 mapping、设备 ID 或频率方案强行重排。若指定号码与已有保留位置冲突，程序可能拒绝启动。配置允许范围不代表持久化支持全部组合；RC2 ATSC 持久化每 RF 子频道位置上限为 99。

## 常用命令（从项目目录执行）

```powershell
python main.py --help
python main.py --config config.json
python main.py --m3u-file playlists/channels.m3u --port 5004
python main.py --m3u-url "https://example.invalid/playlist.m3u" --port 5004
python main.py --m3u-file playlists/master.m3u8 --hls-base-url "https://example.invalid/live/master.m3u8"
python main.py --config config.json --ffmpeg "C:\Tools\ffmpeg\bin\ffmpeg.exe" --ffprobe "C:\Tools\ffmpeg\bin\ffprobe.exe"
python main.py --config config.json --tuners 4
python main.py --config config.json --copy-video off
python main.py --config config.json --hw-accel auto
```

--no-ffmpeg 可禁用 HTTP 路径转码，并非保证 MCE 调谐器可直接播放。--vista 强制 Vista MPEG-2 测试模式。DVB-T 示例（不同方案需重新设置调谐器）：

```powershell
python main.py --config config.json --tuner-type dvbt --model HDHR4-2DT
python main.py --tuner-type dvbt --dvb-first-channel 21 --dvb-last-channel 48 --dvb-bandwidth 7 --dvb-start-frequency 474000000
```

启动命令中的 URL 为占位符。避免在命令行历史记录中暴露订阅令牌；实际使用优先本机配置。

## 播放列表格式

```m3u
#EXTM3U
#EXTINF:-1 tvg-id="1" tvg-chno="1.1" tvg-name="示例新闻" group-title="新闻",示例新闻
https://example.invalid/stream/ch1.ts
#EXTINF:-1 tvg-id="2" tvg-name="示例娱乐" group-title="娱乐",示例娱乐
https://example.invalid/stream/ch2.ts
```

tvg-id 用于节目匹配；tvg-chno 可作为指南号码；逗号后是频道名，下一非注释行是直播地址。未指定号码时自动分配，ATSC 通常从 2.1 起。支持本地 gzip 列表及 UTF-8 BOM；相对地址按源位置解析。频道名称、tvg-id 等元数据可能参与频道身份，使用稳定命名。不要将外部源 ID 翻译为中文。

## HTTP 与发现控制

默认 HTTP 5004；SSDP UDP 1900、传统 HDHR UDP 65001、控制 TCP 65001。

| 路径 | 返回 |
| --- | --- |
| / | 设备、版本、频道数等状态 JSON |
| /discover.json | FriendlyName、ModelNumber、DeviceID、TunerCount、BaseURL、LineupURL |
| /lineup.json | GuideNumber、GuideName、URL、频率、节目号等 |
| /lineup.xml | XML 频道表 |
| /lineup.m3u | 指向代理 /stream 的 M3U |
| /lineup_status.json | 扫描状态 |
| /device.xml | UPnP 设备元数据 |
| /stream/2.1 | 示例频道 HTTP 流，实际号码见 lineup.json |
| /xmltv.xml / /epg.xml | 已载入 XMLTV 时的指南 |

HTTP 流以 video/mpeg 分块发送；HEAD 不启动 FFmpeg、不占用虚拟调谐器。DVB-T 公布 eu-bcast/dvbt、DVB SI 表；ATSC 使用 PSIP。MCE 的 UDP 控制播放与 HTTP 流不是同一条测试路径。

## FFmpeg 与硬件加速

auto 直通时 ffprobe 检测并短时缓存源编码；H.264、8 位 yuv420p/yuvj420p、Baseline/Main/High、Level 不高于 4.2 才可能复制视频，音频仍转 AC-3。Vista MPEG-2、HEVC、10 位或 4:2:2/4:4:4 仍需转码。RC2 推荐 off，避免部分台仅声音。

| 平台 | 编码器 | 可选硬件解码 |
| --- | --- | --- |
| Windows NVIDIA | h264_nvenc | cuda |
| Windows Intel | h264_qsv | qsv |
| Windows AMD | h264_amf | d3d11va |
| Linux NVIDIA | h264_nvenc | cuda |
| Linux Intel/AMD | h264_vaapi | vaapi |
| macOS | h264_videotoolbox | videotoolbox |

自动检测 GPU、FFmpeg 编译支持与单帧测试；失败时可能回退软件 libx264。VAAPI 使用首个 /dev/dri/renderD*。Vista MPEG-2 保持软件编码。硬件编码与解码独立；不要因为启用 GPU 编码就假定 4K 输入由 GPU 解码。现代 UDP H.264 采用 1080p、标称输入帧率及 Level 4.2；其他路径请看实际日志，不沿用上游旧 README 的统一 720p/29.97 描述。MPEG-2 与 H.264 PMT 类型分别为 0x02、0x1B。HLS 主列表尽可能选择可播放媒体变体。

## 上游独立 XMLTV/MXF 功能（非 RC2 集成导入）

以下是英文 README 所述原生能力的参考，不建议与 epg/ 自动导入混用。XMLTV 可来自本地文件或 URL；M3U 有 tvg-id 时按匹配 ID 筛选指南，否则提供完整指南。非 Windows 可以生成 MXF，但不能执行 Windows EPG123/loadmxf 导入。

```powershell
python main.py --m3u-file playlists/channels.m3u --xmltv-file guide.xml --write-mxf
python main.py --m3u-file playlists/channels.m3u --xmltv-file guide.xml --import-mxf
python main.py --m3u-file playlists/channels.m3u --xmltv-file guide.xml --mxf-file "C:\Temp\guide.mxf" --write-mxf
python main.py --m3u-file playlists/channels.m3u --xmltv-file guide.xml --import-auto-match-mxf
python main.py --m3u-file playlists/channels.m3u --xmltv-file guide.xml --map-guide-wmc --include-unmatched-channels
python main.py --m3u-file playlists/channels.m3u --xmltv-file guide.xml --guide-only-lineup
```

后三种会生成或使用原生匹配文件/改变公布列表；已使用 RC2 EPG 时不要运行这些命令。原生 --map-guide-wmc 需要先扫描、关闭 MCE，然后匹配并检查；Windows 7+ 优先 EPG123，无则 loadmxf；Vista TV Pack 使用自身 loadmxf/mcepg.dll，旧 Vista 使用 ehepg XML 回退。上游提到将 MXF 放在 mcepg*.db 候选旁并用 -s 指定数据库。历史兼容能力不代表 RC2 实机验证。原生 callSign 机制与 RC2 的真实名称修复不同。

运行时还可能生成 HDHRProxyIPTV_MappingList.generated.ini、HDHRProxyWMC_GuideMatch.generated.csv、HDHRProxyWMC_GuideOnly.generated.ini、HDHRProxyWMC_AutoMatch.generated.mxf。含实际列表、指南或 URL 的产物不要提交。

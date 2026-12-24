# EPG 多来源自动更新与 WMC 导入（迁移实验版）

> 本分支仅公开 EPG 数据、处理规则及自动化源码，不提供任何私人 IPTV 播放列表、直播流地址、订阅、账户或实际 config.json。所有 IPTV 播放列表由使用者自行准备。代码与数据已进行链接和敏感字段筛查；源站当前可用性、再分发条件和实机行为仍需核对。第三方 XMLTV 文件不随仓库分发。

## 适用范围

旧版 main 的通用 XMLTV 功能仍适用于原来的解释器测试目标。本分支额外迁移 V17 下载、V20 MXF 审核、V21 EPG123 导入、名称及 UID 持久化与 Unified V3.1 调度。额外自动化已针对 Python 3.6.8（Vista SP2）、3.8.10（Windows 7/8/8.1）做兼容性回移，需 Windows 管理员权限和实际 WMC 环境。Windows 7+ 使用适用版本 EPG123 Client；Vista 使用原生指南导入，不依赖 EPG123。解释器回归测试不等于真实旧系统验收。固定映射针对特定的 1959 个频道号和名称，不能直接用于任意不同的 M3U 列表；任意列表仍可使用 main 的通用对齐工具。不提供该固定列表对应的 IPTV 来源。

## EPG 来源（仅节目单）

主来源：[中国大陆](https://epg.pw/xmltv/epg_CN.xml.gz)、[香港](https://epg.pw/xmltv/epg_HK.xml.gz)、[台湾](https://epg.pw/xmltv/epg_TW.xml.gz)。

其他地区：[加拿大](https://epg.pw/xmltv/epg_CA.xml.gz)、[英国](https://epg.pw/xmltv/epg_GB.xml.gz)、[日本](https://epg.pw/xmltv/epg_JP.xml.gz)、[新加坡](https://epg.pw/xmltv/epg_SG.xml.gz)、[菲律宾](https://epg.pw/xmltv/epg_PH.xml.gz)、[美国](https://epg.pw/xmltv/epg_US.xml.gz)、[印度](https://epg.pw/xmltv/epg_IN.xml.gz)。

补充来源（XMLTV 地址，非直播地址）：

| 来源标识 | XMLTV |
| --- | --- |
| HOYPLUS | [XML.GZ](https://raw.githubusercontent.com/litiande03/epg/refs/heads/master/pl.xml.gz) |
| LAOBAI | [XML.GZ](https://laobaiepg.laobaitv.net/guide.xml.gz) |
| FMML | [XML](https://live.fanmingming.com/e.xml) |
| 112114 | [XML](https://epg.112114.xyz/pp.xml) |
| APTV | [XML.GZ](https://epg.aptv.app/pp.xml.gz) |
| SD_SGG | [XML.GZ](https://raw.githubusercontent.com/sggc/SD-EPG/main/EPG/sggc-desc.xml.gz) |
| SD_SUM | [XML.GZ](https://raw.githubusercontent.com/sumingyd/xml/main/epg.xml.gz) |
| SD_PLS | [XML.GZ](https://raw.githubusercontent.com/plsy1/epg/main/e/seven-days.xml.gz) |
| CCSH | [XML.GZ](https://raw.githubusercontent.com/CCSH/IPTV/refs/heads/main/e.xml.gz) |
| FEIYANG | [XML](https://epg.v1.mk/fy.xml) / [XML.GZ](https://epg.v1.mk/fy.xml.gz) |
| ZSDC | [XML.GZ](https://epg.zsdc.eu.org/t.xml.gz) |
| ERW | [XML.GZ](https://e.erw.cc/e.xml.gz) / [XML](https://e.erw.cc/e.xml) |

完整的来源配置见 [update_epg.py](update_epg.py)。这些地址按迁移前的代码记录列出，没有声称当前全部可访问；请遵守各来源的使用条件。

## 频道映射及匹配规则

| 文件 | 用途 |
| --- | --- |
| [mapping_1959.csv](mapping_1959.csv) | 1959 个目标频道的编号、名称及 EPG 对应关系 |
| [initial_matches.csv](initial_matches.csv) / [id_overrides.csv](id_overrides.csv) | 初始匹配及 ID 覆盖 |
| [source_preferences.csv](source_preferences.csv) / [verified_backups.json](verified_backups.json) | 优先来源、备用来源 |
| [shandong_targets.json](shandong_targets.json) / [short_targets.json](short_targets.json) / [supplement_targets.json](supplement_targets.json) | 特定频道补充匹配目标 |
| [timezone_policy.json](timezone_policy.json) | 节目时间处理规则（不是任务运行时区） |

表中 EPG 网页链接不是直播源；映射数不等于实际节目单覆盖数。按原规则处理多来源合并、节目有效期、时区、备用源及覆盖下降保护。

## 准备与首次导入

1. 在独立目录使用本分支源码，安装与系统兼容的 Python、FFmpeg/FFprobe；Windows 7+ 安装适用的 EPG123 Client，Vista 不需要。运行根目录 install.cmd 初始化 config.json。放入自己有权使用的 M3U；本固定映射要求相应频道号和频道名称。不要上传实际播放列表、配置或凭据。
2. 如需对符合固定映射的 M3U 重建 tvg-id，可用 `python epg/align_m3u_fixed.py playlists/channels.m3u playlists/aligned.m3u`，输出必须不存在。检查结果并在 config.json 中引用输出。它与通用 `epg/align_m3u.py` 是不同工具，固定版不能替代通用版。
3. 保持代理运行，确认 WMC 已完成调谐器识别、频道扫描并能播放。备份 WMC 数据，关闭 MCE、EPG123 Client（若已安装），确保没有正在进行或即将开始的录制，关闭旧的冲突导入任务。
4. 以管理员身份运行 epg/enable_auto_epg.cmd，按提示输入 YES 确认首次导入。检查 WMC 的频道名称、节目匹配和时间；关闭 MCE 后仅在正确时输入 OK 批准当前列表的自动处理（Vista 只自动下载，数据库写入仍需人工确认）。不要用 Clean Start 或清空数据库绕过保护。
5. 日常自动化使用 Unified Runtime（见下文）。本迁移分支不包含私密版完整安装包或自动任务注册器，不能声称自动注册了系统计划任务。不要同时运行另一个代理实例。

## Vista SP2 原生节目单导入

实际运行在 Vista 时检测本机 WMC 指南组件，不使用 EPG123 的 DUMMY Service、EPG123 专用 UID 或 -MATCH。

- Vista TV Pack：存在 loadmxf.exe 与 mcepg.dll 时生成、校验原生 MXF，并调用系统 loadmxf。
- 未安装 TV Pack：存在 ehepg.dll 时另生成并核对 ehepg XML 的频道身份、节目时间、索引及 SHA256，调用现有 Vista C# 辅助程序验证和导入。
- 找不到相应组件、频道列表变化或校验失败时拒绝写入。导入前检查进程并要求人工确认录制计划，发生不确定数据库写入时保留 inflight，不自动重试或切换其他格式。
- 现阶段 Vista 自动下载按原时段运行，原生数据库导入仍使用 epg/import_mce.cmd 人工确认。真实录制保护及导入后频道关联尚无 Vista 实机证明，因此不能启用无人值守写入；并未取消节目单或定时下载功能。
- 原生导入成功返回不代表节目已正确关联，必须检查 MCE 中的频道、节目时间及名称。已存在的 EPG123 UID 注册表不用于 Vista 原生格式。
- Vista 上 HTTPS 证书/TLS、FFmpeg、任务计划程序的 Job Object 约束还需要真实系统验证；不能通过关闭证书校验、绕过进程保护或强制清空指南来宣称兼容。

## 自动更新及导入

本机时间 00:15、06:15、12:15、18:15；每个时段最多三次下载尝试，第一次失败后 10 分钟、第二次失败后 20 分钟重试。只在有待导入数据时每 5 分钟检查导入条件。使用文件锁、SHA256 去重、列表身份、进程占用及 inflight 保护。列表改变需重新审核；结果不确定时禁止自动重试。程序运行期间才能调度，不会自动唤醒电脑。

测试运行前，将可合法使用的 ffmpeg.exe、ffprobe.exe 放在项目根目录（原 Unified Runtime 目前要求该位置），并确认管理员命令提示符下 python 是系统适用版本（Vista SP2 目标 3.6.8）。若普通代理正在运行，先安全退出，再运行根目录 start_epg_runtime.cmd。保持此进程运行，首次批准仍由 epg/enable_auto_epg.cmd 完成。停止时用 stop_epg_runtime.cmd，按提示确认；不要强制结束正在执行的导入。需登录自动启动时，在任务计划程序中自行创建当前用户登录触发、最高权限、仅用户登录时运行的任务，操作指向上述启动脚本，并检查工作目录与 Python 路径。本分支未验收该任务配置。

| 入口 | 功能 |
| --- | --- |
| epg/update.cmd | 手动下载更新，不直接导入 |
| epg/prepare_mce.cmd | 生成并校验 MXF |
| epg/prepare_and_import.cmd / epg/import_mce.cmd | 手动准备及导入，仍需检查保护和确认 |
| epg/enable_auto_epg.cmd | 首次或重新批准当前列表 |
| epg/disable_auto_epg.cmd | 禁止后续自动导入；不会删除现有节目单或任务 |
| epg/update_epg.py / prepare_mce_v20.py / import_mce_v21.py | V17/V20/V21 实现 |
| epg/mxf_names.py | 真实频道名称与 Service/Channel UID 持久化 |
| epg_schedule.py / unified_runtime.py | 更新时段、重试和统一运行管理 |

保留本地 config.json、channel_layout.json、epg/mxf_service_ids.json、最后已验证的 MXF、状态和摘要文件。不要提交实际生成的节目单、源文件缓存、MXF、日志、诊断报告、实际播放列表及凭据；不要修改 inflight 绕过审核。EPG123 返回 0 不是实际匹配成功的充分证据。当前仍需完成新版自动回归与真实 WMC 验收，不进行独立 Release 或代理 EXE 发布。

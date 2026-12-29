# v0.2.0-rc2 开发快照（2026-11-26）

[英文原文](RC2.md) | [中文主页](../README.zh-CN.md)

整合 RC1 视频/EPG 更新、Stable Channel Layout V1 和 EPG Name Fix V1；保留 EOF、Tune Wait、8000k 示例码率、H.264 输入标称帧率及 1959 条固定映射。尚非正式稳定发行版。

## 频道持久化

ATSC 频道分配保存在本机 channel_layout.json，升级时必须保留。频道消失时仍保留位置和指南号码；以元数据身份与流地址哈希区分频道。未知、损坏的记录或改变调谐器方案会被拒绝，避免静默重新编号。相同元数据的多个频道同时更新地址时可能被识别为新频道。DVB-T 路径不变；新增频道可能仍需 MCE 发现。

## EPG 名称及服务身份

V20 保留调谐器匹配身份、频道号码，并把真实频道名写入 MXF 服务 callSign。本机 epg/mxf_service_ids.json 保留 Service UID 和相关 Channel UID，包括已保留的空位置。已批准且未改变的列表更新不执行 EPG123 -MATCH；首次或变化后的列表仍须匹配及人工审核。无人值守导入遇列表变化暂停。YES、OK、REVIEWED 不区分大小写。

全新安装：复制 config.example.json 为 config.json，填写自己的播放列表；准备 Python 3.9+、FFmpeg 和 FFprobe。start.cmd/run_proxy_wmc.bat 要求 ffmpeg.exe 和 ffprobe.exe 在 main.py 旁；也可命令行指定路径。不提交实际配置、状态、报告或凭据。

已有安装：保留原 config、channel_layout.json、epg/mxf_service_ids.json 及 EPG 状态。若已导入 RC1 但没有 UID 注册表，先用经过实测的 EPG Name Fix V1 安装程序从最后验证的 MXF 初始化，再替换旧 EPG 脚本。仓库内的 epg/mxf_names.py 提供 seed_registry 迁移函数，会校验旧 MXF 的哈希及列表身份。不要创建空注册表、删除旧 MXF 或使用 Clean Start 绕过保护。备份指南设置、停用旧任务、关闭 MCE/EPG123，保留 HDHRProxy 运行并确认无录制；管理员运行 epg/enable_auto_epg.cmd，检查名称与节目后才批准自动化。历史补丁 ZIP 不随源码提交。

## 测试记录

- 用户实机验证了主要播放场景、原始帧率优化。河北卫视 4K 音频问题在复制原始音轨时也复现，怀疑直播源/读取过程；未全局改动音频。
- 实际列表算法验证 12/12 通过，2678 个活动频道、2684 个保留位置，原始本机文件未变。
- 用户验证中英文名称恢复且原有 EPG 保留，之后确认全量名称修复导入正常。
- MCE 多次重启免扫描及无人值守定时导入仍待端到端验证。
- 英文版本说明记录本地合并源码回归测试 134 项、133 通过、1 跳过；已调整测试模拟的 match 参数并检查同列表免 MATCH 行为。该记录并非本次文档提交重新执行的结果。

实际订阅、配置、FFmpeg、生成的注册表、指南与报告不提交；CI 与上游跟踪保持不变。

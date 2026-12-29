# 本地兼容性修改（v0.1.0 历史记录）

[英文原文](LOCAL_CHANGES.md) | [当前 RC2](RC2.zh-CN.md)

此文记录当时实际可用的安装快照，并非最新操作指南。两个修复已包含在 hdhr_proxy/discovery.py，无需再次应用参考补丁 eof.patch 或 tune-wait.patch。

- EOF：在 UDP 桥接输入路径关闭 reconnect_at_eof。
- Tune Wait：program=0 无法唯一确定 ATSC 子频道时等待明确请求，避免提前或重复启动流。用户验证换台恢复正常。
- 当时配置：copy_video off、output_codec mpeg2video、hw_accel auto、hw_decode off、AC-3、4000k。仅是历史兼容基准。RC1/RC2 已改用 8000k 默认/示例码率。
- EPG：1959 条映射、860 条固定来源优先规则及 21 条已验证备用规则；V17 更新、V20 准备、V21 导入。当时尚未验证 MCE 导入及无人值守流程。
- 保留原 Windows 构建脚本及 Vista 指南导入辅助程序。自动发布构建已停用，仍可手动触发。

## 当时的安装方式

复制 config.example.json 到 config.json，提供 playlists/channels.m3u，或令 m3u_file 为 null 并设置私人 m3u_url。另装 FFmpeg/FFprobe，按需设置路径。普通代理运行 python main.py --config config.json。历史 run_proxy_wmc.bat 曾请求指南映射；RC2 的同名文件已改为普通集成启动。

当前 EPG 操作以 [中文 EPG 指南](../epg/README.zh-CN.md) 为准。生成的指南、日志和私人订阅不提交。确认再分发权利前保持私有。

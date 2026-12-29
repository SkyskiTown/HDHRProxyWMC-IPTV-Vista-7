# v0.2.0-rc1：MCE 画质优化及 EPG 自动化设计

[英文原文](QUALITY_EPG.md) | [当前 RC2](RC2.zh-CN.md)

基于用户实测的 v0.1.0；保留 EOF 与 Tune Wait。以下为 RC1 的设计及历史验证情况，RC2 又增加了频道和 Service UID 持久化、真实名称及免重复 MATCH。

## 视频

Windows 7+ H.264 UDP 调谐器编码不再传入 -r 30000/1001；FFmpeg CFR 模式根据输入标称帧率选择输出，避免正常 CFR 源的 25/50→29.97 强制转换。损坏时间戳、可变帧率、直播缓冲仍可能导致重复/丢帧。采用 H.264 Level 4.2（最高目标 1080p60），RC1 阶段尚未确认所有 MCE 解码器和显卡兼容。保持 1920×1080、16:9、短 GOP、无 B 帧、AC-3、TS 复用速率、PID 及硬件解码策略；Vista MPEG-2 与 HTTP 直连路径不变。原生 4K、原分辨率及宽高比适配暂不实现。

- 默认/示例码率 8000k；HLS 画质配置仍可能额外加 500k。示例不会替换本机实际配置。4.9/4.10 曾在 auto 直通时只有声音，建议 ffmpeg_copy_video: off；保持 ffmpeg_hw_decode: off。
- 现代 UDP H.264 编码预设：libx264 veryfast、QSV fast、NVENC p3、AMF balanced。硬件驱动和实时性能取决于机器。若 GPU 失败或无法实时编码，先备份并排查或使用经过验证的旧视频源码，不更改调谐器逻辑。不是无损转换。
- 显式命令行参数优先，检查 --bitrate 和 --copy-video 是否覆盖配置。

## EPG（Windows 管理员、Python 3.9+）

保留 V17 来源规则、1959 条映射、V20 MXF 审核及 V21 EPG123 导入。启动代理，关闭 MCE/EPG123，确认无录制并备份设置，以管理员运行 epg/enable_auto_epg.cmd。更新或沿用有效指南，验证 MXF，首次输入 YES；实机检查节目时间及匹配，关闭 MCE 后输入 OK。只注册一个 TH67 EPG Daily Update 任务，每 :15/:45 及登录检查。四次下载时间为本机 00:15/06:15/12:15/18:15；补查最新错过的时间段，下载失败下次重试。当前登录管理员会话运行，不唤醒电脑。

使用输入及 MXF 的 SHA256 去重，手动入口与定时任务共享文件锁。列表改变、MCE/EPG123/导入进程占用、结果不确定时暂停自动导入。不使用 EPG123 -F，不 Clean Start、不删除数据库、不强制结束进程、不强制重扫。录制还依赖 EPG123 自身检查，不能仅凭进程名判断。

EPG123 返回 0 不代表正确匹配；自动运行还检查新客户端成功日志。缺少日志或报告错误时保留 inflight，需检查后人工审核，不盲目重试。首次手动导入可通过实机确认。disable_auto_epg.cmd 禁用；初次验证后若任务注册失败可用 install_task.cmd 重试。检测到冲突任务应先禁用，第三方包装任务不一定能识别。不要直接运行内部 worker。日志、指南、状态、MXF 和任务备份 XML 仅保存本机。诊断文件 auto_epg.log、EPG_V20_Report.zip、EPG_V21_Report.zip。

EPG123 计划任务参考：https://garyan2.github.io/task.html

## 历史验证记录

英文 RC1 文档记载 Linux 单元测试共 127 项，1 跳过，无失败；合成 CFR 输入以 libx264、8000k、1920×1080 输出，2 秒内 25/29.97/50/60 fps 分别产生 50/60/100/120 帧。该测试不是 Windows GPU、计划任务、EPG123 日志或实机验证。后续进展见 RC2。

# 中文故障排查

> **重要提示：** 如果出现版本兼容性问题（例如 EPG123），请将完整的 CMD 报错截图或文本及实际安装版本交给 AI，让 AI 根据报错进行代码改写。分享前请隐藏真实 M3U 地址及凭据等敏感信息。

[中文主页](../README.zh-CN.md) | [EPG 操作及英文提示](../epg/README.zh-CN.md)

## 启动、发现与调谐器

| 现象 | 排查 |
| --- | --- |
| Startup failed | 查看上方具体错误；确认实际系统兼容的 Python 版本（Windows 7 原安装器基线为 3.8.10）、config.json、ffmpeg.exe、ffprobe.exe 在正确位置 |
| Configuration file not found / invalid JSON | 确认文件名、目录和 JSON 格式；用模板，不覆盖私人配置 |
| Ignoring unknown configuration setting | 配置键拼错或不受支持 |
| HTTP 5004 无法访问 | 确认代理运行、端口未占用、防火墙允许；检查本机 127.0.0.1 |
| 能打开 HTTP，MCE 找不到调谐器 | 检查 SSDP/HDHR UDP 与 TCP 监听、驱动、设备 ID、管理员权限、可信网络防火墙；不要把代理公开到公网 |
| 65001 无法绑定 | 检查端口占用和 Windows UDP 保留范围 |
| Saved channel layout belongs to a different tuner plan/device | 已保存的分配与设备/频率方案不同，恢复原配置，不直接删除记录 |
| Corrupt or conflicting saved layout | 持久化记录损坏或冲突；备份并检查，不强行重新编号 |
| No free stable channel slots | 无可用保留位置，须评估容量；不要删除所有旧位置 |

端口检查（管理员命令提示符）：

```powershell
netstat -ano
netsh interface ipv4 show excludedportrange protocol=udp
```

仅当确认 UDP 65001 被 WinNAT 等保留且确有需要时，备份网络配置后以管理员运行 powershell -ExecutionPolicy Bypass -File .\repair_hdhr_port.ps1。该脚本会停止/重新启动 WinNAT 并调整 UDP 65001 保留，可能影响网络或虚拟化服务，不是通用第一步。若代理生成 hdhr_wmc_<device_id>.reg，请先审查再以管理员导入；必要时重启 MCE 服务。已经识别的设备不重复改注册表。

## 黑屏、卡顿、错误频道

- 先在原始 M3U 中确认频道名称与实际源地址；HTTP 403/404、闭台、空流、源自身音频间断不是 MCE 画质参数的直接证据。
- 比较直接播放原始源、MCE 实时电视和 MCE 录像（WTV）。若原始 AAC 复制文件也在相同位置断音，优先排查源或读取过程；不能仅凭重封装测试断定是源站。
- ffmpeg_tuner*.log 中查看输入编码、实际分辨率、fps、输出编码器、速度、dup/drop、错误和数据输出。频道名含 4K 不意味着实际输入一定是 4K。
- 当前建议保留 8000k、copy_video off、hw_decode off、hw_accel auto。若编码速度不足，可在备份配置后做单项控制测试；码率下降可能降低画质，不是所有卡顿的解法。
- NVIDIA 驱动与 FFmpeg NVENC API 版本不兼容时检查驱动/FFmpeg 组合；程序可能转向其他编码器或 CPU。不要盲目开启硬件解码。
- 频道错位：核对 lineup.json、channel_layout.json、设备 ID、当前 GuideName 与实际节目，确认启动的是最新 main.py 而非旧 EXE。首次迁移可能需要最后一次扫描；日常重启免扫描仍需实机验证。
- 换台时短暂等待属于调谐过程；持续黑屏/错台请收集控制日志，避免重新扫描掩盖原因。

## EPG

| 现象 | 处理 |
| --- | --- |
| 名称变成 H1416 等内部标识 | 检查是否使用 RC2 的 mxf_names.py 和 V20/V21 集成路径；不要运行原生全量 MATCH；不批准异常导入 |
| 没有可用数据 | 可能源无当前/未来节目，1959 条映射不等于全频道覆盖 |
| 节目时间偏差 | 查看 EPG 下载及来源时区规则，不直接修改 Windows 时间来抵消 |
| 提示列表变化 | 自动导入暂停；核实当前列表及 MCE 扫描后重新批准 |
| 上次结果不确定 | 检查 MCE、EPG123 日志和报告，人工 REVIEWED 后才允许重试 |
| Cannot seed service IDs / no service UID registry | 保留最后导入 MXF、摘要和状态，使用经过验证的迁移流程；不建立空注册表绕过 |
| 任务冲突或未注册 | 禁用已确认冲突的任务，完成首次验证后管理员运行 install_task.cmd |
| EPG123 Client not found | 检查 EPG123 Client 安装及默认路径 |
| EPG123 返回 0 | 不代表匹配正确；首次须检查实机，自动导入还检查新日志 |

计划任务状态、enabled、inflight、节目匹配及时间需结合检查。不要 Clean Start 或删数据库来处理一般名称/匹配问题。

## 诊断与隐私

运行 collect.cmd，生成 MCE_Stable_Layout_Report.zip（根目录）。包含所选配置、源码哈希、布局记录数量及近期日志；工具会初步脱敏，但分享前仍需人工审查。EPG 报告及 auto_epg.log 另在 epg 目录；不用提交 Git。不要共享真实订阅 URL、令牌、密码、原始 M3U 或完整本地配置。提供频道名称、号码、复现步骤、错误提示及版本；不要只报号码，因为不同列表中的频道号码可能不同。

升级前保留旧目录、config.json、channel_layout.json、mxf_service_ids.json 与 EPG 状态和已导入 MXF。回退时考虑本机指南数据库已发生的更改，单纯替换源码不能自动恢复指南数据库。必要时使用事先建立的 EPG123 备份，而不是盲目导入。

旧版独立补丁若提示 Unexpected local version, no files changed，说明源码版本保护拒绝覆盖；不要强制替换未知 main.py。现行仓库已集成修订源码，通常不再重复打入历史补丁。

## 依赖版本报错与 AI 辅助修复

1. 如果 EPG123、Python、FFmpeg/FFprobe、.NET 等版本不匹配或运行失败，先停止当前安装或更新操作，保留完整 CMD 错误提示、运行命令和实际已安装版本。不要直接跳过预检或强行导入。
2. 将已脱敏的 CMD 提示（截图或文本）、实际依赖版本与本仓库当前提交交给 AI 编程助手分析。要求它定位版本检查、路径、调用参数或第三方接口差异，并根据实际错误修改相应代码及测试，而不是盲目降级或更换版本。当前版本检查主要位于 `installer/install.ps1`、`project_python.cmd` 和 `win7_preflight.py`；EPG 导入问题还需检查 `epg/import_mce_v21.py`。
3. 修改前备份安装目录、配置、频道布局和 EPG 状态；修复后复测安装预检、播放、频道匹配和节目单导入。保留 WMC/EPG123 导入安全检查，不能只凭退出码判定成功；确认修复与回归测试通过后再部署。
4. 分享日志前删除真实 M3U/M3U8 订阅地址、访问令牌、用户名、密码以及私人配置。不要将原始日志或订阅文件提交到公开仓库。

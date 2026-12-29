EPG 自动更新及导入（简体中文）

重要提示：如果出现版本兼容性问题（例如 EPG123），请将完整的 CMD 报错截图或文本及实际安装版本交给 AI，让 AI 根据报错进行代码改写。分享前请隐藏真实 M3U 地址及凭据等敏感信息。

英文历史说明 (README.txt) | 中文主页 (../README.zh-CN.md) | RC2 (../docs/RC2.zh-CN.md)

一、首次配置

适用于当前 RC2 Unified V3.1 集成路径：Windows 7 使用其实际兼容的 Python 版本（原安装器基线为 3.8.10），Windows 管理员、已安装 EPG123 Client。V17 更新 → V20 生成并校验 MXF → V21 导入。不要直接使用旧版原生 --map-guide-wmc 或手动 loadmxf 替代此流程。

1. 保持 HDHRProxy 运行；确认 MCE 已扫描当前列表，不为 EPG 重扫。
2. 关闭 MCE、EPG123 Client；确认无正在进行或即将开始的电视录制。备份指南设置，禁用旧的冲突 EPG 任务。
3. 在 epg 文件夹右键 enable_auto_epg.cmd，以管理员身份运行。
4. 出现 Type YES to import, or anything else to cancel: 时，确认后输入 yes；任何其他输入取消。
5. 导入结束后，按提示打开 MCE 查看指南。检查中英文频道名、无 EPG 频道名、频道内容与节目对应、当前/未来节目时间；关闭 MCE，只有正确时输入 ok。
6. 成功批准后启用自动导入状态。完整包安装器已注册统一任务，无需单独注册 EPG。

如有错位、名称变成 Hxxxx、日期错误或其他异常，输入 no，不批准无人值守导入。不要使用 Clean Start，不要删除指南数据库，不要强行反复导入。

二、日常计划任务

本机时间 00:15、06:15、12:15、18:15 下载；取消固定每半小时检查。每时段最多三次尝试：第一次失败后10分钟、第二次失败后20分钟重试，第三次失败等待下一时段。成功即取消剩余重试；次数持久化。只在有待导入数据时每5分钟检查导入条件，不重新下载。登录后仅补最近尚未尝试的时段；统一任务使用当前管理员登录会话，不唤醒电脑。

输入/文件 SHA256 去重、进程占用检查和共享文件锁防止重复操作。同一已批准频道列表不执行 -MATCH；列表身份变化时暂停自动导入，人工核对后重新运行 enable_auto_epg.cmd。出现不确定导入时保留 inflight 并阻止自动重试。

三、脚本一览

文件: enable_auto_epg.cmd
  功能: 首次/重新批准自动导入并注册任务

文件: disable_auto_epg.cmd
  功能: 禁止自动导入并禁用计划任务，等待正在运行的任务结束

文件: install_task.cmd
  功能: 已验证后重新注册任务

文件: update.cmd
  功能: 手动下载更新，不直接导入

文件: prepare_mce.cmd
  功能: 准备和校验 MXF

文件: prepare_and_import.cmd / import_mce.cmd
  功能: 手动准备及导入，仍需检查保护和确认

文件: install_extra_update_times.cmd
  功能: 旧入口已废弃，使用单一任务

文件: auto_epg.py
  功能: 统一调度内部入口，不建议绕过 CMD 直接运行

文件: update_epg.py / prepare_mce_v20.py / import_mce_v21.py
  功能: V17/V20/V21 内部处理

文件: mxf_names.py
  功能: 真实频道名称和持久化 UID 处理

文件: align_m3u.py
  功能: 历史列表对齐辅助脚本，不能代替持久化

文件: mapping_1959.csv
  功能: 固定 1959 条频道映射

文件: source_preferences.csv / verified_backups.json
  功能: 来源优先与备用规则

文件: initial_matches.csv / id_overrides.csv
  功能: 初始匹配与 ID 覆盖数据

文件: shandong_targets.json / short_targets.json / supplement_targets.json
  功能: 针对特定频道的补充匹配目标

文件: timezone_policy.json
  功能: 时区处理规则，不是计划任务运行时区


四、英文交互提示

提示: Type YES to import, or anything else to cancel
  中文含义与处理: 确认导入；输入 yes，否则取消

提示: Type OK only if guide is correct
  中文含义与处理: 检查 MCE 并关闭后，仅正确时输入 ok

提示: Type REVIEWED to allow one manual import
  中文含义与处理: 上次结果不确定；确认检查过数据库与报告后才输入 reviewed，允许一次手动导入

提示: Unattended import authorized for current lineup
  中文含义与处理: 已批准当前列表的无人值守导入

提示: Automatic import remains disabled
  中文含义与处理: 自动导入仍禁用

提示: Live lineup changed; automatic import paused
  中文含义与处理: 列表变化，自动导入暂停

提示: Guide and lineup unchanged; no import
  中文含义与处理: 指南及列表未变，跳过导入

提示: MXF identical; import skipped
  中文含义与处理: MXF 内容相同，跳过导入

提示: Another EPG job is running
  中文含义与处理: 另一个 EPG 任务运行中，等待结束

提示: Import deferred
  中文含义与处理: 导入延迟，查看具体原因

提示: Import outcome uncertain; automatic retries blocked until manual review
  中文含义与处理: 上次结果不确定，阻止自动重试，需人工审核

提示: EPG123 returned zero
  中文含义与处理: 客户端返回 0，仍须实机验证匹配

提示: Setup incomplete
  中文含义与处理: 初始化未完成，检查 auto_epg.log 及上方错误

提示: Installed: every 30 minutes at :15/:45 and logon
  中文含义与处理: 历史版本提示；V3.1 不再注册该任务

提示: No successfully verified V20 MXF
  中文含义与处理: 没有成功校验的 V20 MXF；使用现行 prepare_mce.cmd 或 enable_auto_epg.cmd（旧提示中的脚本名可能已过时）


三个确认词不区分大小写，但仍使用英文，不输入中文“是”。EPG123 自身英文输出由第三方程序控制。

五、排查、备份及迁移

本机日志 auto_epg.log；状态 auto_epg_state.json（enabled、inflight、approved_lineup、imported_mxf 等）；诊断报告 EPG_V17_Report.zip、EPG_V20_Report.zip、EPG_V21_Report.zip。检查状态不要直接篡改 enabled/inflight 或删除校验记录。可在任务计划程序查看任务状态、上次运行及结果，但必须结合日志判断实际导入。

保留 epg/mxf_service_ids.json、最后已验证的 mce_v20/TH67_AutoMatch_V20.mxf 及 summary_v20.json、配置和频道持久化文件。旧 RC1 已导入却无 UID 注册表时需先迁移，详见 RC2 说明。不要创建空注册表绕过校验。生成文件、报告、私人订阅都不提交 Git。

EPG 源缺失或时区错误不意味着调谐器坏了。1959 条映射不是全频道覆盖承诺，无数据频道仍保留原名。“没有可用数据”可能正常。EPG123 返回 0 也不能单独证明正确。2026-12-28 用户确认 Windows 7 实机首次节目单导入成功、已人工核对并批准当前列表的无人值守导入；后续定时执行仍需核对实际日志。

如 EPG123 版本、安装路径或命令参数报错，保留完整 CMD 提示和实际依赖版本，脱敏后交给 AI 编程助手定位版本检查并针对性修改代码与测试（例如 installer/install.ps1 和 epg/import_mce_v21.py）。不要跳过导入保护，也不要提交真实 M3U 地址、访问凭据、完整日志或私人配置。详见项目主页的兼容性说明。

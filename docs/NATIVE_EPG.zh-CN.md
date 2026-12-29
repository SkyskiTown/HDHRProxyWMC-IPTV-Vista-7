# 不使用 EPG123 的原生 EPG 自动导入方案

[中文首页](../README.md) · [English](NATIVE_EPG.en.md) · [TXT](NATIVE_EPG.zh-CN.txt)

**状态：下一阶段开发计划，尚未实现，也未通过 Windows 实机测试。**

## 1. 目标与结论

保留现有 1959 条固定映射、V17 下载、V20 MXF 生成、真实频道名称、频道持久化及 Service UID；移除 epg123Client.exe 运行依赖，而不是将 EPG123 重新包装成另一个程序。

优先利用 Windows Media Center 自带的导入能力，独立实现频道关联、录制保护和导入后核验。导入数据库成功不等于节目已显示在扫描所得的电视频道上。

## 2. 现有基础

| 源码 | 已有能力 | 待完善 |
| --- | --- | --- |
| [epg/auto_epg.py](../epg/auto_epg.py) | 下载调度、哈希、共享锁、inflight、去重 | 原生导入后端；旧 Python 与任务调度 |
| [epg/import_mce_v21.py](../epg/import_mce_v21.py) | MXF/列表校验、进程检查、EPG123 调用与日志检查、重新索引 | 独立原生导入及关联验证 |
| [epg/mxf_names.py](../epg/mxf_names.py) | 真实 callSign、Service/Channel UID 持久化 | 验证新后端仍保留名称与 UID |
| [hdhr_proxy/mxf.py](../hdhr_proxy/mxf.py) | import_mxf、LoadMXF、Vista TV Pack、ReindexSearchRoot | 区分数据写入与关联成功；收紧重试保护 |
| [hdhr_proxy/vista_guide.py](../hdhr_proxy/vista_guide.py) | 原版 Vista XML 与辅助程序调用 | 适配现有映射及旧指南存储 |
| [vista_helper/VistaGuideImport.cs](../vista_helper/VistaGuideImport.cs) | 使用系统 ehepg 类型加载旧 XML | Vista 实机验证、录制保护和关联验证 |

V21 目前使用 EPG123 Client 的 -I、按需 -MATCH，并读取新客户端日志。不能只替换 EXE 名称就认为依赖已移除。

## 3. 技术路线比较

| 方案 | 能力及风险 | 建议 |
| --- | --- | --- |
| 系统 LoadMXF.exe | 微软 Windows 7 文档说明 MXF 导入及目标存储选择；首次频道关联不保证 | 先验证已关联频道的原生更新 |
| 原生导入 + 独立小型关联辅助程序 | 借助系统 MCE 程序集读取/管理关联；内部接口随版本变化 | 推荐完整方案，不引入 EPG123 二进制 |
| 直接编辑数据库 | 可能破坏数据关系、录制计划、索引和恢复 | 不采用 |
| ATSC PSIP EIT/ETT 随流 EPG | 需实现事件表、时钟、循环发送、容量策略；未调谐频道的采集行为待验证 | 独立备选研究 |
| 原版 Vista ehepg | 旧指南格式不同，已有辅助程序为起点 | 单独开发测试 |

微软 Windows 7 指南格式文档明确说明原生导入和持久化 UID 的更新语义。下列命令**仅为技术分析示例，不是当前 RC2 可直接部署的替代命令**：

~~~bat
"%WINDIR%\ehome\LoadMXF.exe" -i "C:\HDHRProxy\epg\mce_v20\TH67_AutoMatch_V20.mxf"
~~~

如果系统具有相应任务，可以请求重新索引：

~~~bat
schtasks.exe /run /tn "\Microsoft\Windows\Media Center\ReindexSearchRoot"
~~~

重新索引使指南可搜索，却不能证明频道关联及节目内容正确。公开 EPG SDK 主要用于读取，不能假定有跨版本稳定的写入/关联 API。历史案例中也曾出现 MXF 已写入但节目未在 MCE 显示的情况。

## 4. 独立导入后端设计

建议先增加显式选择的实验后端，保留现有默认行为。以下仅为设计，不是已实现功能。

1. 预检查 MCE 实际版本、目标存储、系统程序集和加载器，校验管理员权限、MXF、有效节目时段、当前调谐器列表身份。
2. 独立只读探测 MCE 实际频道关联和录制状态。检查正在录制、即将开始的录制及其他导入任务，不能仅凭 ehshell.exe 是否关闭判断。不得强制停止录制服务。
3. 备份并记录导入前快照：频道列表、可播放频道、名称、Service UID、Channel UID、关联和录制计划。共享现有锁，在实际写入前保存 inflight。
4. 调用原生加载器。Windows 7+ 先验证默认存储；Vista TV Pack 必须明确目标存储；原版 Vista 使用专用 XML/ehepg。结果不确定时，不自动更换存储重复尝试。
5. 对比导入前后实际关联。首次或列表变化时，只关联本项目身份明确的虚拟频道；联合核验 DeviceID、扫描身份、频率、节目号和虚拟号码，不仅按名称猜测；不操作无关调谐器。
6. 已批准且未改变的列表只更新节目数据，尽量不重建关联。保留名称、UID、频道号码、录制计划；无 EPG 频道仍可播放。
7. 请求重新索引并读取 MCE 数据，核验节目、关联、名称和录制计划。返回码和日志是辅助证据。无法核验则保留 inflight，暂停自动导入并人工审核。恢复备份须经明确授权，不自动清库。

通过验收后才接入现有单一计划任务（每日四次下载，每 30 分钟检查）。不得并行运行原生及 EPG123 导入。旧版 Python API 和任务注册另行适配，取消 EPG123 不会自动解决旧系统 Python 兼容问题。

## 5. 系统验证计划

| 系统 | 原生路线 | 状态 |
| --- | --- | --- |
| Vista SP2 原版 | ehepg XML + 现有 Vista helper | 待实机验证 |
| Vista SP2 + TV Pack 2008 | LoadMXF + 确认 mcepg 存储 | 待验证 |
| Windows 7 SP1 | LoadMXF + 本机关联辅助 | 优先原生平台测试 |
| Windows 8.0 / 8.1 | 原生 MCE LoadMXF 与本机关联辅助 | 分别验证程序集与调度 |
| Windows 10 / 11 | 社区 MCE 的加载器及对应程序集 | 按移植版本验证；Win11 有 EPG123 对照基线 |

## 6. 实施顺序及验收

- 阶段 A：备份隔离测试环境，用少量真实频道证明无需启动 EPG123 就能更新已关联频道。
- 阶段 B：在从未安装 EPG123 的全新 MCE 环境中验证首次导入及自动关联；核对中英文名称、无 EPG 频道、频道号码与录制计划。
- 阶段 C：测试重复导入、节目变更、频道重排/删除/恢复/新增、失败中断、正在录制和即将录制。结果不确定时不重复写数据库。
- 阶段 D：逐系统完成全新部署、定时更新、登录补查、互斥和恢复测试。通过后才考虑原生后端默认启用，以及从必需软件清单移除 EPG123。

**必须在完全没有 EPG123 的系统中验证。** 已由 EPG123 建立过关联的环境只能证明增量更新，不能证明首次自动关联。

## 7. 参考资料

- [Microsoft：Windows Media Center Guide Listings Format](https://learn.microsoft.com/en-us/previous-versions/windows/desktop/windows-media-center-sdk-technical-articles/dd776338%28v%3Dmsdn.10%29)
- [Microsoft：Electronic Program Guide SDK](https://learn.microsoft.com/en-us/previous-versions/windows/desktop/windows-media-center-sdk/bb189103%28v%3Dmsdn.10%29)
- [Microsoft Q&A：原生导入后频道未显示的历史案例](https://learn.microsoft.com/en-us/answers/questions/2471732/import-windows-media-center-7-epg-by-using-loadmxf)
- [EPG123 1.8.4.4 Client 操作流程（行为对照）](https://github.com/garyan2/epg123/blob/1.8.4.4/src/epg123Client/Program.cs)
- [EPG123 1.8.4.4 Lineup 关联管理（行为对照）](https://github.com/garyan2/epg123/blob/1.8.4.4/src/GaRyan2.WmcUtilities/WmcLineups.cs)

RC2 已验证的导入路径保持不变。未来独立实现须遵守相关授权，不复制第三方实现或分发系统 DLL。

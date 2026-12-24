# 2026-12-24 代码质量与 Fork 审计（第一轮修复候选）

## 基线及范围

公开仓库 main，提交 8b0b869b774d7ae16a9a811550b11b4ec64a2b9e。
通过 GitHub 获取全部 72 个文件，并逐一核对 Git blob SHA-1；主程序 + hdhr_proxy 模块约 9,448 行。未接触私有 Enhanced 仓库、私人订阅源和真实凭据。实验分支亦获取了完整文件快照（akra 80、EPG 110），含 EPG 映射文件。历史 sanitized-migration 仅用于差异盘点，未对其单独执行程序测试。

本轮以主分支实际代码及现有测试、针对性静态检查、故障重现、合成媒体/回环网络测试为主，非全路径形式化验证。不是“无漏洞”证明；C# helper 的 Windows 调用、Windows 注册表和安装脚本在本机不能执行，二进制只核对哈希，未逆向。未测试真实网络电视源或 WMC 客户端。

## 测试结果（Linux / CPython 3.12.16 / FFmpeg 7.1.6）

| 版本 | 总数 | 成功 | 跳过 | 失败 |
|---|---:|---:|---:|---:|
| main 原始快照 | 147 | 146 | 1 | 0 |
| 第一组新增审计用例，修复前 | 12 | 0 | 0 | 12（11 failure + 1 error） |
| 本候选，全部单元与集成测试 | 164 | 163 | 1 | 0 |
| experimental/akra3523-integration, 3ecbb75 | 168 | 167 | 1 | 0 |
| experimental/epg-automation, c6a9bf3 | 177 | 175 | 2 | 0 |

跳过项为 Windows 特有 Socket 句柄清理；EPG 分支另跳过 Windows NLS API。
三个分支 Python 源码均通过 Python 3.6 语法解析（不是旧解释器实际运行）。候选执行 compileall 成功。实际媒体测试：本地生成视频与静音信号，legacy UDP 命令输出 4,782,532 字节 MPEG-TS，HTTP 生成器输出 4,878,412 字节；FFprobe 证实 MPEG-2/AC3。HTTP 路径单独复现原版同类本地输入零字节，修正后成功。完整进程回环 smoke (tools/audit_e2e_smoke.py)：实际运行 main.py，UDP 发现请求及回复、TCP 65001 连接、HTTP lineup 及 stream、稳定布局文件生成、MPEG-2/AC3 探测均通过，SIGTERM 退出码 0。未验证 TCP 控制命令全过程或实际 WMC 录制。

复现命令（工作区须无另一个 HDHR 服务占用端口）：

    python -m unittest discover -s tests -v
    python -m compileall -q main.py runtime_common.py hdhr_proxy epg tests tools channel_list
    PYTHONPATH=. python tools/ffmpeg_compat_smoke.py ffmpeg ffprobe
    PYTHONPATH=. python tools/audit_e2e_smoke.py

## 关键修正

| 组件 | 发现及处理 |
|---|---|
| config.py | 默认嵌套字典跨实例共享；深复制。拒绝小数及无限数值作为整数。 |
| main.py | 显式 XMLTV 本地/网络参数覆盖另一路；关键 discovery 绑定失败返回非零；无有效、匹配节目时拒绝自动导入。 |
| mxf.py | 仅合法、正向节目时段参与新鲜度检查；无效时区不使生成中断。 |
| m3u_parser.py | 含引号及逗号属性的 EXTINF 正确解析；重定向后相对 URL 基准正确；M3U 下载常规日志隐藏 URL 路径/凭据。 |
| http_server.py | 隔离监听器实例的频道/缓存/并发配额；停止时标记活动流；兼容 tuning XML 和尾部编码 NUL；Logo 仅网络 URL，限制可接受栅格 MIME/大小、防浏览器 MIME 嗅探。拒绝 SVG、HTML 等主动内容，部分供应商 Logo 可能不再显示。 |
| discovery.py | TVCT 每节满足单 TS 包容量并 CRC 验证；PSIP 数据报补齐 1316 字节，保留现有稳定布局；Vista 中继验证 HTTPS，仅显式 vista_insecure_tls 可关闭（兼容性例外，有安全风险）。 |
| streamer.py | HTTP 路径局部输入不传网络专用参数；不按扩展名盲目透传 TS、不强制直拷视频；按编解码配置处理（仅探测兼容 H.264 可直拷），HLS 禁 EOF 循环重连，限制缓存数量，关闭子进程管道。 |

本轮未改变持久频道布局版本、已分配频道号、设备 ID、默认 RF 池、第三方数据、实验分支或发布包。原有稳定布局（包括大名单、重启、URL 更新、映射冲突等）测试仍通过。

## 上游和所有可见 Fork

GitHub 网络 metadata：根仓库 [jns630](https://github.com/jns630/HDHRProxyWMC-IPTV-Vista-7)，共 5 个 Fork（含本仓库）；名称搜索返回全部 6 个仓库。读取每个 repo 的 parent/source、默认分支、所有列出的分支和差异。比较基线 3806efd（本 Fork 继承点）。

| 仓库 / 分支 | 独有差异与处置 |
|---|---|
| jns630/main (5d29ba5) | 比基线前进 2 提交，12/17 合入 PR #11 (cbladeOfficial)。JioTV-Go、ATSC 扫描、tuning XML、XMLTV EPG123、发现报文。候选已独立适配 tuning XML、编码 NUL 路径、TVCT 小节及 PSIP padding、HTTP HLS EOF 行为。 |
| DestoryG/main (37a7fde) | 两个分歧提交：EPG123 无调谐器处理（main 已独立适配）及示例配置（不用替换本地参数）。 |
| eden-chen3/main (3806efd) | 与继承基线同代码；无独有提交。 |
| cbladeOfficial/main (3806efd) | 与继承基线相同；fix/jiotv-wmc-epg123 (1eb7f0d) 已进入 jns630/main，不重复合并。 |
| akra3523/main (bbe164b) | DestoryG 的下游、根仓库的二级 Fork。继承上述两个提交，另 2 个独有提交：Tvheadend 直接 TS、MHEG-5 DSM-CC、DVB EIT 注入、鉴权。XMLTV 鉴权已部分独立适配；原始 TS/MHEG-5/EIT 位于本仓库 experimental/akra3523-integration，单测通过但暂不合主分支。 |
| agent/fix-ffmpeg-compatibility (efe078b) | 原作者、eden 和 cblade 均有此相同旧分支；相对 3806efd 落后 36，无独有提交。 |
| SkyskiTown/experimental/epg-automation | 1959 条 EPG 映射、多源下载、调度等，尚未合 main；避免将私人配置或订阅数据迁入 main。 |
| SkyskiTown/sanitized-migration | 历史迁移基线；不是日常发布分支。 |

候选不直接复制上游补丁：根及可见 Fork 未提供明确 GitHub license 声明，延续已有来源注明及独立适配策略；额外代码的再分发许可需要确认。网络中已发现二级 Fork 且其 forks_count 为 0；无法排除更名、脱离 Fork 网络、私有仓库等未被搜索识别的项目。

### 延后合并的上游功能

- JioTV-Go: 不直接将所有形似 /live/mpd/ 的 DASH URL 改写成 HLS；仅对明确支持的 provider/显式配置开发后再用真实合法源验收。
- ATSC 扩展 RF 池：上游超过 736 频道使用 2-69 RF；与本仓库稳定布局签名和已存在 14-59 RF 映射冲突，且 1959 频道仍超过 68*16。先设计版本化迁移、模拟老用户升级、保持原频道号及真实 Vista/7 扫描。不可覆盖原 channel_layout.json。 
- XMLTV 的 LCN/logo/stub 增强有价值，但需要避免相同 XMLTV id/多个 guide number、无匹配情况下导入行为变化；本轮仅修导入保护，未新增 stub。
- Discovery 不带 NUL 的 URL TLV：可能提高某些客户端兼容性，涉及协议和旧客户端，保留现有行为待真实 WMC/HDHR 测试。
- 不合并上游二进制、订阅链接、个人配置以及不需要的发布构建脚本。

源链接：
- https://github.com/jns630/HDHRProxyWMC-IPTV-Vista-7/pull/11
- https://github.com/cbladeOfficial/HDHRProxyWMC-IPTV-Vista-7/commit/1eb7f0df02f61461e25ac8cdd8cd70111e24d63a
- https://github.com/DestoryG/HDHRProxyWMC-IPTV-Vista-7/commit/272880918ef1408de107c260bbb5a91f808b7d13
- https://github.com/akra3523/HDHRProxyWMC-IPTV-Vista-7/commit/bbe164bfb7cce60555ea9f2a2fd4f99d8de59db5

## 未解决 / 待验证项目（不能视为通过）

- 网络控制/HTTP 调谐器配额分开、默认监听所有接口，局域网无认证，TCP/UDP 控制并发、连接/资源限制与目标地址策略需专门审计；当前不建议暴露公网。
- 用户配置的频道/图片/媒体源是受信输入：HTTP 转向、LAN/private URL 策略、FFmpeg 允许协议、下载大小/解压上限、进程错误后退避及日志凭据屏蔽需整体治理。部分调试日志及 FFmpeg stderr 仍可能含订阅 URL；不应公开运行日志。
- HLS 长时运行、relay token/cache 生命周期、切台停止、上游断流自动恢复、HTTP/legacy 总并发以及磁盘/内存占用需长时压力测试；停止标记不等于能立即打断阻塞读取。
- 旧版 FFmpeg 的参数能力检测、4.7/4.10/4.11/4.12 既有表现、音画同步和硬件编码需逐版本、逐协议真实验证；当前仅本地 7.1.6。HTTP 视频直拷失败后的重编码回退仍待完善。
- main 的 M3U 配置仅接受单个来源；EPG 批量调度位于实验分支，不可把它当作 main 已有功能。安装脚本只在缺失配置时复制例子，不代表自动恢复原订阅。
- Windows 真实环境：Vista / Win7 的 HDHR Setup、频道扫描、连续切台、多调谐、录制、EPG123/loadmxf、TV Pack/原版 Vista guide 导入，以及 x86/x64 的 C# helper/注册表/PowerShell 服务均须核验；本机不足以代替。
- Basic 有已有测试，Digest 服务端 challenge 仍待实际验证。大批量 XMLTV、EPG 导入原子性/备份与异常恢复未全面验证。
- 此轮是候选补丁，未发布、未替换 main。后续在现有分支上逐模块补齐测试覆盖、回放真实授权输入，并在 Windows 环境完成验收后再合入。 

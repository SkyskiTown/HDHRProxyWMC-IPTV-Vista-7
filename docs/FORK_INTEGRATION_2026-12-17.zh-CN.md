# 截至 2026-12-17 的 Fork 整合（2026-12-24 候选）

范围：公开 SkyskiTown/HDHRProxyWMC-IPTV-Vista-7。根仓库 jns630 及 GitHub
网络其余 5 个 Fork（包含本仓库和 DestoryG 的二级 Fork akra3523）。
本仓库两个现存实验分支亦纳入整合；未触及 Enhanced 私密仓库。
第一轮 [完整范围与审计](CODE_AUDIT_2026-12-24.zh-CN.md) 保留原始结论，
以下为后续改写，不应将第一轮的“暂未整合”视为当前候选状态。

| 仓库/分支 | 截止点 | 处置 |
|---|---|---|
| jns630/main | 5d29ba5 (12-17) | PR #11（cblade 的 1eb7f0d）功能独立适配 |
| jns630/agent/fix-ffmpeg-compatibility、eden、cblade 同名分支 | efe078b | 已是继承历史，无新增 |
| DestoryG/main | 37a7fde (11-19) | EPG123 修复已存在；不覆盖示例之外的用户配置 |
| eden-chen3/main、cbladeOfficial/main | 3806efd | 无独有代码 |
| cbladeOfficial/fix/jiotv-wmc-epg123 | 1eb7f0d (12-13) | 已归入 jns630 12-17，不重复合入 |
| akra3523/main | bbe164b (12-05) | 通过本库既有 experimental/akra3523-integration（3ecbb75）三方合并 |
| SkyskiTown/experimental/epg-automation | c6a9bf3 | 固定 EPG 更新、审核导入、调度与数据恢复 |
| SkyskiTown/sanitized-migration | 67941fc | 已继承的历史迁移，不再合入 |

确认两条本仓库实验分支保留在原处。保留 Git 历史和来源归属；原作者 Fork 没有明确再分发许可证，当前仅在既有公开 Fork 内整合，不发布独立 Release 或 EXE。未找到额外 GitHub 网络外独立衍生项目，不能保证不可见或改名的项目不存在。

## 实际修改
- 原有 ATSC 转码保持默认；DVB-T 原始 TS、MHEG-5 DSM-CC、EIT、TS PSI 探测及认证为显式启用。合并时消解 discovery/http/streamer/main 等冲突，保留上一轮 TLS、编解码、超时和进程清理修复。
- Discovery URL/auth TLV 使用长度定界、无尾 NUL；TCP GETSET 字符串仍保留旧协议 NUL。
- XMLTV HTTP 导出补充 LCN、可选无节目频道；保留真实匹配集与原过滤 XML，stub 不参与匹配、节目有效期及 MXF。仅在存在实际匹配时增加 stub。未将私人 logo URL 自动插入 stub。
- 以显式配置 atsc_expand_rf 开启 68 RF 池（14–59、60–69、2–13），首次超过 736 频道启用；已有 V1 原位升级、旧频道号、频率、节目号及 call sign 不变。V2 持久化扩展池，名单缩小也不丢保留位。旧布局密集分配不会自动重排；超过 1088 即使扩展仍不能保证每 RF 16 节目，1959 为 29、2539 为 38，新布局实测。真实 WMC 可能不扫描全部扩展频段，默认关闭。
- JioTV-Go 精确 URL 重写显式开启，保留 query，不全局替换 DASH。
- 额外 m3u_files/m3u_urls 保持旧配置优先级与声明顺序，来源异常停止启动；不静默移除频道、不改写真实配置。固定 EPG 工具不等于任意多列表自动映射。
- 固定 1959 条 EPG 数据及脚本已迁入；映射隐私检查只接受已有 EPG guide URL，未迁入订阅列表、凭据、生成 XML/MXF、日志、二进制。固定 EPG 需完整仓库；通用 ZIP 继续排除固定映射及自动化套件。
- 修复 FFmpeg 启动失败未关闭 log 文件；保留历史风险提示（FFmpeg stderr 可能含私密 URL，日志不能公开）。

## 本地回归
Linux CPython 3.12 / FFmpeg 7.1.6：
- 原候选 164 项；三方 AKRA 合并后 185（184 pass/1 skip），再合 EPG 后 215（213 pass/2 skip），新增 6 个用例后 221（219 pass/2 skip/0 fail）。
- 6 个新测试覆盖 RF 736、737、1052、1088、1089、1959、2539 数量边界；V1→V2 原频道完整保持、重启、逆序、缩表/恢复；Discovery 报文；XMLTV stub 与 LCN 分离；多源顺序、失败及选择性 JioTV 改写。
- 实际主进程回环 HTTP/UDP/TCP smoke 成功，MPEG-2/AC3 4,878,412 字节且优雅退出 0；FFmpeg UDP 路径 4,782,532 字节及 HTTP 路径实流均经 FFprobe 验证。
- Windows NLS、Windows Socket 句柄两个项目在 Linux 跳过；真实 Vista / Windows 7 WMC、实际 Tvheadend/付费源、JioTV-Go、录制和数据库写入没有执行。CI 对新提交需重新运行，旧 CI 成功不代表合并后通过。
- 不宣称没有 Bug：真实直播长时运行、DVB-T EIT/DSM-CC 互操作、旧 WMC RF 扫描、真实 EPG 导入需实机验收。公网访问风险、日志私密性、资源限额等第一轮未解决事项仍适用。

参考：原作者 https://github.com/jns630/HDHRProxyWMC-IPTV-Vista-7/pull/11 ；
akra3523 https://github.com/akra3523/HDHRProxyWMC-IPTV-Vista-7/commit/bbe164bfb7cce60555ea9f2a2fd4f99d8de59db5 ；
本仓库两个实验分支及第一轮审计报告。

# 第三方 Fork 审查（2026-12-08）

上游基线：jns630/HDHRProxyWMC-IPTV-Vista-7，3806efd（build-3806efd）。

- DestoryG：272880918ef1408de107c260bbb5a91f808b7d13，EPG123 无调谐器时应停止导入回退和重建索引。本项目按该行为独立适配，保留原有正常导入及其他错误回退。
- eden-chen3：main 与上游相同；agent/fix-ffmpeg-compatibility 落后上游 36 个提交，无独有提交，不合入。
- akra3523：638e2588e5a0991b73370955bc2d6263912d196c、bbe164bfb7cce60555ea9f2a2fd4f99d8de59db5。审查 Tvheadend 鉴权及 DVB-T/MHEG-5/原始 TS/EIT。先按需求独立实现 XMLTV Basic/Digest challenge 鉴权（不主动附加认证头、不强制绕过系统代理、隐藏 URL 凭据和查询参数的常规日志），保持原有无鉴权加载路径。Basic 的本地 HTTP challenge/gzip 有测试，Digest 仅启用标准库 handler，尚未实测服务端 challenge。HTTP Basic 无传输加密，优先使用 HTTPS。
- 不直接合并 DVB-T 原始 TS 透传、DSM-CC MHEG-5 数据改写、EIT 实时注入、启动时探测等大范围代码：需要独立审查、合成 TS 及真实 DVB-T/WMC 验证，并须保持 ATSC 默认路径不变。对方 EIT 默认启用、启动失败处理和代理绕过策略不直接引入。
- 不迁入第三方示例来源、频道配置、README、构建产物、Release 流程或个人数据。

参考：https://github.com/DestoryG/HDHRProxyWMC-IPTV-Vista-7/commit/272880918ef1408de107c260bbb5a91f808b7d13
参考：https://github.com/akra3523/HDHRProxyWMC-IPTV-Vista-7/commit/bbe164bfb7cce60555ea9f2a2fd4f99d8de59db5

上游未提供明确许可证；本次按公开行为需求实现小范围改进，保留来源说明，尚未确认第三方代码再分发许可。原始第三方代码未整文件复制。实机未验证，不自动发布。

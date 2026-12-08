# akra3523 实验集成（待测试）

本分支是 GitHub 平台内的 Fork 实验合并，不是正式发行版。原作者 jns630 和 akra3523 的项目目前没有明确再分发许可证；保留两方 Git 提交历史，不发布独立 Release 或 EXE。

- 基线：ad99c4ac2c60b82f802a90b04ee6384a2eb49a7e
- 对方：bbe164bfb7cce60555ea9f2a2fd4f99d8de59db5
- 目标：Tvheadend、DVB-T 原始 MPEG-TS、DSM-CC/MHEG-5、EIT 实时注入。
- 保留原有频道稳定布局、EPG123 无调谐器处理、XMLTV challenge 鉴权、旧 FFmpeg 参数适配及启动脚本。
- 默认 ATSC、raw_ts_passthrough=false、probe_ts_on_startup=false、dvb_eit_enabled=false；仅在单独测试配置中启用所需功能。
- DVB-T 测试：tuner_type 设为 dvbt，按需将 raw_ts_passthrough、probe_ts_on_startup、dvb_eit_enabled 设为 true；使用自己的授权直播源与 XMLTV。不要上传私有配置或凭据。
- 移除 Python 3.6 不支持的 future annotations，兼容测试 HTTPServer，新增 HTTP 流鉴权采用 Basic/Digest challenge，尊重系统代理；不要将明文 HTTP 当成安全传输。
- 未迁入对方示例直播列表及配置。原有稳定版本、私人仓库不变。
- 自动测试仅验证代码与解释器兼容性，Windows Vista/7/8/8.1 + WMC、DVB-T、MHEG-5 和真实 Tvheadend 仍需要实机验收。

来源：https://github.com/akra3523/HDHRProxyWMC-IPTV-Vista-7/commit/638e2588e5a0991b73370955bc2d6263912d196c
来源：https://github.com/akra3523/HDHRProxyWMC-IPTV-Vista-7/commit/bbe164bfb7cce60555ea9f2a2fd4f99d8de59db5

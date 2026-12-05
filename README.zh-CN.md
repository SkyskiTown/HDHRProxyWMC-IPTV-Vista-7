# Virtual HDHomeRun Proxy for IPTV and Windows Media Center (Tvheadend + MHEG-5 分支)

[English](README.md) | **简体中文**

本仓库 Fork 自 [jns630/HDHRProxyWMC-IPTV-Vista-7](https://github.com/jns630/HDHRProxyWMC-IPTV-Vista-7)，在原有虚拟 HDHomeRun 代理（支持 Vista / Windows 7+ Windows Media Center、SSDP/HDHomeRun 发现控制、XMLTV/MXF 节目表等）基础上，重点扩展了 **Tvheadend（TVH）原生 MPEG-TS 透传与 DVB-T MHEG-5 互动电视** 能力。

---

## 本分支新增核心能力

- **DVB-T 原生 TS 直传（`raw_ts_passthrough: true`）**
  - 配合 Tvheadend `?profile=pass` 输出，不经 `ffmpeg` 转码，直接保留原始音视频、字幕、EIT 节目信息以及 DSM-CC 数据广播 PID（`stream_type=0x0B`，`data_broadcast_id=0x0106`）。
- **直播流 SI/PSI 实时对齐与 DVB-T EIT (`PID 0x0012`) 注入（[dvb_eit.py](hdhr_proxy/dvb_eit.py)）**
  - 在虚拟 RF 频点分配与透传过程中实时对齐 `PAT`、`PMT`、`NIT`、`SDT`、`EIT` 中的 `TSID`、`OriginalNetworkID`（如 `0x7ffe`）与 `ProgramNumber`（SID），确保 WMC 扫台、EPG 匹配及 `dvb://<onid>..<sid>` 互动服务定位正常。
  - 当配置了 `xmltv_url` / `xmltv_file`（如 Tvheadend 的 `/xmltv/channels`）时，代理自动拉取并定时刷新 XMLTV 节目单，按标准 DVB-T `EIT`（`0x4E/0x50/0x51` 现播与节目表 + `0x4F/0x60/0x61` 跨台节目表，UTF-16BE `\x11` 编码）注入 `PID 0x0012`，即使 TVH `?profile=pass` 单频道流未携带广播 EIT 也能在 WMC 中实时看到 EPG（可用 `"dvb_eit_enabled": false` 或 `--no-dvb-eit` 关闭）。
- **MHEG-5 香港按键寄存器兼容映射（[dsmcc.py](hdhr_proxy/dsmcc.py)）**
  - WMC 自带 `MhegVM.dll` 仅按英国 Freeview 规范识别 `InputEventRegister = 3 / 4 / 5`；遇到香港互动电视常用的 `14 (0x0e)` / `13 (0x0d)` 会导致数字与导航键被拒收。
  - 代理自动从 `PMT` 识别 `stream_type=0x0B` PID，并在透传 DSM-CC `DII`/`DDB` 时实时将 `[C51]` 映射为 `0x0e -> 0x04`、`0x0d -> 0x05`，同步重算 `DII` 模块长度与段 `CRC-32`。
- **HTTP Basic / Digest 鉴权与内网/CGNAT 直连优化**
  - 支持直接解析带 `http://user:pass@host:9981/...` 凭据的 Tvheadend 地址（含 Digest 认证），并对私网及 CGNAT（如 Tailscale `100.64.0.0/10`）地址自动绕过系统 HTTP 代理。

---

## 快速上手（Tvheadend + WMC）

### 1. Tvheadend 侧准备
- 确认使用 **`pass`（Pass-through）** 流配置文件输出原始 MPEG-TS（如 `/stream/channelid/<id>?profile=pass`），不要在 TVH 侧转码或剥离数据 PID。
- 确保所使用的 TVH 账号具备访问流接口及（如需 EPG）`/xmltv/channels` 的权限。

### 2. 复制并填写示例配置与播放列表
1. 复制 [config.tvh-mheg5.example.json](config.tvh-mheg5.example.json) 为本地 `config.json`（已默认在 `.gitignore` 中忽略）：
   ```json
   {
     "device_id": "104FFFF1",
     "device_name": "TVH MHEG5 Proxy",
     "model_number": "HDHR4-2DT",
     "tuner_count": 1,
     "tuner_type": "dvbt",
     "dvb_first_channel": 76,
     "dvb_last_channel": 99,
     "dvb_bandwidth": 8,
     "dvb_start_frequency": 474000000,
     "http_port": 5004,
     "listen_ip": "0.0.0.0",
     "ffmpeg_enabled": false,
     "raw_ts_passthrough": true,
     "probe_ts_on_startup": false,
     "dvb_eit_enabled": true,
     "xmltv_url": "http://USER:PASSWORD@TVH_HOST:9981/xmltv/channels",
     "m3u_file": "playlists/tvh_mheg5.example.m3u"
   }
   ```
2. 参考 [playlists/tvh_mheg5.example.m3u](playlists/tvh_mheg5.example.m3u) 填入你自己的 Tvheadend 服务器地址、账号密码与频道 URL：
   ```m3u
   #EXTM3U
   #EXTINF:-1 tvg-id="channel_83" tvg-chno="83" physical-channel="83" original-network-id="0x7ffe" program-number="83" pmt-pid="830" video-pid="831" audio-pid="832" extra-pids="833;834;1001",無綫新聞台
   http://USER:PASSWORD@TVH_HOST:9981/stream/channelid/CHANNEL_ID_83?profile=pass
   ```
   - `physical-channel`：分配给该频道的虚拟 DVB-T 物理频道号（需落在 `dvb_first_channel`–`dvb_last_channel` 范围内）。
   - `original-network-id`：原始网络 ID（例如香港广播常用 `0x7ffe`），用于匹配 MHEG-5 中的 `dvb://<onid>..<sid>` 服务校验。
   - `program-number`：节目号（SID）。
   - `pmt-pid` / `video-pid` / `audio-pid` / `extra-pids`：可选静态 PID（例如 `1001` 为 DSM-CC MHEG-5 PID）；若不确定可开启 `"probe_ts_on_startup": true` 在启动时自动探测。

### 3. 启动代理并在 WMC 扫台
```powershell
python main.py --config config.json
```
- 首次启动会在当前目录生成 `.reg` 注册表默认值文件；如果 WMC 尚未识别虚拟 HDHomeRun DVB-T 调谐器，请按日志提示以管理员身份导入生成的注册表文件或检查 `HDHomeRun Setup`，再在 Windows Media Center 中执行 DVB-T 扫台。

---

## Windows Media Center 使用与限制说明

- **在 MHEG-5 互动页面中输入数字**：
  - 按互动按钮或颜色键调出 MHEG-5 页面后，请将 Windows 输入法切换为**英文/半角状态**（避免中文输入法拦截按键发送 `VK_PROCESSKEY (229)`），直接按**主键盘 `0–9`** 或**开启 `NumLock` 的小键盘 `0–9`**，不要附带 `Ctrl` / `Alt` / `Shift` 修饰键；`Enter` 确认、`Esc` 退出。
- **关于中文显示（系统级引擎限制）**：
  - WMC 自带的 `MhegVM.dll`（源于英国 Freeview 引擎）未调用 Windows GDI/DirectWrite 中文字体绘制接口，动态文本仅支持内嵌的 `Tiresias Screenfont v7.51` 欧文点阵字库。
  - 因此以 **PNG 整图**形式下发的中文画面（例如新闻提要、天气、菜单背景）可正常清晰显示；而以**动态纯文本**形式下发的中文（如股票实时检索中的中文股票名）受限于 `MhegVM.dll` 字库本身，在 WMC 中无法画出汉字字形，仅能正常显示代码与价格数字。

---

## 开发与测试

```powershell
python -m unittest discover -s tests
```

详细英文配置项、CLI 参数、EPG/MXF 导入与 Nuitka 打包说明请参阅 [README.md](README.md)。

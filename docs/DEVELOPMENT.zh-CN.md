# 开发、维护脚本与打包（简体中文）

[中文主页](../README.zh-CN.md) | [上游维护](../UPSTREAM.zh-CN.md) | [英文参考](../README.upstream.md)

## 开发及测试

开发在 develop，main 保留稳定快照，合并前核对回归与 Windows 实机。核心运行时使用标准库；requirements.txt 为运行环境说明，pywin32 是可选 Windows 服务支持。现代集成 EPG 与 start.cmd 要求 Python 3.9+，Vista 的 Python 3.6 路径只作为旧兼容目标。

```powershell
python -m compileall main.py hdhr_proxy epg
python -m unittest discover -s tests -v
python main.py --config config.json
```

测试覆盖配置、M3U/XMLTV、HTTP、控制发现、硬件、流处理、指南与频道持久化。模拟测试不代表真实显卡、Windows 服务、计划任务与 MCE 全部兼容。现行测试记录见 RC2；本次文档修改不声称重新运行测试。

| 模块 | 职责 |
| --- | --- |
| main.py / config.py | 入口、CLI、配置校验、启动 |
| m3u_parser.py / channel_layout.py / tuner_types.py | 列表、频道分配与频率标准 |
| discovery.py | SSDP/HDHR 发现、控制、调谐器 UDP 传输及 PSIP |
| http_server.py / http_utils.py / streamer.py | HTTP 与流处理 |
| hardware.py / probe.py | 编码器检测与 FFprobe |
| xmltv.py / guide_match.py / mxf.py / vista_guide.py | 原生指南、匹配及 MXF |
| parent_watchdog.py | 打包进程看护 |
| epg/ | 集成 EPG，详见中文 EPG 指南 |

## Windows 辅助脚本

仅在确有需求、管理员权限并已备份系统设置后运行。普通播放不要反复调用。

| 文件 | 用途 |
| --- | --- |
| add_virtual_wmc_tuners.ps1 | 添加虚拟 WMC 调谐器辅助 |
| fix_virtual_hdhr_registry.ps1 | 修复虚拟 HDHR 注册表配置 |
| prefer_virtual_wmc_tuners.ps1 | WMC 调谐器优先设置 |
| register_virtual_bda_filters.ps1 | 虚拟 BDA 筛选器注册 |
| repair_hdhr_port.ps1 | 特定 UDP 65001 端口冲突修复 |
| run_proxy_vista_py36.bat | 旧 Vista Python 3.6 启动 |
| start.cmd / run_proxy_wmc.bat | 现代集成源码启动 |
| collect.cmd | 收集诊断报告 |
| build_nuitka.ps1 | Nuitka 打包 |
| tools/package_build.py | 构建打包辅助 |
| *.spec | 旧打包配置参考 |

上游会尝试写入 HKLM\SOFTWARE\Silicondust\HDHomeRun\Tuners 及 WOW6432Node 对应路径；失败时可能生成 .reg 供管理员审查。原生辅助脚本不应当代替已有正常调谐器配置。

## Nuitka 打包

独立目录通常更易排查；单文件会解包，父进程退出时 watchdog 尝试停止子进程。FFmpeg/FFprobe 外置，实际 config.json 不提交。先安装适合 Python 版本的 Nuitka、编译器，保留 Vista 指南辅助程序 vista_helper/bin/HDHRProxyWMC-VistaGuideImport.exe。

```powershell
.\build_nuitka.ps1 -Mode standalone -OutputDir nuitka-build
.\build_nuitka.ps1 -Mode onefile -OutputDir nuitka-build-onefile
.\build_nuitka.ps1 -Python "C:\Python36-32\python.exe" -Mode onefile -OutputDir dist-nuitka-vista-x86 -OutputName HDHRProxyWMC-IPTV-vista-x86.exe -UacAdmin
```

参数：Python 指定解释器，Mode 为 standalone/onefile，OutputDir/OutputName 指定输出，UacAdmin 请求管理员权限，Compiler 指定编译器参数，RemoveOutput 清理构建中间输出。Vista x86 需要兼容 Python 3.6 的 Nuitka 版本；现代 RC2 的完整打包、旧系统兼容性与持久化路径仍需实机验证。Nuitka 主代理可执行文件不等于包含 EPG 的完整部署，EPG 仍依赖 Python 脚本和 EPG123。

## GitHub Actions 与版本

.github/workflows/regression.yml 为现有回归测试工作流；.github/workflows/nuitka-onefile-release.yml 当前只允许手动 workflow_dispatch，历史 README 中每日自动构建描述已过时。手动构建前核实权限、目标版本及发布范围；不要自动发布私人配置或未授权二进制。保留上游原文和参考补丁，修复已集成无需再打入。

## 中文文档维护约定

每次变更参数、脚本、迁移流程和测试结论时，同步更新中英文说明；历史文档注明版本。配置键、CLI 参数、协议、CSV/JSON 字段、任务名、日志匹配文字、测试预期和频道身份不随翻译改变。第三方工具/日志继续使用原语言，中文文档提供解释。当前未新增许可证，公开发布须先确认上游及其他内容的授权。

# v0.1.0-preview.4 - Python 源码部署版

新增 start.bat：完成 install.cmd 初始化及 config.json 配置后直接双击启动，无需手动输入 Python 命令，不主动执行 WMC 指南映射。兼容 Vista / 7 / 8 / 8.1 的测试目标，Vista 可使用专用 Python 3.6 启动脚本。保留原有 WMC 指南映射脚本、通用 EPG 对齐工具及隐私隔离。源码包不包含编译后的代理 EXE；Vista EPG 导入辅助程序仍保留。发布前验证四组 Python 解释器及批处理实际行为，旧系统仍需实机验证。仅供个人自用，不回复 Issues；原作者未提供明确许可证，请取得再分发许可。

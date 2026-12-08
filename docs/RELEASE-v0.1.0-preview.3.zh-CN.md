# v0.1.0-preview.3 - Python 源码部署版

停止发布 Nuitka 编译的代理 EXE，改为同一个 Python 源码部署 ZIP，供 Vista / 7 / 8 / 8.1 的 x86 / x64 测试。运行 install.cmd 初始化配置，已有配置不会覆盖。自行安装兼容的 Python 和 FFmpeg/FFprobe，并提供自己的 M3U/EPG。包含代理源代码、CMD/PowerShell 脚本、通用 EPG 对齐及频道目录校验工具。

保留 Vista 专用 EPG 导入辅助程序及 C# 源码，它不是编译的代理程序。不包含私人订阅、EPG 匹配规则或自动化任务。旧系统实机尚未验证。发布前执行四组解释器回归及解压安装测试。旧的两个代理 EXE Release 在新版发布成功后删除，保留 Git 标签和提交历史。

仅供个人自用，不回复 Issues。原作者尚未提供明确许可证，请取得再分发许可。详细操作见 README.md。

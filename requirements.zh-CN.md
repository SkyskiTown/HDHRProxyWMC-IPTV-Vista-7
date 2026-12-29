# 运行环境及依赖说明

[英文 Markdown](requirements.md) · [中文 TXT](requirements.zh-CN.txt) · [原始 requirements.txt](requirements.txt)

> 本文是 requirements.txt 注释内容的中文说明，不是供 pip 读取的依赖清单。原始 requirements.txt 保持不变。

## 核心运行时

- 无必需的第三方 Python 运行时依赖。

## Vista/WMC 历史兼容目标

- 使用 Python 3.6.x，这是 Vista 时代系统的历史实用 Python 3 兼容目标。
- 将 `ffmpeg.exe` 放在代理程序旁，或在 `config.json` 中设置 `ffmpeg_path`。

## 可选 Windows 服务支持

仅在目标电脑或较新 Python 有兼容安装包时，才按需安装：

- `pywin32`

## 当前 RC2 集成环境

上述 Vista 说明属于核心代理的历史兼容目标。当前集成启动器及 EPG 工具要求 Python 3.9 或更新版本。现行安装与兼容性限制见 [RC2 中文版本说明](docs/RC2.zh-CN.md)。

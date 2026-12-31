# Enhanced 私有版本非敏感遗留内容迁移（2026-12-31）

本次以已实机验收的 Windows 7 公开版本为基线，未将旧私有仓库的历史直接导入公开 Git 历史，不复制个人 M3U/M3U8 地址、配置、令牌或运行数据。

## 已迁入并验证

- `epg/align_m3u_generic.py`：独立 XMLTV 频道标识对齐工具，不替换既有的 Windows 7 自动 EPG 匹配流程。
- `tools/package_build.py`：通用 ZIP 构建时不再复制本机 playlists 目录，只生成空目录使用说明；测试使用虚构订阅文件，并确认其未进入 ZIP。
- `tools/ffmpeg_compat_smoke.py`：使用合成 MPEG-2/AC3 流的独立 FFmpeg 测试工具；从项目根目录以 `PYTHONPATH=. python tools/ffmpeg_compat_smoke.py <ffmpeg> <ffprobe>` 运行（Windows 请按其命令行设置 PYTHONPATH）。
- `tests/test_align_m3u_generic.py` 和 `tests/test_package_privacy.py`：5 项新增自动测试。

本地 Python 3.12 回归：189 项，188 通过，1 跳过。独立本地合成 FFmpeg 流测试通过。未再次在 Windows 7 实机部署或验收，不将此迁移声称为新的实机发布版。原有安装器、自动 EPG 导入与播放运行代码没有改动。

## 历史文件（不启用）

`FORK_REVIEW.zh-CN.md` 和 `test_fork_integration.py.txt` 用于保留历史设计及测试证据。旧测试依赖早期 EPG123 导入函数和 XMLTV 鉴权接口；直接用于当前已验收版本会失败，因此不放入自动运行的测试目录，不覆盖当前的导入安全机制。旧接口如需启用，须单独兼容开发和实机验收。

完整原始私有 Git 历史需另外保存至用户私人备份，不应发布在此公开仓库。

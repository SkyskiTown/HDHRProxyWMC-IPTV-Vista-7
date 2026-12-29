# 上游跟踪与同步

[英文原文](UPSTREAM.md) | [中文主页](README.zh-CN.md)

## 基准

- 上游：[jns630/HDHRProxyWMC-IPTV-Vista-7](https://github.com/jns630/HDHRProxyWMC-IPTV-Vista-7) 的 main。
- 最后已审查上游提交：[3806efd6e843d3ec9a738c1115e2f4114e1a9d2f](https://github.com/jns630/HDHRProxyWMC-IPTV-Vista-7/commit/3806efd6e843d3ec9a738c1115e2f4114e1a9d2f)。
- Enhanced 稳定快照：`f49a2b13b2da150ab134a09a9384e56d438eeacc`（v0.1.0）。
- RC1：`7ecd2f3c55bf022eb62915867e03cd50908b037b`。
- RC2：`7cfae55431760eaeece252553a5ea9789a8f8d26`。
- 审查日期：2026-11-25。Enhanced 由 ZIP 建立，并非 Git fork，首个提交无父提交；两仓库没有共同 Git 祖先。使用文件 blob 对比建立基准，不使用 Git merge base。

稳定基准时，40 个共有文件逐字节一致、6 个共有路径不同、28 个 Enhanced 独有、5 个上游独有。旧 agent/fix-ffmpeg-compatibility 分支落后 main 36 个提交，没有独有提交。

## 维护流程

1. 检查上游 main 和 Release；记录准确的新旧 SHA，审查差异。
2. 从 develop 建临时集成分支，对照上次上游基准、新上游树及 Enhanced 树进行三方内容对比。不要合并不相关历史或强推 main。
3. 优先采纳等效或更优的上游修复，同时保留已验证 EOF、Tune Wait、中文 TVCT、ATSC 节目/PID 映射及隐私排除规则。
4. 保留标称帧率、8000k 默认、copy-video off 示例、1959 条映射、860 条来源优先规则、21 条备用规则及 EPG 更新导入保护；RC2 还须保留频道/Service UID 持久化及名称修复。不能提交真实 M3U、私人配置、指南、日志或非必需二进制。
5. 从根目录运行 python -m unittest discover -s tests -v；在 Windows MCE 验证 3.1/3.3 连续换台、4.9/4.10 音画、25/50 fps、长时间播放及 EPG123 导入，并依据现行实际频道确认对应内容。
6. 在英文 UPSTREAM.md 和此中文说明记录审查 SHA、变化、冲突、测试结果；集成成功才推进基准，验证完成前保持 main 不变。

| 日期 | 上游 SHA | 记录 |
| --- | --- | --- |
| 2026-11-25 | 3806efd | 对比上游 main 与 Enhanced 稳定版，未发现更新的 main 提交；RC1 独立在 develop 准备。 |

本次文档翻译未重新审查上游提交。自动监测只读，不自动合并或发布。仓库为私有，公开发布前确认第三方授权。

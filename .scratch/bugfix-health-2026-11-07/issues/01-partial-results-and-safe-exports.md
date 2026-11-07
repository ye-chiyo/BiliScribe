# 01：保留部分结果并防止轨道互相覆盖

**What to build:** 两个资源使用相同语言时分别保留各自正文；后续轨道失败时，已经写出的文件和结果仍对用户可见，所有导出行为采用明确的不覆盖规则。

**Blocked by:** None (can start immediately).

**Status:** ready-for-agent

**Spec:** [../spec.md](../spec.md)

关联问题：F02、F03、MCP subtitle repeat-overwrite；矩阵 S07、X03、Q03。

- [ ] 同页两个不同资源都为 `ai-zh` 时，生成了不同且稳定的文件身份，结果中的每个引用分别对应正确正文。
- [ ] 第一轨成功、第二轨抛出网络/解析/归属错误时，返回结果包含第一轨已写入文件与正文，整体为 partial 而不是 files=[]。
- [ ] 失败轨道保留稳定 reason，日志/结果不覆盖已有成功产物。
- [ ] 普通字幕、ASR 与 MCP 导出通过统一或行为一致的安全 writer，不静默替换同名文件。
- [ ] 回归只 mock B 站/yt-dlp/ASR 边界，使用临时输出目录；验证原文件内容不被替换。
- [ ] 不改变字幕归属校验顺序，不修改云 ASR 能力。

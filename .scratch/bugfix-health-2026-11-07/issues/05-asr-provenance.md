# 05：统一保留 ASR 机器转写溯源

**What to build:** 用户通过本地结果、文本/结构化导出或 MCP 取得 ASR 内容时，都能追踪机器转写标识、来源、模型、实际设备和时间戳来源。

**Blocked by:** 01 — safe exports and collision handling.

**Status:** ready-for-agent

**Spec:** [../spec.md](../spec.md)

关联问题：F08；矩阵 A05、H04、H09。

- [ ] 定义唯一结构化 provenance schema，逻辑结果不因渲染格式丢失字段。
- [ ] JSON 导出和 MCP 直接响应包含完整 schema；历史未来可原样持久化。
- [ ] SRT/VTT/TXT 等文本格式仍为标准可播放/可读文件，同时通过受控 companion metadata 或等价方式保留完整 provenance。
- [ ] Markdown 至少明确机器转写及对应 provenance 入口，不把模型/设备固化为用户正文文字。
- [ ] 再导出/重复导出不覆盖已有文件，所有产物引用稳定可找回。
- [ ] 测试固定 ASR fixture，对五格式和 MCP 结果做字段一致性与脱敏验证。

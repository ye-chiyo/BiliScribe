# 04：MCP 写入共同历史并提供历史工具

**What to build:** MCP 的现有字幕提取和本地音频转写写入共同历史，客户端可列出、查看及离线再导出 Web/CLI/MCP 的历史结果。

**Blocked by:** 02 — CLI 从历史快照离线再导出。

**Status:** ready-for-agent — 用户已确认拆分与测试边界；本轮不实现。

**Spec:** [实现规格](../spec.md)

- [ ] 两处理工具在接受请求后的成功或失败边界各提交一次；能力查询不生成历史。
- [ ] 新增 list_local_history / get_local_history / reexport_local_history，提供结构化契约与稳定错误 reason。
- [ ] 跨入口读取同一 SQLite 数据；保留音频、ASR 模型、设备和 timestamp provenance。
- [ ] 再导出只写配置的 MCP 输出根；记录引用不扩大路径权限；再次执行原音频仍需原允许目录校验。
- [ ] 现有 extract_subtitles 仍不下载音频或回退 ASR；转写显式启用且可选依赖按需加载。
- [ ] 日志不混入 stdio 协议 stdout；未知 ID、坏快照、格式和权限错误结构清楚。
- [ ] 通过注册工具调用验证全链路，另做真实 stdio 初始化/工具发现；更新 MCP 使用说明并说明云端无历史。

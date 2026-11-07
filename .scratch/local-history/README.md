# 本地历史记录工作包

日期：2026-11-07。用户已确认最近十条、三本地入口共享、保留结果并可再导出，以及原建议的统计、排序、失败和淘汰口径。本轮只做健康检查与规格/tickets，产品代码实现尚未启动。

- [实现规格](spec.md)
- [原始需求](../project-health-review-2026-11-07/history-requirements.md)
- [现状探索证据](../project-health-review-2026-11-07/evidence/history-design-notes.md)：只作为现状和候选参考；正式范围以本规格为准，首版不采用运行任务 journal/心跳系统。
- [检查矩阵](../project-health-review-2026-11-07/plan.md)

## 任务依赖与交付

| Ticket | 阻塞项 | 独立可验证的交付 |
|---|---|---|
| [01 CLI 保存与查看](issues/01-cli-history.md) | 无 | CLI 一次提取后跨进程列出/查看最近十条完整结果 |
| [02 CLI 离线再导出](issues/02-offline-reexport.md) | 01 | 原文件失效、无网络/ASR时从历史安全生成新文件 |
| [03 Web 历史入口](issues/03-web-history.md) | 02 | 网页处理、列表、详情、再导出使用同一历史 |
| [04 MCP 历史入口](issues/04-mcp-history.md) | 02 | 两处理工具记历史，三历史工具查看与再导出 |
| [05 跨入口异常完整性](issues/05-cross-entry-integrity.md) | 03、04 | 三入口并发、争用/损坏提示和安全淘汰的完整体验 |

依赖：`01 → 02 → {03, 04} → 05`。03、04 可并行。前两票已包含事务、幂等和安全写入基本契约，05 补足跨入口真实争用/异常行为，不能用来推迟前置数据完整性要求。

## 执行边界

用户已确认上述五票拆分与测试边界，规格及每票标为 `ready-for-agent`。该标签表示工作包已整理，不代表本轮允许修改产品代码。未来使用 implement-spec 前固定当前工作区来源与集成基线，保留既存未提交修改；无需重新配置本地 tracker。

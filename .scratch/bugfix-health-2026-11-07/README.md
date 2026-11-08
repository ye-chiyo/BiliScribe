# 健康检查 bug 修复工作包

日期：2026-11-07（Asia/Shanghai），集成更新：2026-11-08
状态：`01`–`08` 均已实现并进入 `ready-for-human`；真实上游/部署验收仍按各 ticket 的边界记录。集成分支为 `codex/bugfix-health-integration`。

本工作包把 [健康检查问题清单](../project-health-review-2026-11-07/findings.md) 中可进入修复的问题整理为纵向 tickets。原始来源包括：

- [健康检查报告](../project-health-review-2026-11-07/report.md)
- [48 项结果](../project-health-review-2026-11-07/matrix-results.md)
- [未提交改动审查](uncommitted-review.md)

正式实现边界见 [bug 修复规格](spec.md)。哈希缓存策略、Protobuf 零字节消息、半毫秒舍入和进程泄漏等未确认风险不直接混入本次修复范围，见 [后续决定](follow-ups.md)。

## 问题分组

| 组 | 目标 | Tickets |
|---|---|---|
| 结果与导出完整性 | 不丢正文、不覆盖同语种轨道、失败时保留可恢复结果 | [01](issues/01-partial-results-and-safe-exports.md)、[02](issues/02-input-and-body-validation.md)、[03](issues/03-outcome-and-web-recovery.md) |
| ASR 资源与来源 | 实际音频执行硬限制，机器转写溯源可被程序读取 | [04](issues/04-audio-hard-limits.md)、[05](issues/05-asr-provenance.md) |
| 云端隔离与状态 | 缓存不能跨授权会话复用；登录失效不伪装成断网 | [06](issues/06-cloud-cache-isolation.md)、[07](issues/07-cloud-auth-status.md) |
| Web 输出权限 | 自定义目录契约与受控下载保持一致 | [08](issues/08-web-output-contract.md) |

## 依赖关系

```text
已完成: 01, 02, 03, 04, 05, 06, 07, 08
```

依赖理由：

- `03` 必须在已知“部分成功”和“参数错误”语义稳定后，才能让网页正确汇总并恢复操作。
- `05` 需要复用 `01` 建立的安全导出边界，保证新增溯源不会重新引入覆盖或部分产物丢失。
- `08` 需要 `01` 的受控产物/防覆盖约束，避免用任意路径下载解决当前 403。
- `02`、`04`、`06`、`07` 可独立实现和验收；它们与 `01` 的文件重叠不构成行为依赖。

## 本轮交付

- `01`：同语言多轨稳定消歧、后续失败保留成功产物、本地/云端 partial 语义、排他导出。
- `02`：本地 Web、CLI、MCP 与云端统一格式/正文校验；非法输入在 B 站或 ASR 工作前返回稳定 reason。
- `03`：Job 终态按 child results 归并；partial、force 空转写、页面恢复和能力文案统一。
- `04`：下载器时长和 ffprobe 实测时长执行同一硬上限；超限发生在转码/推理前并清理临时文件。
- `05`：本地 B 站 ASR 与 MCP 本地转写共用版本化 provenance；JSON 内嵌、SRT/VTT/TXT 伴生、Markdown 可见，五格式均不覆盖旧结果。
- `06`：云端轨道和正文缓存绑定非泄漏会话作用域；第二授权会话不能复用第一会话缓存。
- `07`：云端明确区分登录失效、传输离线和其他上游错误；HTTP 403 不再泛化为登录失效。
- `08`：本地 Web 的 `out_dir` 与下载共用允许根策略；越界、遍历、前缀相似和链接逃逸在任务创建或下载前被拒绝，合法自定义根可受控下载。

完整集成证据、验证结果和剩余边界见 [集成报告](integration-report.md)。

## 执行规则

- 每个 ticket 用 TDD 实现，先写公开入口上的失败回归，再改代码。
- B 站请求始终 mock；不读取真实 Cookie，不把凭证或签名 URL 放入 fixture、日志和报告。
- 云端仍只提取现有字幕，不获得本地 ASR；MCP `extract_subtitles` 仍然不下载音频。
- 字幕归属校验保持发生在缓存和导出之前；不得为了修复异常而放松归属边界。
- 每个 ticket 完成后更新状态、记录验证命令与证据；所有实现完成后再对集成分支执行 Standards/Spec 双轴审查。
- 未确认风险不随 bug 修复顺带修改。需要产品取舍时另建决定票据，不能默认扩大权限或改变既有行为。

## 与历史记录工作的关系

[本地历史工作包](../local-history/README.md) 的内部依赖仍为 `01 → 02 → {03,04} → 05`。它不在本 bug 修复图里，也不因本文件发布而自动进入实现。

建议顺序：

1. 按各 ticket 的 `ready-for-human` 边界完成真实 B 站、真实 ASR、部署 Worker 和文件系统压力验收。
2. 再启动历史工作包；历史票可复用统一的失败状态、完整结果、安全导出和 ASR provenance 契约。

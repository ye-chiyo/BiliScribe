# 01：保留部分结果并防止轨道互相覆盖

**What to build:** 两个资源使用相同语言时分别保留各自正文；后续轨道失败时，已经写出的文件和结果仍对用户可见，所有导出行为采用明确的不覆盖规则。

**Blocked by:** None (can start immediately).

**Status:** ready-for-human — implemented and verified with mocked boundaries

**Spec:** [../spec.md](../spec.md)

关联问题：F02、F03、MCP subtitle repeat-overwrite；矩阵 S07、X03、Q03。

- [x] 同页两个不同资源都为 `ai-zh` 时，生成了不同且稳定的文件身份，结果中的每个引用分别对应正确正文。
- [x] 第一轨成功、第二轨抛出网络/解析/归属错误时，返回结果包含第一轨已写入文件与正文，整体为 partial 而不是 files=[]。
- [x] 失败轨道保留稳定 reason，日志/结果不覆盖已有成功产物。
- [x] 普通字幕、ASR 与 MCP 导出通过统一或行为一致的安全 writer，不静默替换同名文件。
- [x] 回归只 mock B 站/yt-dlp/ASR 边界，使用临时输出目录；验证原文件内容不被替换。
- [x] 不改变字幕归属校验顺序，不修改云 ASR 能力。

## Evidence

实现边界：

- `extract_one` 返回 `track_results`（成功正文与各自文件引用）和 `track_errors`（稳定 page/lan/reason/message）。
- 同页同语言多资源以稳定资源 ID 的短哈希消歧；所有本地字幕、ASR 与 MCP 写文件均使用 `biliscribe.exports.write_export` 的排他创建。
- 轨道请求失败不会提前丢弃其他轨道：先失败后成功、先前成功后续失败、跨分 P 后续发现失败均保留可用产物并归并为 `partial`；没有任何成功产物时仍抛出原始 `BiliError`。
- 归属校验仍发生在正文获取、缓存和导出前；本地 ASR 和云端 ASR capability 边界未改变。

新增公开行为回归：

- `test_extract_preserves_distinct_same_language_track_exports`
- `test_extract_keeps_successful_track_when_later_track_fails`
- `test_extract_continues_after_track_failure_when_later_track_succeeds`
- `test_extract_keeps_previous_page_when_later_track_discovery_fails`
- `test_repeated_subtitle_export_does_not_replace_existing_file`
- `test_repeated_asr_export_does_not_replace_existing_file`
- `test_export_uses_a_new_name_instead_of_overwriting`（共享 writer 契约）

2026-11-08 审查修复补齐云端共享字幕路径：

- 云端同页同语言多轨使用规范化资源地址的短 SHA-256 身份生成稳定后缀；查询签名不进入身份，因此签名刷新不会改变文件名。
- 云端逐轨捕获网络、解析和归属错误，已有文件继续返回并归并为 `partial`；`track_errors` 固定包含 page、lan、reason、message 和空 files。
- 若所有轨道均失败且没有任何文件，仍返回首个底层错误；正文 403 的签名刷新流程保持原行为。
- 新增公开 `/api/extract` 回归覆盖同语言双轨名称/正文映射、跨请求稳定性、网络失败、解析失败、`partial` 和全失败首错保留。全部 B 站请求使用 mock。
- 最终审查修复分支复验：Worker 57 passed，Python 126 passed，离线维护 5 passed；`compileall` 和 `git diff --check` 通过。
- 第二轮 review 修复把两处重复 `track_errors` 对象收敛为 `trackErrorResult(page, track, error)`；现有 `partial`、全失败首错和跨页结果行为保持由公开测试覆盖。
- 延期架构判断：暂不拆分 `extract_one` 的单轨处理/分页聚合职责，也暂不引入贯穿 bvid、aid、cid、cookies、owner 的显式 extraction context。这两项会扩大并发与签名刷新路径的改动面，留待独立架构票评估。
- 2026-11-08 review fix 判断：仍不在本 bugfix 中拆分 `extract_one`。本轮只把前端终态与后端终态标签的小型重复映射收敛，避免在 provenance、输出 artifact 和 partial 归并刚稳定时重写核心编排。
- 第二轮最终复验：Worker 66 passed、Python 131 passed、离线维护 5 passed；`compileall` 与 `git diff --check` 通过。

验证命令与结果（Python 3.13.13，所有外部 B 站、音频和 ASR 边界均 mock）：

```text
.venv\Scripts\python.exe -m pytest tests/test_core.py tests/test_mcp.py -q
38 passed

.venv\Scripts\python.exe -m pytest
103 passed

.venv\Scripts\python.exe -m unittest tests.test_offline_maintenance
5 passed

.venv\Scripts\python.exe -m compileall -q biliscribe
PASS

git diff --check
PASS
```

未覆盖：真实 B 站同语言多轨样本、真实长任务文件锁/并发写竞争、真实云端部署。该票不改变这些环境的行为声明。

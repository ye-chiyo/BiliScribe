# 02：校验字幕正文和导出格式

**What to build:** 非法导出格式在任何网络处理前返回参数错误；非法字幕正文返回解析/校验错误，不能缓存或被当作成功 JSON 导出。

**Blocked by:** None (can start immediately).

**Status:** ready-for-human — implemented and verified with mocked boundaries

**Spec:** [../spec.md](../spec.md)

关联问题：F04、F05；矩阵 S03、S05、X01、U03。

- [x] Web、CLI 和 MCP 对未知/空/混合格式采用同一明确规则，非法格式在字幕查询、音频下载和模型加载前失败。
- [x] 格式错误 reason 可机器读取，不被分类为 `subtitle_absent`。
- [x] 字幕 body 为对象、字符串或其他非片段列表类型时返回稳定 parse/validation 错误。
- [x] 非法正文不写入正文缓存，后续请求不会命中污染值。
- [x] 正常的片段数组、空数组和现有缺字段容错行为保持；归属冲突仍优先保留原错误。
- [x] 测试经公开提取入口和 MCP 注册工具调用执行，真实 B 站请求为零。

## Evidence

- 格式：本地 Web/CLI/MCP 与云端 `/api/extract` 共享相同规则，接受大小写和首尾空白规范化后的 `srt`、`vtt`、`txt`、`json`、`md` 并去重，拒绝空、未知和混合集合。本地 reason 固定为 `invalid_format`；云端返回 HTTP 400 `{ error: "invalid_format", message: ... }`，且不发起 B 站请求。FastAPI 返回 400，CLI 返回 2，JobManager 在 ASR 创建前拒绝，MCP 在凭证或音频读取前拒绝。
- 正文：本地与云端均只接受“片段纯对象数组”，空数组继续有效；对象、字符串和混合数组映射为 `subtitle_parse_error`。下载响应、正文缓存和编排边界均在采用前校验；非法正文不会进入缓存或成为成功导出，旧污染缓存会被删除并重新获取。
- 回归：空数组继续走 `subtitle_body_empty`，片段缺字段仍可渲染，字幕归属校验在正文读取前执行。
- TDD 红灯记录：格式分派、正文形状/污染缓存、MCP 正文 reason 各切片均在实现前失败；对应最小实现后逐项转绿。
- 定向回归：`python -m pytest tests/test_core.py tests/test_mcp.py tests/test_ownership_extraction.py -q`，96 passed。
- 默认全套：`python -m pytest -q`，116 passed。
- 额外离线维护：`python -m unittest tests.test_offline_maintenance -v`，5 passed。
- 合并 ticket 06 后的集成尖端复验：Python 116 passed、离线维护 5 passed；`npm run build` 通过，`npm test` 40 passed。
- 合并 ticket 01、04、06 后的集成复验：定向 Python 102 passed、完整 Python 126 passed、离线维护 5 passed、Worker 40 passed；`compileall` 与 Worker 构建通过。
- 合并冲突：`service.py` 同时承载 ticket 01 的部分结果/排他导出和 ticket 02 的格式/正文校验；按两侧契约手工合并后，相关回归均通过。
- 2026-11-08 审查修复：云端格式在账号会话解码后、任何视频/字幕网络请求前规范化；公开 `/api/extract` 回归覆盖大写/空白/重复格式、空/未知/非字符串/混合格式的 400 契约和零外部请求。
- 云端正文回归覆盖对象、字符串和混合数组均返回 `subtitle_parse_error`；混合数组失败后同一轨道再次请求可读取合法正文，证明拒绝值未污染缓存。
- 本地重复的正文错误映射已收敛为 `_validated_subtitle_body`，ASR 导出直接调用共享 `write_export`；最终 Worker 57 passed、Python 126 passed、离线维护 5 passed。
- 2026-11-08 第二轮 review：字段校验现在保留缺字段容错，但校验所有已出现的 `from`/`to` 为有限、非布尔、非负数字，`content` 必须为字符串，且两者同时存在时 `to >= from`。本地与云端公开提取均覆盖非数字时间、非字符串正文和反向时间；失败后正文缓存不被污染，下一次合法请求成功。全部字段缺失、仅正文或仅时间字段的片段仍可导出。
- 第二轮最终复验：Worker 66 passed、Python 131 passed、离线维护 5 passed。
- 2026-11-08 第三轮 review：本地 `_request_failure_reason` 与 Worker 对齐。HTTP 401/403 为 `auth_required`，429 为 `rate_limited`，500/503 及其他非成功状态为 `upstream_api_error`；无响应对象的 `httpx.HTTPError` 传输异常仍为 `network_error`，解析/值错误仍为 `subtitle_parse_error`。
- 本地公开回归覆盖正文 HTTP 500/503、`httpx.ConnectError` 和既有正文 403 签名刷新；503 不导出文件，连接失败保持离线语义，403 仍刷新元数据后成功。Worker 的重复正文格式异常构造已收敛为单一 `invalidSubtitleBody()` helper，行为由既有公开校验回归覆盖。
- 第三轮最终复验：Worker 66 passed、Python 134 passed、离线维护 5 passed。
- 外部边界：测试全部使用 mock/临时文件，未访问真实 B 站、下载真实音频或加载 ASR 模型。

剩余风险：真实上游若返回新的正文 schema 变体，首版会按 `subtitle_parse_error` 拒绝；需要在取得脱敏真实样本后显式扩展契约。

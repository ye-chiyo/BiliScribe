# 02：校验字幕正文和导出格式

**What to build:** 非法导出格式在任何网络处理前返回参数错误；非法字幕正文返回解析/校验错误，不能缓存或被当作成功 JSON 导出。

**Blocked by:** None (can start immediately).

**Status:** done

**Spec:** [../spec.md](../spec.md)

关联问题：F04、F05；矩阵 S03、S05、X01、U03。

- [x] Web、CLI 和 MCP 对未知/空/混合格式采用同一明确规则，非法格式在字幕查询、音频下载和模型加载前失败。
- [x] 格式错误 reason 可机器读取，不被分类为 `subtitle_absent`。
- [x] 字幕 body 为对象、字符串或其他非片段列表类型时返回稳定 parse/validation 错误。
- [x] 非法正文不写入正文缓存，后续请求不会命中污染值。
- [x] 正常的片段数组、空数组和现有缺字段容错行为保持；归属冲突仍优先保留原错误。
- [x] 测试经公开提取入口和 MCP 注册工具调用执行，真实 B 站请求为零。

## Evidence

- 格式：共享 `normalize_formats` 接受大小写规范化后的 `srt`、`vtt`、`txt`、`json`、`md`，拒绝空、未知和混合集合；`InvalidFormatError.reason` 固定为 `invalid_format`。FastAPI 返回 400，CLI 返回 2，JobManager 在 ASR 创建前拒绝，MCP 在凭证或音频读取前拒绝。
- 正文：下载响应和正文缓存均在采用前校验非空壳的片段对象数组；编排层再次校验外部边界返回值。非法形状映射为 `subtitle_parse_error`，不会进入缓存或成功导出，旧污染缓存会被删除并重新获取。
- 回归：空数组继续走 `subtitle_body_empty`，片段缺字段仍可渲染，字幕归属校验在正文读取前执行。
- TDD 红灯记录：格式分派、正文形状/污染缓存、MCP 正文 reason 各切片均在实现前失败；对应最小实现后逐项转绿。
- 定向回归：`python -m pytest tests/test_core.py tests/test_mcp.py tests/test_ownership_extraction.py -q`，96 passed。
- 默认全套：`python -m pytest -q`，116 passed。
- 额外离线维护：`python -m unittest tests.test_offline_maintenance -v`，5 passed。
- 合并 ticket 06 后的集成尖端复验：Python 116 passed、离线维护 5 passed；`npm run build` 通过，`npm test` 40 passed。
- 合并 ticket 01、04、06 后的集成复验：定向 Python 102 passed、完整 Python 126 passed、离线维护 5 passed、Worker 40 passed；`compileall` 与 Worker 构建通过。
- 合并冲突：`service.py` 同时承载 ticket 01 的部分结果/排他导出和 ticket 02 的格式/正文校验；按两侧契约手工合并后，相关回归均通过。
- 外部边界：测试全部使用 mock/临时文件，未访问真实 B 站、下载真实音频或加载 ASR 模型。

剩余风险：真实上游若返回新的正文 schema 变体，首版会按 `subtitle_parse_error` 拒绝；需要在取得脱敏真实样本后显式扩展契约。

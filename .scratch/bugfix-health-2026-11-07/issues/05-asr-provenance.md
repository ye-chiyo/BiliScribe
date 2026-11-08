# 05：统一保留 ASR 机器转写溯源

**What to build:** 用户通过本地结果、文本/结构化导出或 MCP 取得 ASR 内容时，都能追踪机器转写标识、来源、模型、实际设备和时间戳来源。

**Blocked by:** 01 — safe exports and collision handling.

**Status:** ready-for-human — implemented on `codex/fix-05-asr-provenance/worktree`

**Spec:** [../spec.md](../spec.md)

关联问题：F08；矩阵 A05、H04、H09。

- [x] 定义唯一结构化 provenance schema，逻辑结果不因渲染格式丢失字段。
- [x] JSON 导出和 MCP 直接响应包含完整 schema；历史未来可原样持久化。
- [x] SRT/VTT/TXT 等文本格式仍为标准可播放/可读文件，同时通过受控 companion metadata 或等价方式保留完整 provenance。
- [x] Markdown 至少明确机器转写及对应 provenance 入口，不把模型/设备固化为用户正文文字。
- [x] 再导出/重复导出不覆盖已有文件，所有产物引用稳定可找回。
- [x] 测试固定 ASR fixture，对五格式和 MCP 结果做字段一致性与脱敏验证。

## Evidence

统一 schema 与载体：

- `biliscribe.provenance.make_asr_provenance` 是本地 B 站 ASR 与 MCP 本地音频转写共用的唯一构建入口。schema v1 固定包含 `schema`、`schema_version`、`kind`、`identifier`、`source_type`、`source`、`model_id`、`requested_device`、`actual_device`、`timestamp_source`。
- B 站来源使用 `source_type: "bilibili_audio"` 和清理后的 `bvid/aid/page/part`；MCP 来源使用 `source_type: "local_audio"`、文件名及不可逆短哈希 identifier。schema 不包含 Cookie、认证头、签名 URL 或完整本地路径。
- `extract_one` 把 provenance、正文和 artifact 引用写入成功 ASR 的 `track_results`。`requested_device` 与模型加载后的 `actual_device` 分别保留，时间戳来源来自确定性 ASR segment fixture。
- ASR JSON 顶层内嵌完整 `provenance`；SRT/VTT/TXT 保持标准正文并生成 `<subtitle filename>.provenance.json`；Markdown 页头显示机器转写、来源、模型、设备、时间戳和 schema，不修改字幕正文行。
- `biliscribe.exports.write_asr_exports` 统一处理五格式与伴生文件，字幕和伴生 JSON 都通过排他 writer 创建。重复导出生成独立路径，返回的 `artifacts`、`files` 引用均可在磁盘找到。
- MCP `transcribe_local_audio` 的直接响应和可选导出共享同一 `provenance` 对象及字段名。`extract_subtitles` 未增加音频下载、ASR 或 provenance。

新增公开行为回归：

- `test_bilibili_asr_result_and_json_export_share_versioned_provenance`
- `test_text_exports_get_collision_safe_provenance_companions`
- `test_markdown_marks_machine_transcription_without_polluting_body_lines`
- `test_mcp_direct_response_and_optional_export_share_provenance`
- `test_all_five_formats_use_the_appropriate_provenance_carrier`
- `test_non_asr_exports_keep_their_existing_shape_and_have_no_companions`
- `test_mcp_extract_subtitles_remains_subtitle_only`

TDD 证据：首个公开回归最初因 ASR 结果没有 `track_results[0]` 失败；随后建立共享 schema 并接入 JSON。文本伴生回归最初读到 `provenance_path=None`，MCP 回归最初缺少 `provenance`；各实现补齐后逐 slice 转绿。所有 B 站、音频、ffmpeg 和 ASR 模型均为确定性 mock，不读取真实凭证。

最终验证：

```text
python -m pytest -q
160 passed

python -m unittest tests.test_offline_maintenance -v
5 passed

python -m compileall -q biliscribe
PASS

npm run build
PASS

npm test
66 passed

MCP stdio initialize + tools/list
PASS
```

未覆盖：真实 B 站 ASR 音频、真实 FunASR/PyTorch 模型输出、多进程同时写同一目标目录的压力场景。固定 fixture 已验证 schema、五格式载体、碰撞避让、字段一致性和脱敏；真实模型仍需人工验收。

## 2026-11-08 Review Fix

- `write_asr_exports` 在清洗文件名时为 `.asr` 后缀预留长度；80+ 字符的 B 站/MCP stem 仍稳定生成 `*.asr.<format>`，伴生文件从实际字幕文件名派生。
- 删除仅供旧测试使用的 `mcp_server._write_export`；共享 writer 回归改为验证 `write_asr_exports` 的正文、字幕文件和 provenance 伴生文件均不覆盖。
- README 与历史 ASR 验证文档删除了“归属冲突/串轨会触发 ASR”的旧承诺。网络、登录、限流、解析和归属错误均保留为错误；只有字幕查询成功并确认无轨才允许本地 fallback。
- Ticket 01–05、08 的状态改用允许词汇 `ready-for-human`，保留实现与验证证据。
- Web 状态收敛到单一 `JOB_STATUS_META`，后端终态标签收敛到 `JOB_STATUS_LABELS`；未尝试 `extract_one` 的更大拆分。

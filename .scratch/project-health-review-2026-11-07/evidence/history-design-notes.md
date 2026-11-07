# 本地历史记录实现设计证据

日期：2026-11-07（Asia/Shanghai）
阶段：只读规划探索，不是实现，不是实施 spec/ticket
审计对象：工作区当前内容，HEAD `6a8e4323dd16c8925c7bc7629f9f7b9e2b14a55a`

## 1. 边界与证据基线

- 本轮只读取源码、测试、仓库文档和审计阶段已经保存的证据。未访问真实 Bilibili、未读取或输出 cookie/env 值、未运行产品、未运行测试/GPU 作业、未执行任何改变 Git 状态的操作。
- HEAD 与用户指定值一致。审计时存在预先产品改动：`AGENTS.md`、`biliscribe/asr.py`、`biliscribe/audio.py`、`biliscribe/service.py`、`biliscribe/web/server.py`、`biliscribe/web/static/index.html`、`tests/test_audio_source.py`、`tests/test_core.py`。另有未跟踪的 `.scratch/progress-observability/` 和本次健康检查目录。本文把这些改动视为“当前工作区”，并用 `git diff` 区分其与 HEAD。
- 可复用的审计产物为 `backend-probes.json` 和 `audit_checks.py`；其中所有 Bilibili 交互均由 mock 替代，输出位于临时目录。`pytest.txt` 中的 97 个测试通过是既有审计证据，本轮未重跑。
- 架构技能要求的 scoped exploration subagents 已按三个只读 lane 尝试启动，但 child runtime 在读取仓库前分别因 Windows exec/runtime registration 不可用而中止；未采用任何 child 结论。父任务因此直接完成了有源码指针的只读探索。该事实是工具限制，不是产品缺陷。

## 2. 结论先行

当前实现没有本地历史存储。Web/CLI 只有进程内 `JobManager`，MCP 不经过它，提取正文在写文件后丢弃，因此无法满足跨入口、跨重启的最近 10 条查看和离线再导出。

历史功能的最小可行结构是：

1. 一个共享 `LocalHistory` deep module，使用本地 SQLite，隐藏 invocation journal、终态归一化、schema、事务、10 条淘汰和再导出。
2. 一次 Web 提交、一次 CLI extract、一次 MCP `extract_subtitles` 或 `transcribe_local_audio` 各产生一条终态 record；批量链接和分 P 放在 child/track 数据中。
3. record 只计成功、部分成功、失败三种终态；排队/运行中由现有 live job 管理，放在单独 open-invocation journal，不占 10 条。
4. 保存原始字幕正文 JSON 或 ASR segments 及 provenance，输出文件只作为用户产物回执。淘汰只删数据库里的历史快照，绝不删除任何导出、输入音频、模型或用户目录。
5. 查看和再导出只读历史；再导出走 `subtitles.render` 和防覆盖写入，不访问网络、不启动 ASR、不新增 history record。

## 3. 当前任务生命周期与 public seams

| 区域 | 当前事实与源码证据 | 对历史的含义 | 分类 |
|---|---|---|---|
| 提取编排 | `extract_one` 在 `biliscribe/service.py:97-340` 聚合每链接结果；结果只有标题、计数、file 路径、失败页数组和 source 汇总，见 `service.py:131-137` | 这是批量/多 P 结果归一的自然入口，但当前 dict 不含可再导出的正文 | 实现缺口 |
| 子项 | 普通字幕正文在 `service.py:266-294` 获取，然后只用于渲染；ASR body 在 `service.py:208-236` 获取并使用 | child/track snapshot 必须在 body 有效的这个位置捕获 | 实现缺口 |
| 导出 | 普通字幕直接 `Path.write_text`，见 `service.py:302-312`；ASR 使用防覆盖 `_write_asr_export`，见 `service.py:44-54` | 历史再导出需要统一防覆盖导出 adapter，不能只存一般字幕的 file 路径 | 风险；普通导出同名时会覆盖 |
| live job | `JobManager` 只在 `self.jobs` 字典保存，见 `service.py:343-353`；MAX 为 50，见 `service.py:345-347` | 不是持久历史；进程结束即丢失 | 需求缺口 |
| 提交/终态 | Web/CLI 经 `JobManager.create` 创建 job，见 `service.py:355-384`；终态由 `_finish_job` 写入，见 `service.py:429-439` | 每个 `create` 已有独立 job ID，可作为 invocation/record ID；终态必须有一次性 history commit | 可复用 seam |
| 状态归并 | `_run` 对单链接异常仍只记录 child error，循环后无条件 `_finish_job("done")`，见 `service.py:490-520` | 不能把 live job status 直接复制成 history status；必须从 children 计算 | 已确认契约 bug，见 4.1 |
| 获取快照 | `JobManager.get` 只复制 logs/results 列表，见 `service.py:526-537` | 可在同一层在终态前冻结完整 outcome，避免之后继续修改 | 可复用 seam |
| Web 入口 | `create_app` 在 closure 内每次新建 `JobManager`，见 `biliscribe/web/server.py:31-34`；提交/查询在 `server.py:84-106` | history 依赖应显式注入高层 app seam；Web 重启后当前 job 不可查询 | 实现缺口 |
| Web 文件 | `ExtractReq.out_dir` 可自定义，见 `web/server.py:21-28`，但下载根固定为项目 `OUTPUT_DIR`，见 `server.py:108-116` | 自定义目录的成功导出可能无法通过 Web 下载；历史查看不能依赖任意 path 参数 | 已确认 bug，见 4.3 |
| CLI 入口 | CLI 每次创建独立 `JobManager` 并阻塞轮询，见 `biliscribe/cli.py:85-122`；命令注册见 `cli.py:156-178` | 自动写 history 后，可复用 record ID；需要新增 list/show/export 子命令 | 可从 `build_parser/main` 测试 |
| MCP 提取 | `extract_subtitles` 直接调用 `extract_one`，只返回 `{result, logs}`，见 `biliscribe/mcp_server.py:139-158` | 没有 JobManager 终态 seam；必须由 MCP adapter 在 success/exception 都 commit 一次 | 实现缺口 |
| MCP 本地转写 | `transcribe_local_audio` 解析允许目录、探测时长、转写并可导出，见 `mcp_server.py:46-87,161-196` | 可捕获 segments 和 ASR provenance；临时 wav 不进入历史 | 可复用结果/策略 |
| MCP 契约 | 当前只注册 capability/extract/transcribe 三个工具，见 `mcp_server.py:90-112,139-196`；测试断言见 `tests/test_mcp.py:12-27` | 新增 history 工具会明确改变工具集合；capability 查询不得生成记录 | 需求缺口 |
| 存储位置 | `DATA_DIR` 和 `OUTPUT_DIR` 从模块根目录解析，见 `biliscribe/auth.py:13-16` | 共享 history 也应基于模块根目录/显式配置，不能依赖 cwd；数据、输出、模型缓存分开 | 可复用路径规则 |
| 云端 | 云端 `/api/extract` 只同步返回 results，见 `site/worker.mjs:660-676` | cloud 明确不接入；history 不进入 `site/`，不得声称云端有共同历史 | Out of scope |

## 4. 健康检查中与历史直接相关的发现

### 4.1 已确认 bug：job 终态吞掉全失败、部分成功和多 P 局部失败

源码证据：

- `extract_one` 的单链接 error 只追加到 `job["results"]`，见 `biliscribe/service.py:502-519`。
- 循环结束后无条件写入 job `done`，见 `service.py:520`。
- `extract_one` 只在 ASR error 或完全没有 files 时设置 partial/failure；某些分 P 成功、另一些无字幕时仍可保持 `ok`，见 `service.py:326-338`。
- 审计 mock 的 partial child 和 invalid-format child 都得到 job `done`，证据见 `.scratch/project-health-review-2026-11-07/evidence/backend-probes.json` 的 `partial_job`、`invalid_format`。

影响：若实现直接持久化 `job["status"]`，历史会把失败或部分成功记成成功，违反 H08。历史状态必须从 child/track 结果重新计算，不能复用 live job 的聚合状态。

矩阵：`H02`, `H08`, `S03`, `S07`, `Q02`, `U03`。限制：未用真实 Bilibili 验证；结论由 mock 产物和公开编排源码共同支持。

### 4.2 已确认契约 bug：无效格式被接受并在终态伪装成“无字幕”

源码证据：

- `extract_one` 静默过滤不支持的格式：`valid_fmts = [f for f in fmts if f in CONVERTERS]`，见 `biliscribe/service.py:147`。
- 空格式列表仍写入 `tracks`/`sources`，但没有 file，最终归为 `no_subtitle`，见 `service.py:302-338`。
- Web request model 没有格式约束，见 `biliscribe/web/server.py:21-28`。
- 审计 mock 中 `invalid_format` 提交返回 200，`tracks=1`、`files=[]`、job `done`，见 `backend-probes.json`。

影响：历史不能把“没有文件”一律解释为用户没有字幕；必须保存明确 reason，并让参数错误在任务开始前成为 failure。矩阵：`H08`, `X01`, `U03`。

### 4.3 已确认 bug：自定义输出目录与 Web 下载权限根不一致

`ExtractReq.out_dir` 可指向任意目录，job 会写在那里，见 `biliscribe/web/server.py:21-28,84-95`；但 `/api/download` 只允许固定 `OUTPUT_DIR`，见 `server.py:108-116`。mock 审计成功导出后，文件存在但下载返回 403，见 `backend-probes.json` 的 `custom_output_download`。

影响：历史 UI 不应保存后使用自由 path 下载。建议所有历史文件访问使用 record/artifact ID，并在服务端校验该 artifact 属于该 record 且位于允许输出根。矩阵：`H05`, `H10`, `X03`, `SEC04`。

### 4.4 已确认行为风险：CLI 把 partial 当失败，但文件实际存在

CLI 只把 child `status == "ok"` 计为成功，见 `biliscribe/cli.py:116-122`；而 `extract_one` 已有 `partial` 分支，见 `biliscribe/service.py:326-327`。partial 有文件时仍会走 `ok=0` 并返回 4。矩阵：`H08`, `U03`。限制：由源码直接证明，本轮未另跑 CLI repro；不影响“状态必须重新归并”的结论。

### 4.5 需求缺口与实现风险

- H01/H02/H03：没有 shared durable history。Web/CLI 的 `JobManager` 各自在内存中，MCP 完全绕过；见上表。
- H04：`body` 只在局部变量中存在，result 不保留；见 `service.py:131-137,211-230,266-312`。ASR provenance 只进入导出 meta，见 `service.py:215-222`。
- H05：Web 对不存在的原文件只返回 404，见 `web/server.py:114-116`，没有 snapshot 回退。
- H06：`JobManager.lock` 只保护单个进程的 dict，见 `service.py:349-353`；不能作为跨 Web/CLI/MCP 写入模型。
- H07：当前 live job 的 prune 只移除 dict，见 `service.py:386-394`，没有历史专属快照。它目前不会删用户文件，但没有“最多 10 条”持久语义。
- H09：没有 history schema、迁移、损坏处理或凭证过滤面。
- H10：Web 只有当前结果卡片，见 `biliscribe/web/static/index.html:449-455,772-823`；CLI/MCP 无历史命令/工具。
- 风险：普通字幕导出会覆盖同名文件，见 `service.py:302-312`；ASR/MCP 则防覆盖，见 `service.py:44-54` 与 `mcp_server.py:123-136`。历史再导出应统一使用防覆盖 adapter。
- 未验证：真实权限、跨进程 SQLite 行为、超大批量结果容量、Windows 文件占用/删除争用、真实 ASR provenance 完整性；本轮不得据源码推断为通过。

## 5. H 矩阵现状

| ID | 当前证据状态 | 结论 |
|---|---|---|
| H01 | Web/CLI 各自 `JobManager`，MCP 不写；`web/server.py:31-34`, `cli.py:102-106`, `mcp_server.py:139-196` | 需求缺口；设计为共享本地 SQLite |
| H02 | `MAX_JOBS=50`、内存、按 `created_at` prune：`service.py:343-394` | 需求缺口；目标按 completed record 倒序保留 10 |
| H03 | 仅 `self.jobs` dict：`service.py:349-353`；Web app closure job manager：`web/server.py:31-34` | 重启后不可读；需持久化 |
| H04 | body 局部使用后丢弃；result 只有 file 路径 | 当前无法离线再导出；需保存逻辑结果 |
| H05 | 文件不存在直接 404：`web/server.py:114-116` | 无 snapshot fallback；需区分原文件失效和快照缺失 |
| H06 | 仅进程内 lock；无跨进程 store | 未实现；需 SQLite transaction/idempotent finalize |
| H07 | live prune 不删文件，但只作用于 dict | 当前没有误删证据，也没有目标淘汰实现 |
| H08 | job done 吞 child status；partial/invalid 证据已复现 | 已确认 bug；history 必须重新归并 |
| H09 | 无历史 schema；现有 ASR 导出有可疑安全 metadata 但没有 history | 未实现；需显式禁止凭证/signed URL 入库 |
| H10 | Web 无历史 card；CLI/MCP 无命令/工具 | 未实现；三入口契约见第 7 节 |
| P06 | 无历史读写路径 | 未实现；列表不得加载正文/模型 |
| X03 | 自定义 out_dir 导出成功但 Web 下载 403 | 已确认相关 bug；历史下载应使用 artifact ID |
| SEC04 | MCP 有原音频 allowlist：`mcp_server.py:46-62` | 离线再导出无需读音频；重新执行必须重新校验 |

## 6. 已批准语义对应的具体实现决定

### 6.1 模块和公共接口

推荐一个 deep module `LocalHistory`。调用者只学习五个行为，schema、SQLite、迁移、淘汰、损坏处理和文件写回都留在实现内：

- `begin(entrypoint, operation, request) -> Invocation`：创建 fresh opaque invocation ID，写入不占配额的 open journal。
- `complete(invocation, outcome) -> record_id`：一次性、幂等地提交一个终态 record、children、logical snapshots，并淘汰超量记录。
- `list(limit=10) -> list[Summary]`：只读已完成历史，按 completion 倒序。
- `get(record_id) -> Detail | None`：返回 children、track 元数据/正文和原输出可用性；不改变排序。
- `reexport(record_id, formats, destination) -> list[Artifact]`：从 snapshot 生成新的用户文件，不创建 task record。

在实现内部拆分 SQLite adapter、snapshot builder 和文件 writer 可以接受，但这些不得成为三个入口各自重复学习的 public seam。最高测试 seam 是 `LocalHistory` 的五个行为；Web 用 FastAPI 公共路由、CLI 用 `main(argv)`、MCP 用 `mcp.call_tool` 做 adapter 集成测试。

### 6.2 Invocation 与 terminal 状态

- 一次公开调用得到 fresh ID。Web/CLI 可继续使用当前 job ID；MCP 每个 extract/transcribe call 生成同格式 ID。相同输入再次真实执行是新 ID，不能按 BV、路径或正文 hash 去重。
- 排队/运行不进历史。open journal 只用于 crash recovery，不进入 list、不占 10 条。
- 终态只有 `success`、`partial`、`failure`。`need_login`、`no_subtitle`、`language_unavailable`、`subtitle_body_empty`、参数错误和中断都是 failure reason，不扩张主状态。
- `success`：所有选中的 URL/P/local-audio child 都产生至少一个可用 track/body。
- `partial`：至少一个 child 有逻辑结果，且至少一个 child/track 失败、无结果或 ASR 失败。
- `failure`：没有任何可用逻辑结果，包括全量接口 error、need-login、参数错误、全量无字幕。
- overall status 必须从 child/track outcome 计算；不得复制 `service.py:520` 的 live job `done`。
- `completed_at` 使用 UTC epoch；`completion_seq` 是数据库事务内单调整数，作为同时间稳定次序。展示按 `completion_seq DESC`，回看/再导出不更新它。

为实现“每次调用一个终态记录”，`begin` 先写 open journal；正常结束在 `complete` 中原子移动为 record。另一个进程在 start/read 时只为已过 lease 的 open invocation 写一次 `failure/interrupted` record，使用条件更新防止双重恢复。heartbeat 必须由独立 daemon 更新，避免模型加载阻塞主线程时误判。建议 lease 可配置，默认短于用户可接受的首屏恢复等待且明显长于正常心跳间隔。该 crash recovery 是 H05 纵向 ticket 的核心，不应退化成未说明的限制。

### 6.3 持久化布局

推荐 stdlib `sqlite3`，数据库默认在模块根 `DATA_DIR` 下的独立 history DB。原因：三进程共享、事务/唯一键/迁移、无需新依赖、可直接隐藏容量控制。每次操作新连接；启用 WAL、foreign keys 和有限 `busy_timeout`；终态提交与淘汰使用 `BEGIN IMMEDIATE`。

推荐逻辑表：

- `history_records(record_id PK, schema_version, entrypoint, operation, status, reason, created_at, started_at, completed_at, completion_seq UNIQUE AUTOINCREMENT, request_json, summary_json, error_json)`
- `history_children(record_id, ordinal, input_index, page_no, part, source_kind, status, identity_json, provenance_json, error_json, PRIMARY KEY(record_id, ordinal))`
- `history_tracks(record_id, child_ordinal, track_ordinal, source, language, language_doc, body_zlib_json BLOB, content_hash, provenance_json, PRIMARY KEY(...))`
- `history_export_receipts(record_id, artifact_id, format, path, created_at, size, sha256)`；只记录用户输出，不参与 snapshot 淘汰删除。
- `open_invocations(invocation_id PK, owner_token, heartbeat_at, request_json, ...)`；不属于历史列表。

`body_zlib_json` 用 UTF-8 JSON 序列化后 zlib 压缩，正文完整存在历史 DB 内，不另建可能被误删的快照目录。列表查询只读 summary columns，不加载正文。迁移用 `PRAGMA user_version` 事务执行；未知更高版本或损坏 DB 必须报可恢复错误并保留原文件，不能静默重建。

### 6.4 Child 与 result snapshot

- batch：每个 normalized URL 对应一组 child；multi-P：每个选中的 P 是一个 child，带 `input_index`、`page_no`、`part`、`cid`。失败的 URL 在视频信息取得前也可有一个 `page_no=null` 的 failure child。
- 每个成功 child 保存一个或多个 track snapshot；normal subtitle/ASR 的 track 都保存 `[{from,to,content}, ...]` 原 body 和 source metadata。这样 `subtitles.render` 可在无网络、无 ASR、无原文件时重建 SRT/VTT/TXT/JSON/MD。
- native track：保存 `source=cc|ai_subtitle`、`lan`、`lan_doc`、页面/分 P 身份；不要保存 `subtitle_url`、auth query、request headers。
- ASR track：保存 `source=asr`、机器转写标识、`model_id`、实际 `device`、`timestamp_source`、language=zh 和必要的音频身份。当前这些字段的可用来源见 `biliscribe/asr.py:21-28,149-165` 和 `service.py:215-222`。临时 wav 永不保存。
- source identity 保存规范化 BVID/aid/cid/page 和可安全重建的普通 URL，不保存原始带签名字幕 URL。local-audio 保存规范化本地路径，但再执行必须重新进行现有 MCP audio allowlist 和大小/时长校验。
- 错误只保存 `reason`、稳定 message 和 child 标签；不得保存 cookie、认证 header、signed URL、原始 HTTP dump。history 写入失败作为附加 `history_save_error` 报告，现有用户导出仍然有效。

### 6.5 10 条和淘汰

- 上限按 terminal history record 计数；一次 batch/multi-P 只占一条，child、page、language、track 和 format 不额外占配额。
- 成功、partial、failure 都计数；open/running 不计数。
- 写入 record 后，在同一 SQLite 事务中按最旧 `completion_seq` 删除超过 10 条的 record 及其 child/track/receipt rows。
- 淘汰只删数据库拥有的历史行；绝不根据 receipt/request 中的 path 删除文件。原始用户导出、历史再导出、本地音频、模型缓存均保留。
- 再导出期间在单一读事务/连接中读取 body，避免并发淘汰造成半成品。

### 6.6 查看与再导出

- 查看不更新 `completion_seq`、不新增 record。详情可 stat 原输出并显示 `available|missing|unreadable`，但原文件状态不决定 snapshot 是否可再导出。
- snapshot 可用且原文件失效：提示“原文件失效”，允许从历史再导出。snapshot 缺失/损坏：明确不可恢复，不伪造成功。
- 再导出调用现有 pure renderer `biliscribe/subtitles.py:91-102`，并统一走防覆盖 writer。新生成文件是用户输出，历史记录只追加 export receipt。
- Web 下载/查看文件使用 `record_id + artifact_id`，服务端从 DB 验证 artifact 属于该 record 后再校验允许输出根；不继续把任意 path 作为唯一授权。
- CLI 可选择 `--out`，因为它运行在用户当前进程。MCP 默认只写 `BILISCRIBE_MCP_OUTPUT_DIR`，不接受历史 artifact 任意跳转；如果最终 spec 允许 MCP 自定义根，也必须沿用明确的目录策略。

## 7. 入口契约建议

### Web

- `POST /api/extract` 仍返回 `job_id`；该 ID 同时作为 terminal history record ID。
- `GET /api/history?limit=10`：summary，按 completion descending。
- `GET /api/history/{record_id}`：detail，含 children/tracks/error/exportable formats；默认不改变 record。
- `POST /api/history/{record_id}/export`：`formats` + 受控 destination；返回 artifacts/collisions/warnings，不创建 task record。
- `GET /api/history/{record_id}/artifacts/{artifact_id}`：受控文件访问。
- UI 在现有表单和结果卡附近增加“最近记录”卡，展示完成时间、入口、success/partial/failure、标题/批次概要、CC/AI/ASR 来源；详情内提供再导出。刷新、查看和再导出不触发 `/api/extract`。

### CLI

- 保留 `biliscribe extract ...`，每次执行自动记录 history。
- 新增 `biliscribe history list [--limit 10]`、`biliscribe history show <record-id>`、`biliscribe history export <record-id> --fmts srt,md --out <dir>`。
- history 命令使用同一 DB 默认路径；从不同 cwd 启动仍指向同一历史。

### MCP

- `extract_subtitles` 与 `transcribe_local_audio` 每次 valid tool invocation 自动写一条 history；异常路径也要写 failure 后重抛。
- 新增 `list_local_history`、`get_local_history`、`reexport_local_history`。前两者不生成任务；再导出不改 completion order、不访问 Bilibili/ASR。
- `get_capabilities` 不生成 history；其工具集合测试需要从当前三工具集合更新，见 `tests/test_mcp.py:12-16`。
- 所有日志继续避开 stdio JSON-RPC stdout；MCP 对原音频路径的校验链保持在 `mcp_server.py:46-87`，历史 reexecution 不能绕过。

### Cloud

- 不修改 `site/` Worker，不增加云端 history endpoint、DB 或共享语义。`site/worker.mjs:660-676` 保持现有仅字幕、无历史路径。

## 8. 现有测试 seam 与推荐测试位置

| seam | 证据 | 建议 |
|---|---|---|
| `extract_one` 公共结果 | fake Client + tmp output 已有，见 `tests/test_core.py:97-164,261-343` | mock URL/P、字幕、ASR，断言一个 invocation 的 child/track snapshot；不依赖私有渲染细节 |
| `JobManager.create/get` | worker 可关闭、queue item 可直接驱动，见 `tests/test_core.py:433-467,526-545` | 断言 Web/CLI 一次提交一个 terminal record；禁止只测 internal dict |
| `subtitles.render` | SRT/VTT/TXT/MD 和边界已有，见 `tests/test_core.py:25-80` | 用同一 fixture 比较历史再导出与原导出；断言无需网络/ASR |
| Web app | 当前 `create_app()` 无依赖注入；审计已用 monkeypatch 运行 FastAPI mock，见 `evidence/audit_checks.py` | 给 `create_app` 增加可选 `JobManager/LocalHistory` 注入 seam；通过 `TestClient` 测 list/detail/export、missing file、snapshot fallback |
| CLI parser/main | 默认参数已测，见 `tests/test_core.py:526-534`；执行函数在 `cli.py:85-122` | `main([...])` + mocked coordinator 测每个 command 只产生预期 record 数 |
| MCP tools | 已有 registry/capability/export/allowlist 测试，见 `tests/test_mcp.py:12-52` | 更新 exact tool set；mock `_get_engine`、probe/transcode，断言 extract/transcribe 各一 record，history tools 为零 |
| SQLite store | 当前无测试 | 以临时 DB 测 completion order、tie sequence、10 条淘汰、幂等、restart、migration/corruption、并发 writer、外部文件不删 |

测试原则：在最高 public seam 观察行为；不读取 SQLite 私有 schema 来替代 list/get，只有在 migration 兼容测试中直接制造旧 DB fixture。所有测试使用 `%TEMP%`/pytest `tmp_path`，mock B 站和 ASR，不打印 credentials/env。

## 9. Suggested vertical tickets and real dependency graph

这些是给 `/to-tickets` 的候选，不是已发布 tickets。编号只是依赖引用。

### H01 — Shared durable history and Web terminal capture

**Blocked by:** None（can start immediately）

**Delivers:** Web 一次 POST extract 产生一条 terminal record；SQLite 保存 summary/children/normal subtitle+ASR bodies；成功、partial、failure 状态重新归并；最多 10 条；Web 可列出和查看记录，重启后仍在。

**Why vertical:** 新 store、extract snapshot hook、JobManager finalize、FastAPI/UI history list/detail、mock integration tests 一起完成。

**Acceptance:** batch 和多 P 只有一个 record；全失败/部分失败/成功均可查看；重复真实提交 ID 不同；查看不新增；刷新 Web 服务后仍可读；第 11 条只淘汰最旧 DB snapshot。

### H02 — Offline re-export from Web history

**Blocked by:** H01

**Delivers:** Web detail 可从未删除的 track body 再导出所选格式；原文件移动/删除/不可读时仍能提示并从 snapshot 导出；新文件防覆盖，且不访问 Bilibili/ASR。

**Why vertical:** renderer+writer、history detail/export API、artifact download、Web UI action、no-network/no-engine tests。

### H03 — CLI shared history access and re-export

**Blocked by:** H01, H02

**Delivers:** CLI extract 自动写共享 history；`history list/show/export` 从同一 DB 工作；再导出复用 H02 的 snapshot writer，不新增 record。

**Why vertical:** CLI parser/main、shared history、Web 产生的 record 在 CLI 可见，CLI 产生的 record 在 Web 可见，端到端测试。

### H04 — MCP extraction/transcription history and history tools

**Blocked by:** H01, H02

**Delivers:** `extract_subtitles` 和 `transcribe_local_audio` 每次产生一条 record；新增 list/get/reexport 三工具；ASR provenance 和本地路径策略保留；MCP 与 Web/CLI 互读。

**Why vertical:** MCP tool registration、terminal failure handling、snapshot、history API/tool contract、FastMCP tests 和跨入口读取。

### H05 — Crash-safe, concurrent terminal reconciliation

**Blocked by:** H01

**Delivers:** open journal/heartbeat/expired lease recovery；并发写不会漏记录或重复记录；同一 terminal event 幂等；一次再导出与淘汰并发不会读到半条 snapshot。

**Why vertical:** begin/complete/restart behavior 通过 public `LocalHistory` 和真实进程入口可演示；H03/H04 完成前可先用 Web/temp DB 验证，二者随后加入跨入口回归。

**Dependency note:** H02 与 H05 可并行；H03、H04 真正依赖 H01+H02。若最终团队决定不接受 hard-kill 恢复，必须在 spec 明示 limitation，不能悄悄把“一次调用一个终态记录”解释成只覆盖正常返回。

## 10. 最终限制

- 本轮未运行测试/产品/真实网络/真实 ASR；真实登录、字幕 CDN、SQLite 跨进程和 Windows 文件争用仍属未验证。
- `backend-probes.json` 提供的是 mock 证据；它足以确认当前公开编排的状态归并矛盾，但不能外推为真实 B 站接口分类或性能。
- 当前 dirty 产品改动可能继续变化；本文所有 exact pointers 对应审计时工作区，实施 spec 应重新核对。
- 本报告只提出设计和票据依赖，不修改产品代码，也不发布 spec/tickets。

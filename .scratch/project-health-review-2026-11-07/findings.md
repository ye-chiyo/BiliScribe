# 可处理的问题清单

日期：2026-11-07。以下为检查产生的工作项；标签 `ready-for-agent` 表示证据已整理，不表示本轮授权修改代码。未复现风险与新增历史需求分别见报告和历史规格。复现脚本均使用mock/临时目录；本轮未修复。

## F01 / P1：Worker 缓存跨会话复用

标签：`ready-for-agent`。矩阵：S05、SEC02。

- 触发：两会话在同一 Worker 实例请求相同视频/P/资源，第一会话先缓存正文，第二会话本来无正文读取权限。
- 实际：未缓存的对照请求失败；缓存后第二会话不发正文请求就拿到第一会话文本。
- 来源：`site/worker.mjs:14,459,531–547`。证据：[脚本](evidence/cloud-session-repro.mjs)、[结果](evidence/cloud-session-repro.json)，父代理独立重跑exit0。
- 建议：缓存键/查找应绑定授权范围，必要时重新校验权限；元数据与正文采用一致策略。
- 验收：原会话缓存不能使另一会话绕过拒绝；同会话缓存收益保留。生产实例/受众未知，不能宣称发生过真实泄漏。

## F02 / P1：同语言不同轨道互相覆盖

标签：`ready-for-agent`。矩阵：S04、X01、X03。

- 触发：同P两条不同资源均为 ai-zh，均被选择。
- 实际：tracks=2、files引用=2、unique_paths=1，两个引用内容均为第二条正文。
- 来源：`biliscribe/service.py:302–312`；Worker也生成同名结果。证据：[EDGE](evidence/extraction-edge-results.json) 的 same_language_tracks。
- 建议：用稳定轨道身份消歧文件名，并采用安全不覆盖策略。
- 验收：同语言多资源每条正文均可独立找回、计数与路径对应。当前仅受控输入，真实同语言轨道频率未知。

## F03 / P2：后续轨道失败隐藏先前产物

标签：`ready-for-agent`。矩阵：S07、Q03、H08。

- 触发：第一轨导出成功，第二轨正文请求抛出BiliError。
- 实际：文件仍在磁盘，Job结果却为error且files=[]，积累的正文/结果未返回。
- 来源：`biliscribe/service.py:264–269,302–312,502–506`。证据：EDGE hidden_partial_files。
- 建议：保留已成功子结果，并以partial和逐项reason报告；不只保留最终异常。
- 验收：结果枚举真实成功文件，失败轨道明确；历史保存相同完整结果，不误报全成功。

## F04 / P2：对象正文进入缓存并导出成功

标签：`ready-for-agent`。矩阵：S03、S05、X01。

- 触发：HTTP JSON body字段为非空object。
- 实际：fetch/cache命中均返回dict，JSON导出status=ok且body仍为object。
- 来源：`biliscribe/api.py:702–747`、`biliscribe/subtitles.py:63–65`。证据：EDGE malformed_body_export/cache。
- 建议：在读取响应和缓存处验证正文结构，保留解析错误，拒绝污染缓存/成功导出。
- 验收：对象、字符串、无效条目有明确策略；正常数组和可容忍缺字段行为保持。

## F05 / P2：非法格式误报为无字幕

标签：`ready-for-agent`。矩阵：S03、X01、U03。

- 触发：本地入口传全非法格式。
- 实际：轨道和正文已取到，但files=[]，最后返回no_subtitle/subtitle_absent。
- 来源：`biliscribe/service.py:147,328–338`；Web模型及MCP/CLI入口未前置约束。
- 证据：[BE](evidence/backend-probes.json)、[MCP](evidence/cloud-mcp-repro.json)。
- 验收：处理前返回参数错误；未知/空/混合格式口径明确，跨入口对齐；不把格式错误记成真实无轨。

## F06 / P2：下载后时长超硬上限仍放行

标签：`ready-for-agent`。矩阵：A03。

- 触发：页面duration=7200，上限=7200，下载info duration=7300。
- 实际：3%容差允许通过并转换音频；下载后没有硬上限复查。
- 来源：`biliscribe/audio.py:34–38,120–127,88`。证据：EDGE duration_limit。
- 验收：归属容差与资源硬上限分别执行；不能因时长近似而超过配置上限；失败也清理临时数据。

## F07 / P2：force空转写伪造字幕不存在

标签：`ready-for-agent`。矩阵：A01。

- 触发：force跳过查询，引擎返回空片段。
- 实际：subtitle_absent_pages=[1]，reason=subtitle_absent，声称字幕接口没返回轨道。
- 来源：`biliscribe/service.py:158–171,328–338`。证据：EDGE force_empty，假查询函数被调用即抛错但未调用。
- 验收：force仍跳过字幕查询；空转写与成功确认无轨分开，不生成伪造的absence证据。

## F08 / P2：ASR必要溯源未完整随结果保留

标签：`ready-for-agent`。矩阵：A05、H04/H09。

- 实际：SRT/VTT/TXT未保留完整伴随元数据，MD只有机器标签；JSON完整。MCP直接结果无timestamp_source。
- 来源：`biliscribe/subtitles.py:68–77,100–102`、`biliscribe/mcp_server.py:184–195`。
- 证据：EDGE export_provenance、MCP asrProvenance。
- 验收：机器标识、来源、模型、设备、时间戳来源可随导出/返回结果追踪；可采用sidecar/关联元数据保证格式兼容；历史和再导出保留这些字段。

## F09 / P2：partial被网页汇总为全部成功

标签：`ready-for-agent`。矩阵：Q02、U01。

- 实际：子卡显示部分完成/P2错误，汇总仍绿色完成，toast仍提取完成。
- 来源：`biliscribe/web/static/index.html:777–782,822`，partial被计入okN且使用okN==results.length判全部成功。
- 证据：[WEB](evidence/web-review.md)、已核验截图health-02-partial。
- 验收：partial不提升为全部成功；单视频多P、混合批量、全失败有正确汇总，已有文件仍可访问。

## F10 / P2：轮询错误后页面持续禁用

标签：`ready-for-agent`。矩阵：Q02、U01。

- 实际：持续404/null时一直排队0%，开始按钮禁用；error对象直接return，异常catch为空。
- 来源：`biliscribe/web/static/index.html:732–748`。
- 证据：WEB、已核验截图health-03-missing-job；真实服务器unknown_job确认为404/error对象。
- 验收：任务不存在给出失效提示并恢复操作；短暂网络错误可有限重试，持续错误有明确恢复路径。

## F11 / P2：自定义导出目录与下载根冲突

标签：`ready-for-agent`。矩阵：X03、SEC03。

- 实际：API接受out_dir并导出成功，但download只允许默认根，返回403。
- 来源：`biliscribe/web/server.py:21–28,84–95,108–116`。
- 证据：BE custom_output_download。
- 验收：入口明确拒绝不支持的目录或通过受控产物授权支持；不能简单取消下载根检查。普通网页尚无自定义目录输入，影响主要是API调用。

## F12 / P2：云端登录失效被当成离线

标签：`ready-for-agent`。矩阵：S06、U01。

- 实际：nav明确返回-101时，status捕获所有异常并offline=true。
- 来源：`site/worker.mjs:118–127,164–173`。
- 证据：[subtitle-audit.md](evidence/subtitle-audit.md) F07的虚构扫码/状态复现与源码。
- 验收：auth_required提示重新登录；网络不可达保留offline语义，不删除仍可能有效的本地状态。

## F13 / 待决风险：本地轨道缓存保存完整签名URL

标签：`needs-info`。矩阵：SEC01、S05。确认的是存储行为，规范适用范围与修改必要性尚待决定，不计入确定bug。

- 实际：完整track字典落盘，包含字幕URL签名查询；现有ownership规格第14项限制“诊断信息”，是否覆盖正常运行缓存有范围歧义。
- 来源：`docs/spec-subtitle-ownership.md:58`、`biliscribe/api.py:204–209,520–530`。
- 证据：subtitle-audit F01的隔离缓存虚构签名结果；cloud-mcp-audit R02。
- 后续：先明确正常缓存的签名存储/有效期/访问策略，再决定刷新方式；新历史已经明确不保存签名，不可复用不加筛选的track序列化。

## F14 / P3：页面能力文案沿用无ASR口径

标签：`ready-for-agent`。矩阵：B01、U01。

- 实际：同页ASR默认勾选，下方仍写“不包含语音识别”。
- 证据：WEB health-01-start / health-04-mobile，当前HTML使用提示。
- 验收：说明现有字幕优先、仅确认无轨且启用时本地回退、可选依赖；云端仍不支持ASR，不能改成四入口同能力。

## 其他事项的处理

半毫秒舍入、Protobuf空消息语义、重复导出承诺、MCP输出策略、会话重放与worker竞态见主报告风险节。它们不混入上述确定问题计数。每项实际修复时可迁入独立维护topic/实现ticket，保留本报告证据链接；本轮没有关闭或修改既有维护issue。

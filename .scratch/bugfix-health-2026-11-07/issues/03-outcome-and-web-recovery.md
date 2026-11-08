# 03：统一终态并恢复网页异常

**What to build:** partial、force 空转写和参数错误在结果与页面中保持正确语义；任务轮询失效时停止加载、恢复操作并给出明确提示。

**Blocked by:** 01 — preserve partial results; 02 — validate input and body.

**Status:** ready-for-human — implementation and mocked browser verification complete

**Spec:** [../spec.md](../spec.md)

关联问题：F07、F09、F10、F14；矩阵 Q02、U01、A01。

- [x] Job/结果终态按实际 child 结果归并；有可用文件但另有错误时显示 partial。
- [x] 网页单视频、多 P 和批量结果只有全部成功时显示绿色完成；partial 使用非成功汇总且保留可下载文件。
- [x] force ASR 成功执行但未识别文字时返回独立原因，`subtitle_absent_pages` 不伪造。
- [x] 轮询收到 404/not_found、永久无效 JSON 或重试耗尽时停止定时器、恢复按钮并提示恢复动作；短暂错误有有限重试。
- [x] 页面能力说明改为 CC/AI 优先、确认无轨且启用时回退本地 ASR，云端能力不被暗示为本地同等。
- [x] FastAPI + Playwright 走通成功、partial、轮询丢失三类旅程；控制台错误和网络请求作为证据。

## Evidence

- `JobManager` 按实际 child results 归并为 `done`、`partial`、
  `no_subtitle`、`asr_empty`、`asr_error` 或 `error`。成功文件存在时保留
  `partial`，不再因为循环只写了成功路径就覆盖为 `done`。
- `extract_one` 对“已有成功文件、但另有分P无字幕或正文为空”的视频返回
  `partial` 和 `reason=partial_pages`，避免在多P内部再次误报全部成功。
- `extract_one` 对 force ASR 空结果新增 `asr_empty_pages`、`reason=asr_empty`
  和 `asr_empty` status；非 force 的已确认无轨行为保持不变。
- 页面终态集合覆盖 partial、无字幕、空转写、ASR 错误和登录失效。轮询改为
  单次链式定时器，404/not_found 立即停止，网络或 JSON 故障最多尝试三次并
  使用递增延迟；所有停止路径都恢复按钮并显示恢复动作。
- 成功、单视频 partial、多 P/批量 partial、404、三次无效 JSON 和三次网络
  耗尽均由真实 Chromium 执行。成功/partial 无控制台错误；404 与显式
  aborted network 只产生预期的浏览器网络错误，没有未捕获 JavaScript 异常。
- 可重放 harness 与结果：
  [浏览器证据](../evidence/ticket03-browser-evidence.md)；
  [FastAPI harness](../evidence/ticket03_browser_harness.py)；
  [Playwright CLI 旅程](../evidence/ticket03_browser_check.mjs)。
- 2026-11-08 review fix：页面删除独立的 terminal 集合、阶段完成集合、结果徽标 cascade、详情 cascade 和 toast cascade，统一由 `JOB_STATUS_META` 声明 `terminal`、`finishStages`、`category`、结果文案和 toast。后端终态标签收敛到 `JOB_STATUS_LABELS`。
- 浏览器 harness 新增 `no_subtitle`、`asr_empty`、`asr_error` 和普通 `error` 终态断言；成功、单视频/批量 partial、四种失败终态、404、无效 JSON 和网络重试耗尽均由真实 Chromium 执行。

## Verification

- `python -m pytest -q`：144 passed
- `python -m unittest tests.test_offline_maintenance -v`：5 passed
- `python -m compileall -q biliscribe`：passed
- `site`: `npm ci`、`npm run build`、`npm test`：66 passed
- 内联页面脚本 `node --check`：passed
- Playwright CLI harness：success、partial single、partial multi-P/batch、
  polling 404、invalid JSON exhaustion、network retry exhaustion passed
- `git diff --check`：passed

## Remaining Boundary

- 浏览器旅程使用 FastAPI harness 和合成作业结果；Bilibili、下载器和 ASR
  保持 mock，符合本仓库不访问真实服务或凭证的测试规则。
- 404 和显式网络中断会由 Chromium 自身记录预期的资源加载错误；页面没有
  未捕获异常，并且两种失败均已恢复按钮。

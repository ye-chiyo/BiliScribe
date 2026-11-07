# 03：统一终态并恢复网页异常

**What to build:** partial、force 空转写和参数错误在结果与页面中保持正确语义；任务轮询失效时停止加载、恢复操作并给出明确提示。

**Blocked by:** 01 — preserve partial results; 02 — validate input and body.

**Status:** ready-for-agent

**Spec:** [../spec.md](../spec.md)

关联问题：F07、F09、F10、F14；矩阵 Q02、U01、A01。

- [ ] Job/结果终态按实际 child 结果归并；有可用文件但另有错误时显示 partial。
- [ ] 网页单视频、多 P 和批量结果只有全部成功时显示绿色完成；partial 使用非成功汇总且保留可下载文件。
- [ ] force ASR 成功执行但未识别文字时返回独立原因，`subtitle_absent_pages` 不伪造。
- [ ] 轮询收到 404/not_found、永久无效 JSON 或重试耗尽时停止定时器、恢复按钮并提示恢复动作；短暂错误有有限重试。
- [ ] 页面能力说明改为 CC/AI 优先、确认无轨且启用时回退本地 ASR，云端能力不被暗示为本地同等。
- [ ] FastAPI + Playwright 走通成功、partial、轮询丢失三类旅程；控制台错误和网络请求作为证据。

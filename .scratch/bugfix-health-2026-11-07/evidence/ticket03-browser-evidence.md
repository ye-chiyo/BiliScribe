# Ticket 03 浏览器验收证据

日期：2026-11-08（Asia/Shanghai）

## 复现方式

1. 启动确定性 FastAPI harness：

   ```powershell
   python `
     .scratch\bugfix-health-2026-11-07\evidence\ticket03_browser_harness.py
   ```

   harness 从仓库读取真实 `biliscribe/web/static/index.html`，只模拟
   `/api/status`、`/api/extract`、`/api/jobs/*` 和下载响应。它不访问
   Bilibili、音频或 ASR。

2. 使用 Playwright CLI 重放全部旅程：

   ```powershell
   npx --yes --package @playwright/cli playwright-cli `
     -s=ticket03_replay open http://127.0.0.1:8876/
   npx --yes --package @playwright/cli playwright-cli `
     -s=ticket03_replay run-code `
     --filename .scratch\bugfix-health-2026-11-07\evidence\ticket03_browser_check.mjs
   ```

## 结果

### 成功

- 单视频结果使用 `ok-badge`。
- 汇总为 `完成 · 1 条字幕轨 · 1 个文件`。
- 开始按钮恢复，下载文件可见。
- 浏览器控制台无错误，所有 API 请求为 200。

### 部分成功

- 单视频、多 P 和批量结果均使用 `warn-badge`。
- 批量/多 P 旅程保留两个下载文件，汇总为
  `部分成功 · 0/2 个视频完全成功 · 2 个文件已保留`。
- 单视频旅程保留一个下载文件，汇总为
  `部分成功 · 0/1 个视频完全成功 · 1 个文件已保留`。
- 开始按钮恢复；浏览器控制台无错误，所有 API 请求为 200。

### 轮询丢失

- `/api/jobs/loss` 返回 404 后立即停止轮询。
- 页面显示 `任务记录已失效`，百分比显示 `已停止`。
- 开始按钮恢复；唯一预期控制台错误和失败网络响应是显式构造的 404。

### 无效 JSON 与离线耗尽

- 每次作业最多读取三次状态。
- 无效 JSON 在第三次失败后停止，显示恢复指引并恢复按钮。
- 被 Playwright 显式中断的网络请求在第三次失败后停止，显示恢复指引并恢复按钮。
- 失败请求仅来自显式 `route.abort('failed')` 的 offline 场景。

### 统一状态元数据回归

- `JOB_STATUS_META` 统一驱动终态轮询、阶段完成状态、结果徽标、详情文案和 toast；新增状态无需在多处 cascade 中重复声明。
- `no_subtitle` 显示黄色“未找到所选语言”；`asr_empty` 显示黄色“未识别到文字”；`asr_error` 显示红色“转写失败”；普通 `error` 显示红色“失败”。
- 上述四种终态、成功、单视频 partial 和批量 partial 均恢复开始按钮；404、无效 JSON 和网络重试耗尽均显示 `已停止`。

## 截图

- [成功](ticket03-success.png)
- [批量与多 P 部分成功](ticket03-partial.png)
- [单视频部分成功](ticket03-partial-single.png)
- [轮询 404 恢复](ticket03-polling-loss.png)

## 证据边界

harness 验证真实页面 JavaScript、FastAPI 响应形态和浏览器网络事件；Bilibili、
下载器、本地音频和 ASR 均由已确认结果替代。真实 Bilibili 和模型运行不属于
Ticket 03 的页面终态验收。

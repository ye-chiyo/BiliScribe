# 本地网页实际入口走查

日期：2026-11-07。源代码为当前工作区；浏览器为 Playwright CLI 的独立 `biliscribe-health` 会话。

## 环境与方法

`ui_server.py` 在 127.0.0.1:8877 启动原 create_app、原 HTML 和原 JobManager。认证状态固定为 `AUDIT-MOCK`，任务执行负载只返回受控结果，所有输出在 OS 临时目录。未读取真实凭证、未发真实 B 站请求。ASR结果是渲染fixture，不代表网页真实跑过音频下载/转写。

截图均已实际打开检查。浏览器已关闭；临时服务已按脚本身份核对后停止，8877监听已清理。初始正常页面 console error=0；故障注入阶段的 404 console 为预期注入结果。

## 步骤与观察

| 步骤 | 实际操作与健康度 | 截图/证据 |
|---|---|---|
| 1 | 打开当前本地页面，默认中文/MD与 ASR 勾选可见；说明文案仍写不包含语音识别，F14 | `output/playwright/health-01-start.png` |
| 2 | 填入样例分 P 链接，取消 ASR 勾选以隔离负载，提交；fixture 返回 partial 与 P2 ASR 错误。子卡显示部分完成，汇总却绿色完成，F09 | `output/playwright/health-02-partial.png`；HTML 777–782、822 行 |
| 3 | 对实际轮询路由注入 HTTP404、JSON null；页面持续排队0%，按钮禁用，未显示失联/任务失效提示，F10 | `output/playwright/health-03-missing-job.png`；HTML 736–747 行 |
| 4 | 清除故障路由并刷新；调整390×844，完整页面可显示，文档宽度390、viewport390、无超宽元素。示例按钮与长 placeholder 文本局部贴近，属低影响布局观察 | `output/playwright/health-04-mobile.png`；DOM尺寸读数 |
| 5 | Tab 后焦点进入账号按钮，textarea 有一个关联 label；仅覆盖基本焦点入口，不代表完成全键盘/读屏合规验证 | DOM：focusedId=acctChip，textarea.labels.length=1 |

## 局限

未进行真实扫码、注销、用户凭证过期和真实云端页面走查；未对所有控件进行键盘导航/对比度/读屏验证。故障注入不是线上故障证明。原服务状态、部署版本和用户已有会话均不由这些截图确定。

错误 ref e97 在重新渲染后失效时已重新抓取 snapshot 并改用 e147；第一张尚未触发故障的同名截图被废弃，最终 health-03 是复现故障后重新捕获并打开核验的版本。

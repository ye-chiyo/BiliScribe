# 健康检查 bug 修复集成报告

日期：2026-11-08（Asia/Shanghai）

## 范围与分支

- 固定点：`main` 的 `5e2ce5d461fe71866cb00b36257585124cf2bf37`
- 集成分支：`codex/bugfix-health-integration`
- 本轮完成：Tickets `01`、`02`、`04`、`06`、`07`
- 本轮未实施：Tickets `03`、`05`、`08`；本地历史功能工作包也未启动

进度可观测性先作为产品基线提交为 `cb3312d`，健康检查、历史规格和修复规划随后独立提交为 `5e2ce5d`。五个 ticket 各自在独立分支实现，经 merger 逐票合入集成分支。

## 最终行为

- 同语言的不同字幕资源使用稳定、非凭据派生的身份，避免本地与云端同名覆盖。
- 后续轨道、分 P 或视频失败时，已有成功结果保留；有文件且另有失败时返回 `partial`，全部失败时保留首个底层错误。
- 本地 Web、CLI、MCP 和云端在昂贵处理前拒绝空、未知或混合格式；非法字幕正文/片段字段不会进入缓存或成功导出。
- 下载器报告时长和 ffprobe 实测时长都受同一硬上限约束；不确定实际时长时拒绝转码，异常路径继续清理临时目录。
- 云端轨道与正文缓存按哈希后的会话授权作用域隔离；无权限的第二会话不会命中第一会话缓存。
- 云端登录状态仅将明确鉴权失败标为 `auth_required`，真实 transport failure 标为 `offline`，其他 HTTP/API 错误使用 `upstream_api_error`；正文 403 仍走签名刷新。
- 本地与云端对 HTTP 401、403、429、其他状态和真实连接错误采用一致 reason 枚举。
- 普通字幕、ASR 和 MCP 文件使用排他 writer；重复导出采用 `name.2.ext` / `name.asr.2.ext`。

## 提交

| 提交 | 内容 |
|---|---|
| `d8666fe` | 合入 Ticket 06 云端缓存会话隔离 |
| `8d7883a` | 合入 Ticket 04 下载音频硬上限 |
| `dc60a6c` | 合入 Ticket 01 部分结果与安全导出 |
| `824dc82` | 合入 Ticket 02 格式与正文校验 |
| `0c0b886` | 合入 Ticket 07 云端鉴权状态 |
| `30cf8f0` | 第一次 Standards/Spec 审查修复 |
| `a282904` | 第二次审查修复：片段字段与上游错误分类 |
| `3c67b6f` | 最终双栈 HTTP reason 对齐 |

## 验证

- Python 默认 pytest：134 passed
- 离线维护 unittest：5 passed
- Worker：`npm ci`、构建和 `npm test` 全通过，66 passed
- `compileall -q biliscribe`：通过
- `git diff --check`、两个合并方向的空白检查：通过
- 测试中未访问真实 B 站、未使用真实 Cookie/模型；密钥模式扫描为 0
- 复审固定点：`5e2ce5d...HEAD`；最终 Standards/Spec 复审无剩余 P1/P2 规格缺口

## 剩余验收与后续

- `06`、`07` 标记为 `ready-for-human`：真实 B 站账号权限差异、过期 Cookie、WAF/网络故障和已部署 Worker 尚未在线验收。
- `01` 的真实同语言多轨样本和跨进程/网络文件系统并发压力测试尚未验收。
- 真实上游若出现新的字幕正文 schema，首版会稳定拒绝为 `subtitle_parse_error`；取得脱敏样本后再扩展契约。
- `extractOne` 的单轨处理拆分和显式 extraction context 属于可延后的架构优化，不阻断本轮 bugfix。
- 下一 frontier 为 `03`、`05`、`08`，依赖已由本轮 `01`/`02` 解除。

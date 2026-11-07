# 08：统一 Web 输出目录与下载权限

**What to build:** Web 不再接受“能写但无法下载”的矛盾目录；越界输出在任务创建前被拒，合规定义根内的结果可以受控下载。

**Blocked by:** 01 — safe export writer and artifact identity.

**Status:** ready-for-agent

**Spec:** [../spec.md](../spec.md)

关联问题：F11；矩阵 X03、SEC03。

- [ ] Web API 的 `out_dir` 仅接受服务端允许根内的目录，越界/任意绝对路径在工作创建前返回稳定参数错误。
- [ ] 默认输出目录行为保持；成功结果能够通过受控路径或 artifact ID 下载。
- [ ] 下载继续 resolve 后验证根目录，不能通过 `..`、前缀相似路径、符号链接或任意 path 参数逃逸。
- [ ] 不把 Web 修复扩展为 MCP 现有输出策略变更；两者能力边界分别记录。
- [ ] FastAPI 测试覆盖默认根、合法子目录、越界目录、缺失文件和路径前缀；不写真实用户目录。

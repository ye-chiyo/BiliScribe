# 08：统一 Web 输出目录与下载权限

**What to build:** Web 不再接受“能写但无法下载”的矛盾目录；越界输出在任务创建前被拒，合规定义根内的结果可以受控下载。

**Blocked by:** 01 — safe export writer and artifact identity.

**Status:** ready-for-human — implemented on `codex/fix-08-web-output-contract/worktree`

**Spec:** [../spec.md](../spec.md)

关联问题：F11；矩阵 X03、SEC03。

- [x] Web API 的 `out_dir` 仅接受服务端允许根内的目录，越界/任意绝对路径在工作创建前返回稳定参数错误。
- [x] 默认输出目录行为保持；成功结果能够通过受控路径或 artifact ID 下载。
- [x] 下载继续 resolve 后验证根目录，不能通过 `..`、前缀相似路径、符号链接或任意 path 参数逃逸。
- [x] 不把 Web 修复扩展为 MCP 现有输出策略变更；两者能力边界分别记录。
- [x] FastAPI 测试覆盖默认根、合法子目录、越界目录、缺失文件和路径前缀；不写真实用户目录。

## Evidence

- `biliscribe/web/server.py` 新增单一服务器端根目录策略。默认 `OUTPUT_DIR` 始终允许；可选 `BILISCRIBE_WEB_ALLOWED_ROOTS` 使用 `os.pathsep` 分隔附加根（Windows 为 `;`）。`POST /api/extract` 在登录检查、JobManager、ASR 和网络工作之前解析并验证 `out_dir`，越界、`..`、前缀相似兄弟目录和符号链接/junction 逃逸均返回 HTTP 400 `invalid_output_directory`。
- `GET /api/download` 复用完全相同的根目录策略；解析后的目标不在允许根内返回 HTTP 403 `forbidden`，允许根内但文件不存在返回 HTTP 404 `not_found`。默认根、配置根和合法子目录中的文件均可下载。
- 策略仅限本地 Web；CLI、MCP、云端及 MCP `BILISCRIBE_MCP_OUTPUT_DIR` 行为未改变。README 已记录默认根、附加根和路径列表分隔符语义。
- 新增 `tests/test_web_output_contract.py`，仅使用 `tmp_path`、合成凭证和 Fake JobManager，覆盖默认与不存在目录、合法配置根、绝对越界、`..`、前缀相似兄弟目录、符号链接/junction 逃逸、缺失文件及可下载文件，并断言非法目录不会调用任务创建。
- 当前 Windows 账户不能创建原生 symlink，测试自动使用无管理员权限的目录 junction，仍通过实际 `Path.resolve()` 验证 reparse-point 逃逸；有 symlink 权限时测试走原生 symlink 分支。
- TDD red evidence：越界 `out_dir` 最初仍返回 200 并调用 Fake JobManager；含 `..` 但最终回到允许根内的目录也被接受。实现后定向 FastAPI 回归为 `5 passed`。
- 完整复验：Python pytest `149 passed`；离线维护 unittest `5 passed`；`compileall -q biliscribe` 通过；Worker `npm ci`、构建和测试通过，`66 passed`；`git diff --check` 通过。测试未访问真实 B 站、未读取真实 Cookie，也未写入真实用户输出目录。

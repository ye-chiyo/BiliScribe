# 07：区分云端登录失效与网络离线

**What to build:** `/api/status` 在明确收到 Bilibili 鉴权失败时提示重新登录；仅在传输/服务不可达时显示离线。

**Blocked by:** None (can start immediately).

**Status:** ready-for-agent

**Spec:** [../spec.md](../spec.md)

关联问题：F12；矩阵 S06、U01。

- [ ] 明确 auth-required 响应返回 logged-out/expired 可辨识状态与稳定 reason。
- [ ] 网络超时、DNS、服务不可达返回 offline，不声称 Cookie 已失效。
- [ ] 不把 SDk 或任意错误字符串匹配当作唯一分类；依赖拥有的 HTTP/API 错误结构。
- [ ] 状态响应不回显 Cookie、认证头或原始响应体；页面按两种状态给出不同操作。
- [ ] Worker mock 覆盖登录成功、明确鉴权失败、网络失败和未知 API 错误。

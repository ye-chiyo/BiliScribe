# 07：区分云端登录失效与网络离线

**What to build:** `/api/status` 在明确收到 Bilibili 鉴权失败时提示重新登录；仅在传输/服务不可达时显示离线。

**Blocked by:** None (can start immediately).

**Status:** ready-for-human — implementation and mocked verification complete; no deployed or real Bilibili login was exercised.

**Spec:** [../spec.md](../spec.md)

关联问题：F12；矩阵 S06、U01。

- [x] 明确 auth-required 响应返回 logged-out/expired 可辨识状态与稳定 reason。
- [x] 网络超时、DNS、服务不可达返回 offline，不声称 Cookie 已失效。
- [x] 不把 SDk 或任意错误字符串匹配当作唯一分类；依赖拥有的 HTTP/API 错误结构。
- [x] 状态响应不回显 Cookie、认证头或原始响应体；页面按两种状态给出不同操作。
- [x] Worker mock 覆盖登录成功、明确鉴权失败、网络失败和未知 API 错误。

## Evidence

- `GET /api/status` now returns stable `state` and `reason` fields for `logged_in/ok`, `logged_out/not_logged_in`, `auth_required/auth_required`, `offline/network_error`, and `unknown_error` classifications. Authentication and transport branches classify the owned `error.reason` from `biliGet`/`biliJson`; they do not inspect arbitrary upstream message text.
- Status error responses omit upstream messages, raw bodies, Cookie values, authentication headers, and encrypted browser-session tokens. Mock-only assertions verify that synthetic `SESSDATA` and sensitive marker strings never appear in responses.
- The page offers a fresh QR login for `auth_required`, retries `/api/status` for explicit offline or unknown API failures, and does not claim that the cloud session was removed on those paths.
- Worker mocks cover an authenticated nav response, API-code authentication failure, HTTP 401 authentication failure, thrown transport failure, and unknown API-code failure. Client behavior tests cover the corresponding login, retry, and unknown-status actions.
- 2026-11-08 review fix: arbitrary HTTP 403 responses are classified as `unknown_error/upstream_api_error`, never `auth_required` or `offline`; HTTP 401 and explicit Bilibili authentication codes remain `auth_required`. Subtitle-body 403 still follows the separate `subtitle_signature_expired` refresh path.
- Public Worker regression now covers a generic nav HTTP 403 and asserts that its raw body is not echoed. The unknown nav API-code public regression expects the renamed `upstream_api_error` reason, and the client behavior fixture uses the same reason.
- 2026-11-08 second review: Worker HTTP classification now reserves `network_error/offline` for actual fetch/transport exceptions. Non-OK 401 is `auth_required`, 429 is `rate_limited`, and every other status, including 403/500, is `upstream_api_error`; body 403 still enters signature refresh. Nav payload classification now requires literal booleans: only `isLogin === false` is auth-required, `isLogin === true` is logged in, and missing/non-boolean values are upstream unknown errors.
- Public status regressions cover 401, 403, 429, 500, thrown transport failure, literal false, literal true, missing boolean and string boolean.
- Second-review integrated Worker suite: 66 passed.
- 2026-11-08 third review: local subtitle-body HTTP failures now use the same reason boundary as Worker: 401/403 auth-required, 429 rate-limited, every other non-success status upstream; only an actual `httpx.HTTPError` without a response is network/offline. Local public tests cover HTTP 500/503, `httpx.ConnectError`, and unchanged body-403 signature refresh.
- Third-review final verification: Worker 66 passed, Python 134 passed, offline maintenance 5 passed.
- Focused validation: `npm run build; node --test --test-name-pattern "status|nav|HTTP authentication" tests/worker.test.mjs` — 6 passed. `node --test tests/client.test.mjs` — 3 passed.
- Integrated Worker suite after the 2026-11-08 review fix: `npm run build; npm test` — 57 passed, including ownership, Ticket 06 session-cache isolation, review regressions, Worker, and status UI tests.
- `git diff --check` passed.

## Remaining risk

- All Bilibili responses and cloud sessions were synthetic. A real expired Bilibili login response and a deployed Worker/network outage were not exercised in this ticket.

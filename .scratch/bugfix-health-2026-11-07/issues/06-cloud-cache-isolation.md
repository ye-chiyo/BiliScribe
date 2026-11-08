# 06：隔离云端字幕缓存

**What to build:** 云端字幕正文缓存不能跨授权会话复用；第一会话缓存后，第二会话仍须被拒绝，同一授权作用域内保留合理命中。

**Blocked by:** None (can start immediately).

**Status:** ready-for-human

**Spec:** [../spec.md](../spec.md)

关联问题：F01；矩阵 S05、SEC02。

- [x] 将现有 `cloud-session-repro.mjs` 的场景转为先红后绿的 regression：无缓存拒绝、第一会话缓存、第二会话仍拒绝且正文请求被执行。
- [x] 缓存作用域使用不泄漏凭据的稳定标识，或在命中前执行等价授权验证；缓存键/记录/日志不含 raw Cookie、认证头或签名。
- [x] 轨道元数据和正文缓存采用一致隔离策略，不能只修一个读取层。
- [x] 同一合法会话重复读取仍证明命中且不产生额外正文请求。
- [x] 不引入云 ASR、持久数据库或跨实例共享语义，除非测试证明当前实例问题只能靠它解决。

## 实现与验证记录（2026-11-07）

- `site/worker.mjs` 以 `SESSDATA` 的带域分隔 SHA-256 指纹作为内存缓存作用域。轨道元数据、正文和刷新删除使用同一作用域；原始 Cookie、认证头和签名不进入缓存键。
- 轨道元数据缓存将 `subtitle_url` 的查询参数和 fragment 去除后再保存；正文缓存键继续只使用资源 origin/pathname。缓存仍是 Worker isolate 内的内存缓存，没有增加持久存储、共享缓存或云 ASR。
- `site/tests/ownership.test.mjs` 的 `subtitle cache does not cross authorization sessions` 直接通过 `/api/extract` 复现两个合成登录会话。修复前，第二会话得到 `ok` 并复用第一会话正文缓存；修复后，第二会话得到 `error`、无文件，并对正文端点执行自己的被拒请求。
- 既有 `repeat extraction reuses source-bound opaque metadata and body` 继续证明同一合法会话第二次提取命中轨道与正文缓存，不产生额外外部请求。
- 验证：`npm run build && npm test`，Worker 40 passed；定向运行跨会话与同会话缓存 2 passed。所有外部请求均为 mock，未使用真实 B 站请求或真实凭证。
- 尚未验证多 isolate 全局布局、真实账号权限差异及部署版本；这些不属于当前实例内缓存缺陷的修复范围。

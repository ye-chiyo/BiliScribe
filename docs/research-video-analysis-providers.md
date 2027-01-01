# BiliScribe 视频要点与证据核查：服务方案建议

调查日期：2026-11-17。结论级别：官方文档与价格调查，未实际调用候选 API，未产生付费测试。用户已确认 Q1～Q26 产品要求，并授权调查；本报告中的供应商排序尚未确认为实施决策。

## 推荐顺序

当前阶段约束（2026-11-19，Q27～Q29 已确认）：先内部验证，零新增外部服务支出为硬约束。下列按量组合暂保留为未来质量/成本对照，不作为当前付费调用建议或授权；当前需先验证允许相应用途的免费路径。

2026-11-19 补充：用户提出使用 OpenCode `deepseek-v4.1-flash-free` 支持免费试运营，评估见 [OpenCode 免费入口与 Go 限制](research-video-analysis-opencode.md)。该提案尚未取代下列调查排序；公开文档存在客户端与内部使用范围限制，不能直接将个人额度视为对外服务供应方案。

1. **优先验证：阿里云百炼北京标准按量 API `qwen3.8-flash` + DeepSeek 独立 Search/Fetch。** 千问负责摘要、陈述识别与基于证据的判断；DeepSeek 仅提供检索/原文读取。优点是文档接口满足分工、费用低且人民币计价；这不是对准确率或中国网络可用性的实测背书。
2. **检索对照：保持同一个千问模型，换 Tavily Search/Extract。** 在同一组陈述下比较原始来源召回、正文完整性、合理弃判、耗时与实际费用，避免同时更换模型和搜索后无法解释差异。
3. **模型对照：保持同一证据材料，换 `deepseek-flash`。** 不在每个请求中自动多模型投票。它的标准价与高峰/空闲时段不同，数据使用规则需单独确认。
4. Exa Search/Contents、阿里云 OpenSearch 作为备用调研结果；不因“兼容更多”而把首版变成多供应商平台。

千问北京 `qwen3.8-flash` 当前标价输入 0.8 元/百万 token、输出 2.7 元/百万 token，支持结构化输出与工具调用；不要混用 `qwen-plus`、其他地域、订阅计划或第三方同名托管的价格/政策。[模型官方页](https://help.aliyun.com/zh/model-studio/qwen3-8-flash)

DeepSeek 独立 Search/Fetch 分别返回结构化搜索结果和 Markdown 正文，两者各 5 元/千次成功请求；不是仅限模型内置搜索。搜索最长 128 字符，需要提炼检索词，不能把整个视频字幕直接发送。[工具 API](https://api-docs.deepseek.com/zh-cn/guides/search/)

## 为什么先验证这条路径

- 复用现有 Python/httpx/FastAPI 和任务进度能力，模型与检索均可通过 HTTP 调用；不要求新建数据库、向量库或部署完整研究平台。这是基于现有代码和接口文档的工程判断。
- 每次检索、读网页、判断都可明确呈现进度与用量，符合用户授权范围，也便于停止后不再调新请求。
- 原始文本与供应商的自动摘要分开：结论必须引用实际取得的证据，不能拿搜索服务的答案直接冒充核查完成。
- 低价留出补查证据的空间，但不证明质量；测试若表明召回或判断不达标，应调整组合，而不是用模型厂商分数替代产品验证。

## 费用算例

这是**整个任务的假设累计用量**，不是单次调用用量，也不是根据 20 分钟时长自动换算的实测 token：

- 所有模型调用累计输入 30,000 token。
- 累计计费输出 6,000 token，包含任何计费思考输出。
- 3 条陈述合计 6 次搜索；单独正文读取按 10 个成功页面计。
- 不使用缓存/Batch/免费额度/活动折扣。美元服务按 **1 USD = 7.2 CNY 的预算演算假设**，不是实时汇率；真实费用使用支付时汇率和税费。

千问模型费用：`0.03 × 0.8 + 0.006 × 2.7 = 0.0402 元`。[模型定价](https://help.aliyun.com/zh/model-studio/qwen3-8-flash)

| 搜索组合 | 搜索/读取演算 | 加千问模型后的总额 |
| --- | --- | ---: |
| DeepSeek Search + Fetch | `(6+10) × 0.005 = 0.08 元` | **0.1202 元** |
| Tavily basic Search + basic Extract | `(6+10/5) × USD 0.008 = USD 0.064` | **约 0.5010 元** |
| Tavily advanced Search + advanced Extract | `(6×2+10/5×2) × USD 0.008 = USD 0.128` | **约 0.9618 元** |
| Exa auto Search + 10 页 Contents text | `6×USD 0.007 + 10×USD 0.001 = USD 0.052` | **约 0.4146 元** |
| OpenSearch 6 次 pro-fetch（每次自身包含正文，操作量不完全等同以上方案） | 当前页 `6×0.028=0.168 元`；旧公告敏感性算例 `6×0.046=0.276 元` | **0.2082～0.3162 元** |

价格依据：[DeepSeek](https://api-docs.deepseek.com/zh-cn/guides/search/)、[Tavily](https://docs.tavily.com/documentation/api-credits)、[Exa](https://exa.ai/docs/admin/pricing)、[OpenSearch 当前页](https://help.aliyun.com/zh/open-search/ai-search-open-platform/billing-methods-and-billing-items)、[OpenSearch 较早公告](https://help.aliyun.com/zh/open-search/search-platform/product-overview/web-search-billing-change-announcement)。

推论：1 元目标在这些假设下有可行空间，主候选余量较大；但 Tavily 全 advanced 已接近 1 元，不足以覆盖显著重试/汇率差异。以上是预算算例，不是每段视频的承诺区间；长字幕、重复上下文、补查和思考输出都可能增加成本。

金额上限需要已确认价格、用量上限与在途请求预留共同控制，不能仅在请求返回后累加账单。若某外部端点无法提供可靠最坏费用界限，应显示估算而不声称硬保证。取消本地任务不保证外部已受理调用退款。

## 数据处理与产品边界

用户不保存分析结果是 BiliScribe 的行为，不代表第三方服务零留存。

- 百炼标准按量 API：官方说明不用于模型训练，但会存储调用数据；固定保留天数未在本次资料中确认。不将 Token Plan/Coding Plan 协议直接套入该推荐。[隐私说明](https://help.aliyun.com/zh/model-studio/privacy-notice)
- DeepSeek：公开政策涉及输入用于改进/训练及退出权利，普通 API、Search/Fetch 默认训练状态和固定保留时长需账户/合同核对；不能承诺默认零留存。[隐私政策](https://cdn.deepseek.com/policies/en-US/deepseek-privacy-policy.html)
- Tavily：可关闭 Allow Use of Query Data，官方帮助说明关闭后查询数据不保存/不用于改进；仍需结合一般政策看账户信息、法律例外与第三方索引。没有进入账户替用户修改设置。[开关说明](https://help.tavily.com/articles/4205958832-understanding-the-allow-use-of-query-data-setting)
- Exa：普通政策允许查询数据用于训练/微调；ZDR 需企业方案，不适合在个人试点里默认承诺。[隐私政策](https://exa.ai/privacy-policy)、[ZDR](https://exa.ai/docs/admin/security/zero-data-retention)
- Brave：结果存储需对应权利，用户导出也要核对；暂不作为首版优先项。[官方 FAQ](https://brave.com/search/api/)

## 接入前的验证计划

1. 先确认账户可用地域、接口权限、普通按量价格和训练/保留选项。无需现在购买套餐，研究阶段不请求密钥。
2. 在同样的 10 个左右视频/陈述样本上，先做主候选；对漏检或读取失败的案例比较 Tavily，不扩大到所有供应商。
3. 人工检查原文定位、关键限定条件、来源独立性、引用片段是否真的支撑结论；同时记录有效判断与合理弃判。
4. 测量完整流程用量、重试、读取失败、耗时与实际账单；不能用单个模型响应时间替代 1～3 分钟端到端目标。
5. 凭证、正文与报告不进入自动日志；仅记录必要数字指标。用户主动导出报告与评估者另行保存样本证据是不同动作。

## 交付物

- [已确认需求的完整草案](../.scratch/video-understanding-discovery/spec.md)
- [逐轮访谈与确认记录](../.scratch/video-understanding-discovery/README.md)
- [模型调查与一手资料](research-video-analysis-models.md)
- [搜索、正文读取、价格与数据政策调查](research-video-analysis-search.md)
- [开源与正文读取复用调查](research-video-analysis-reuse.md)

尚未做：注册服务、开通付费、填写凭证、实现新功能、运行真实 API 性能/质量测试。供应商推荐不能写成已接受 ADR。

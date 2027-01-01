# 视频证据核查：搜索与正文读取服务调查

调查日期：2026-11-17（用户时区 Asia/Shanghai）。状态：官方资料调查，未调用收费 API，未测试本机连通性、中文召回率或网页读取成功率。价格不含税费、汇率手续费和赠送额度。

## 建议

优先验证 DeepSeek 独立 Search + Fetch；Tavily Search + Extract 作为对照候选。复核 DeepSeek 当前官方文档后发现其已提供低价、独立的搜索与 Markdown 正文接口，因此调整了最初以 Tavily 为首选的排序。这是价格、接口与现有栈适配判断，不是搜索效果排名。Exa 与阿里云 OpenSearch 保留为后续备选，不能仅凭地域或厂商宣传宣称中文覆盖更好。

以上为助手建议，不是用户已经确认的供应商决策。不同时安装/接入全部供应商，不引入托管深度研究作为默认流程。

## 搜索服务比较

| 候选 | 官方可确认能力/价格 | 对 BiliScribe 的含义 |
| --- | --- | --- |
| DeepSeek Search + Fetch | 两者均 5 元/千次成功请求；仅 HTTP 200 且有结果/正文时收费。独立 JSON API；Search 支持正文、站点/语言/日期筛选，Fetch 返回 Markdown。[官方指南](https://api-docs.deepseek.com/zh-cn/guides/search/) | 推荐优先验证：按需搜索与读取，模型可独立使用千问；保留策略需另核，不能仅因低价定案。 |
| Tavily Search + Extract | PAYG 每 credit USD 0.008；basic 搜索 1 credit，advanced 2 credits；basic/advanced 提取每 5 个成功 URL 分别 1/2 credits，提取失败不收费。每月 1,000 免费 credits，无需信用卡。[计费](https://docs.tavily.com/documentation/api-credits) | 第一对照候选：明确控制搜索深度，搜索后读取选中来源；不依赖免费额度论证长期成本。 |
| Exa Search + Contents | lite USD 4/千次，auto USD 7/千次，每次基础价包含最多 10 个结果；Contents 每千页、每内容类型 USD 1。text 与 highlights 同时请求会分别计费。[计费](https://exa.ai/docs/admin/pricing) | 适合做效果/费用对照；已知 URL 可单独读取，不能将其 AI summary 当原文。 |
| Brave Search / LLM Context | Search USD 5/千次；可提供网页上下文。官方 FAQ 说明结果存储权需 custom plan。[产品与价格](https://brave.com/search/api/) | 暂不首选：用户自行导出也涉及结果使用与保存，需先确认适用条款；不能因应用不建历史库就忽略此点。 |
| 阿里云 OpenSearch 联网搜索 | 独立 API，服务 ID ops-web-search-001；mainText 返回正文，pro-fetch 提供深度解析，默认工作空间 3 QPS。[API](https://help.aliyun.com/zh/open-search/ai-search-open-platform/web-search) | 大陆接入备选；不是百炼内置搜索、CleverSee 或联网检索 Agent，不能混用它们的价格/字段。 |
| 博查 Web Search | 官方示例返回 URL、snippet、summary 等。[官网](https://open.bochaai.com/) | 保留观察：summary 不能直接当作完整原文；官网价格链接到飞书，本次未成功读取当前价，不使用旧市场 PDF 报价替代现价。 |

阿里云价格存在资料差异：当前计费页列 Lite/Pro/Max 为 12/18/28 元每千次；2026-08-25 公告列 12/36/46。预算敏感场景先按较高值做敏感性分析，再以开通时控制台确认适用地域、规格与费用。当前页与旧公告不能平均或拼成一个价格。[当前计费页](https://help.aliyun.com/zh/open-search/ai-search-open-platform/billing-methods-and-billing-items)、[变更公告](https://help.aliyun.com/zh/open-search/search-platform/product-overview/web-search-billing-change-announcement)

## 证据与费用控制

DeepSeek Search 的 `query` 最长 128 个 Unicode 字符，不能直接塞整份字幕；`need_content=true` 可返回正文，但正文缺失仍可能为空。`summary` 不替代 `content`。Fetch 读取指定 URL，失败或无正文明确处理；`rerank_score` 与 `authority` 是检索指标，不是真假分数。Search/Fetch 是独立工具接口，不需要绑定 DeepSeek 文本模型。[Search/Fetch 指南](https://api-docs.deepseek.com/zh-cn/guides/search/)

Tavily Search 支持 include_raw_content、来源筛选与用量信息；自动参数可能改变检索深度，因此预算验证时显式设置深度。Extract 支持 Markdown 正文与失败 URL 列表。使用其返回的网页内容，不能把供应商生成的 answer 作为外部原始证据。[Search API](https://docs.tavily.com/documentation/api-reference/endpoint/search)、[Extract API](https://docs.tavily.com/documentation/api-reference/endpoint/extract)

注意 Extract 的 usage 在累计成功 URL 尚未达到 5 时可能为 0，因此单次响应的 0 不应被理解为这些成功提取永远免费。应用预算应为成功提取预留费用，再用账户/账单核对。[Extract 用量字段](https://docs.tavily.com/documentation/api-reference/endpoint/extract)

Exa Search 可返回 text、highlights、URL、发布时间，并能请求正文；Contents 用于已知 URL。提取长度上限、索引缓存与页面抓取失败都可能影响完整性；“API 返回了文本”不等于读取了页面全部内容。[Search API](https://exa.ai/docs/reference/search)、[Contents 产品说明](https://exa.ai/products/contents)

建议试验配置（尚非硬性需求）：3 条陈述，合计约 6 次初始搜索，按需在总预算内补查；约 10 个成功正文读取作为成本算例，不作为证据够不够的固定数量规则。普通模式与深度模式分别记录成本与效果，不自动升级收费深度。

## 服务方数据处理

- **DeepSeek Search/Fetch**：共用 DeepSeek API 鉴权。公开通用隐私/平台条款涉及输入改进技术、退出训练与目的所需保留，本次未确认 Search/Fetch 专属固定保留期限或默认零留存；需核对账户/合同，不把模型无状态调用等同于供应商不存数据。只发送必要的公开陈述关键词及 URL，不发送 B 站凭证。[隐私政策](https://cdn.deepseek.com/policies/en-US/deepseek-privacy-policy.html)、[平台条款](https://cdn.deepseek.com/policies/en-US/deepseek-open-platform-terms-of-service.html)
- **Tavily**：帮助中心提供 Allow Use of Query Data 开关，说明关闭后查询数据不被保存或用于改进。推荐试点时关闭；本次未进入用户账户，不能声称已关闭。一般隐私政策另有业务/法律目的保留及特定情况下第三方索引处理条款，不能宣传所有账户、账务数据以及全部下游都绝对零留存。[开关说明](https://help.tavily.com/articles/4205958832-understanding-the-allow-use-of-query-data-setting)、[隐私政策](https://www.tavily.com/privacy)
- **Exa**：一般隐私政策说明 Query Data 可用于训练/微调；企业客户处理条款可能另行约定。Search/Contents 的 ZDR 在 Enterprise 计划按团队开启；官方列自助 Enterprise 为 USD 12,000/年，不能把免费/普通 PAYG 当作默认 ZDR。[隐私政策](https://exa.ai/privacy-policy)、[ZDR](https://exa.ai/docs/admin/security/zero-data-retention)
- **Brave**：API 隐私政策列查询日志 90 天及企业 ZDR 选项；不要将消费者 Brave Search 的隐私说明或营销中的 architectural ZDR 直接解释为普通 API 套餐零日志。[API 隐私政策](https://api-dashboard.search.brave.com/privacy-policy)
- **OpenSearch/博查**：本次未确认普通 API 的固定请求保留期限与零留存承诺。不能把百炼模型数据政策直接移用到 OpenSearch。博查政策明确会收集 API 请求与查询数据。[博查隐私政策](https://open.bochaai.com/privacy-policy)

Tavily 官方帮助允许将结果交给第三方/本地模型进行推理，并允许保存返回结果；底层网页版权与使用条件仍属于原作者。这与用户只导出少量必要证据的需求相容，但不是全文再分发授权。[AI 推理](https://help.tavily.com/articles/9218880805-ai-processing-training-data)、[结果保存](https://help.tavily.com/articles/1612400809-storing-caching-retaining-output)

## 文档调查无法证明的事项

1. 本机网络能否稳定访问 API，以及账户/支付方式是否适用。
2. 中文原始来源、英文技术资料、历史版本文档的召回率。
3. PDF、动态网页、付费/登录页面、被删页面的提取能力与完整性。
4. 独立来源去重后还有多少真正证据，以及返回内容是否包含关键限制条件。
5. 多轮检索后的实际延迟、用量、重试费用、取消请求后服务端是否仍收费。

这些应通过已同意的约 10 个视频/陈述样本验证。搜索结果相关性分数不是陈述真实性分数。

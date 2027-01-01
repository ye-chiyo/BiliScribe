# BiliScribe 视频证据核查：开源复用调查

调查日期：2026-11-17。只读调查官方文档、仓库与论文；未安装、部署或调用这些项目，中文效果、网络可用性与正文读取成功率均未实测。

本文件只判断哪些部分值得借鉴，不决定首版供应商。组合排序以 [服务方案建议](research-video-analysis-providers.md) 为准；用户确认的五类证据结论和有界自主检索以 [需求草案](../.scratch/video-understanding-discovery/spec.md) 为准。

## 可复用内容与取舍

| 项目 | 一手资料确认的用途 | 值得复用 | 本项目建议 |
| --- | --- | --- | --- |
| Loki / OpenFactVerification | 将长文本拆为陈述，筛选核查价值，生成查询，检索证据，核验陈述；强调辅助人工判断 | 陈述到原句位置的映射、查询/证据关联、分步可观察流程 | 借鉴流程与字段，不直接引入完整应用或替换现有任务系统 |
| MiniCheck | 检查给定文档是否支持给定陈述；提供 grounding 评估方法 | 证据是否支持结论的离线评估思路 | 不作为首版必需模型，不把 unsupported 当现实世界中的 false |
| SearXNG | 聚合外部搜索引擎，提供可配置的 JSON 搜索 API | 未来用户自托管搜索服务的 HTTP 接口思路 | 暂不作为首版默认，不依赖未经配置的公共实例 |
| Jina Reader | 将已知 URL 转为模型可读取的内容，可返回 URL、标题、正文与时间 | 正文读取接口与内容完整性检查思路 | 仅当主候选读取失败形成真实需求后再评估，不预设自动多级回退或自托管 |

Loki 的五阶段流程与 MIT 发布说明见 [论文](https://arxiv.org/abs/2410.01794) 和 [仓库](https://github.com/Libr-AI/OpenFactVerification)。其 `ClaimDetail`/`Evidence` 数据结构见 [数据类源码](https://github.com/Libr-AI/OpenFactVerification/blob/main/factcheck/utils/data_class.py)。本项目需要额外保持字幕时间戳、用户修订、条件成立与执行状态的区分，不能原样照搬上游标签。

MiniCheck 研究的是文档对陈述的支持关系，不负责开放域检索、来源独立性或历史语境。其任务和 LLM-AggreFact 评估见 [论文](https://arxiv.org/abs/2404.10774) 和 [仓库](https://github.com/Liyan06/MiniCheck)。论文英文基准不能证明中文视频场景效果。

SearXNG JSON 格式必须在实例中启用，未启用可返回 403；多数公共实例不开放该 API。语言参数不证明上游引擎能稳定返回所需中文材料。自托管还涉及引擎维护、限流与上游访问限制。[Search API](https://docs.searxng.org/dev/search_api.html)、[Limiter](https://docs.searxng.org/admin/searx.limiter.html)。因此首版不额外部署该服务，也不把搜索 B站视频误当成取得核查所需原始证据。

Jina Reader 官方说明 URL 转内容及 JSON 元数据，并提供不同渲染方式；实际读取会受目标页面、长度、时延和限额影响。[Reader](https://jina.ai/reader/)、[官方仓库](https://github.com/jina-ai/reader)。引入它会增加一个外部数据处理方，不能因为有匿名入口就视为无限免费、零留存或默认获准访问所有页面。

## 许可边界

- Loki 仓库为 MIT：[LICENSE](https://github.com/Libr-AI/OpenFactVerification/blob/main/LICENSE)。若实际复制代码，须保留对应许可与归属，并审查复制的代码路径；本次未复制。
- MiniCheck 仓库为 Apache-2.0：[LICENSE](https://github.com/Liyan06/MiniCheck/blob/main/LICENSE)。模型权重许可须按具体模型卡另外核对，不能从代码许可推断。
- SearXNG 为 AGPL-3.0-or-later：[LICENSE](https://github.com/searxng/searxng/blob/master/LICENSE)。直接复制源码与调用独立 HTTP 服务是不同方式；具体分发义务需按拟采用方式核对。
- Jina Reader 仓库为 Apache-2.0：[LICENSE](https://github.com/jina-ai/reader/blob/main/LICENSE)。托管服务条款、依赖与附带资产不自动等同于仓库许可。

## 适合本项目的复用边界

复用现有 Python/httpx/FastAPI、字幕结构及进度入口；仅借鉴上述项目的领域结构和评估设计。不要先引入另一个完整核查应用、数据库或模型运行栈，也不要复制与现有能力重叠的队列/状态管理。

待核查陈述必须来自原字幕及上下文，不能只依赖摘要。对每个陈述关联实际读取的证据、引用位置、来源及时间；用原文复查引用对应关系。完整性/相关性校验能降低错误，但不能单独保证语义判断正确。

最终结论采用用户已确认的五类：有证据支持、限定条件下支持、有反对证据、实质冲突、证据不足。来源访问失败与任务取消另作处理状态；“没有找到支持材料”不自动代表错误。

允许在预算内调整检索词、追溯来源和补查反证；不要求固定一次检索，也不采用无限研究循环。用户默认约选三条但可以增减，不将三条错误写成不可变的产品硬上限。

## 待验证

1. 同一组约十个视频/陈述样本的原句定位、关键条件、否定关系及引用对应关系。
2. 已有充分证据的陈述能否有效判断，资料不足时能否合理弃判；来源数量不能替代证据质量。
3. 中文与英文原始材料的召回、全文读取完整性、历史版本获取、冲突来源去重。
4. 端到端费用、时间、局部失败、取消、刷新和导出。产品不自动保存报告；人工评估材料与产品历史库分开。

没有证据支持“采用这些开源项目就能达到某准确率”。目前的复用成果是减少领域设计与评估摸索，不是一个已验证可直接安装的核查引擎。

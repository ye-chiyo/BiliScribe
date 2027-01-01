# BiliScribe 中文视频摘要与 3 条陈述证据核查模型研究

研究日期：2026-11-17  
范围：中国内地标准 API 按量调用；只核对官方一手文档。本文没有调用任何模型 API、没有使用凭证、没有产生付费账单，也没有验证摘要或核查准确率。

## 结论

**主推模型 ID：`qwen3.8-flash`，华北2（北京），标准按量调用。** 它当前的人民币价格为输入 **0.8 元/百万 token**、输出 **2.7 元/百万 token**；上下文 1M token、最大输出 128K token；支持结构化 JSON、Function Calling，以及 OpenAI 兼容接口。对“20 分钟字幕摘要 + 3 条陈述核查”这类文本任务，它比 `deepseek-flash` 的标准价更低，而且没有忙时/闲时两套价格，适合作为首个待测候选。

建议实现时把摘要调用设为非思考模式；对证据核查最多使用低思考强度，并同时设置包含思维链的输出上限。`qwen3.8-flash` 默认开启思考且默认强度为 `xhigh`，如果沿用默认值，思考 token 会显著扩大账单。

不要用 `qwen-plus`、`qwen-flash` 或其他平台上的同名别名代替本结论。它们的模型、上下文或单价不同；本文金额只对应北京的 `qwen3.8-flash`。

## 候选对比

价格为人民币，HTTP/API 标准按量调用，单位均为“每百万 token”；不包含限时折扣、Batch、缓存命中、联网搜索、重试或存储费用。

| 模型 ID | 版本/地域 | 输入 | 输出 | 上下文/最大输出 | JSON 与工具调用 | OpenAI 兼容 | 思考 token 计费 |
|---|---|---:|---:|---|---|---|---|
| **`qwen3.8-flash`** | 阿里云百炼，华北2（北京）；页面直接给出该调用 ID | 0.8 元 | 2.7 元 | 1M / 128K | 支持严格 JSON Schema、JSON Object、Function Calling | 支持；北京兼容地址为 `https://{WorkspaceId}.cn-beijing.maas.aliyuncs.com/compatible-mode/v1` | **按输出价计费**。官方明确说思考内容按输出 token 计费；`max_completion_tokens` 可限制“思考+回答”总量 |
| `deepseek-flash` | DeepSeek 官方 API；稳定 ID 映射到 `DeepSeek-V4.1-Flash-1017` | 闲时 1 元；忙时 2 元 | 闲时 4 元；忙时 8 元 | 1M / 384K | 支持 JSON Output、Tool Calls，并有 JSON Schema Responses 接口 | 支持；`https://api.deepseek.com` | 思考默认开启、默认 `high`；`reasoning_tokens` 位于 completion/output 用量，按输出 token 计费 |

DeepSeek 的缓存命中另行计费：输入缓存命中闲时 0.02 元、忙时 0.04 元/百万 token。上表输入价是缓存未命中价，成本算例不假设缓存。忙时为北京时间工作日 9:00–12:00、14:00–18:00，其余时间为闲时；法定节假日规则以官方页面为准。

### 推荐参数方向

- 摘要：`enable_thinking=false`，用 JSON Schema 约束输出结构。
- 3 条陈述核查：优先非思考模式；若实测需要推理，使用 `reasoning_effort="low"`，并设置 `max_completion_tokens`，使思考与正文合计不超过预算。
- 以响应中的 `usage.completion_tokens`、`reasoning_tokens` 和实际账单核验，不要用字符数代替 token。
- 生产前保留 `finish_reason`；若因 `max_completion_tokens` 截断，应报可重试/预算不足错误，不能把残缺 JSON 当作核查结果。

## 30K 输入 + 6K 计费输出算例

统一公式：`输入费用 = 30,000 / 1,000,000 × 输入单价`，`输出费用 = 6,000 / 1,000,000 × 输出单价`。6,000 token 是**实际计费的输出总量**，包含可见回答与思维链 token。

| 模型与时段 | 计算 | 单次任务成本 |
|---|---|---:|
| `qwen3.8-flash`（北京） | 0.03 × 0.8 + 0.006 × 2.7 | **0.0402 元** |
| `deepseek-flash`（闲时） | 0.03 × 1 + 0.006 × 4 | 0.0540 元 |
| `deepseek-flash`（忙时） | 0.03 × 2 + 0.006 × 8 | 0.1080 元 |

所以，在“30K 输入为整个任务累计输入，6K 为整个任务累计计费输出”的假设下，三个名义价格都低于 1 元，`qwen3.8-flash` 最低。该假设是否覆盖普通 20 分钟视频、四类步骤是否重复传送整份字幕、思考是否被 6K 上限截断，仍需真实 API 测试。真实测试还必须记录每次 `usage`、总请求数、重试数和最终账单；不能把本表当作已验证的端到端成本。

## 地域、数据保留与训练规则

### `qwen3.8-flash`（北京）

- **地域：** 使用北京兼容接口时，模型能力表对应华北2（北京）。百炼服务协议约定在客户选定的服务及模型所在地处理客户业务数据；若选择境外地域，会涉及数据出境，责任和合规义务不同。
- **训练：** 百炼“合规资质与隐私说明”写明不会将客户数据用于模型训练。按量调用的服务协议进一步承诺：只在提供服务所必需的最短时间内保留对话数据，未经授权不会用于训练模型。
- **保留：** 官方协议披露了“服务所必需的最短时间”、服务终止/欠费后的缓冲期以及备份删除限制，但本次找到的公开北京 API 页面**没有给出固定天数**。因此具体 API 调用与日志默认保留时长：**未知**，签约或接入前应按所选产品、工作空间和日志配置向阿里云确认。
- **重要例外：** Token Plan 个人版和 Coding Plan 的协议包含输入/输出用于服务改进与模型优化的授权。本推荐指标准按量 API；若改用这些订阅产品，不能套用上述按量 API 的数据结论。

### `deepseek-flash`

- **地域：** DeepSeek 隐私政策写明直接在中国人民共和国收集、处理和存储个人数据；Open Platform 运营主体为杭州 DeepSeek 人工智能有限公司。
- **训练与保留：** 隐私政策列明输入可能用于训练和改进技术，同时提供退出训练的权利；个人数据通常在账户存续及实现服务等目的所需期间保留。Open Platform 条款把开发者向 API 提交的数据纳入隐私政策，但没有给出 API 专属的固定数据保留天数。**API 默认训练状态及固定保留期限需要账户侧退出设置/合同进一步确认，公开文档不足，记为未知。**
- 如果目标是默认不训练且保留策略尽量清晰，DeepSeek 的这些条款弱于本次采用的标准按量百炼条款。

## 审计来源

以下链接均为官方一手页面，访问于 2026-11-17。

- [阿里云 `qwen3.8-flash` 模型页：准确 ID、地域、能力、上下文、CNY 单价](https://help.aliyun.com/zh/model-studio/qwen3-8-flash)
- [阿里云百炼模型价格：计费单位、北京地域与思考输出计价](https://help.aliyun.com/zh/model-studio/model-pricing)
- [阿里云 OpenAI 兼容 Chat：北京地址、`max_completion_tokens` 与模型参数](https://help.aliyun.com/zh/model-studio/qwen-api-via-openai-chat-completions)
- [阿里云结构化输出：JSON Object 与 JSON Schema](https://help.aliyun.com/zh/model-studio/qwen-structured-output)
- [阿里云 Function Calling](https://help.aliyun.com/zh/model-studio/qwen-function-calling)
- [阿里云深度思考：默认模式及思考 token 按输出价计费](https://help.aliyun.com/zh/model-studio/deep-thinking)
- [阿里云百炼合规资质与隐私说明](https://help.aliyun.com/zh/model-studio/privacy-notice)
- [阿里云百炼服务协议：地域、保留、训练授权边界](https://terms.alicdn.com/legal-agreement/terms/common_platform_service/20230728213935489/20230728213935489.html)
- [DeepSeek 模型与价格：准确 ID、上下文、功能、CNY 单价](https://api-docs.deepseek.com/zh-cn/quick_start/pricing/)
- [DeepSeek 思考模式](https://api-docs.deepseek.com/zh-cn/guides/thinking_mode/)
- [DeepSeek Chat Completions API：`reasoning_tokens` 与输出上限](https://api-docs.deepseek.com/zh-cn/api/create-chat-completion/)
- [DeepSeek JSON Output](https://api-docs.deepseek.com/zh-cn/guides/json_mode/)
- [DeepSeek Tool Calls](https://api-docs.deepseek.com/zh-cn/guides/tool_calls/)
- [DeepSeek Open Platform Terms of Service](https://cdn.deepseek.com/policies/en-US/deepseek-open-platform-terms-of-service.html)
- [DeepSeek Privacy Policy：训练、保留与存储地域](https://cdn.deepseek.com/policies/en-US/deepseek-privacy-policy.html)
- [DeepSeek Model Mechanism and Training Methods](https://cdn.deepseek.com/policies/en-US/model-algorithm-disclosure.html)

## 测试状态

**未测试。** 本文只完成了官方文档价格和能力核对。尚无真实 tokenizer 计数、完整流程的实际 token、JSON Schema 成功率、证据核查准确率、延迟、重试率或账单证据。下一步应使用约 20 分钟视频的固定字幕样本和受控预算验证端到端结果，记录仅含数字的用量/耗时评估指标用于账单核对；产品不自动持久化摘要、报告或证据，不保存密钥或原始私有字幕。评估时人为保留的材料另行明确，不把研究记录功能混入产品历史库。

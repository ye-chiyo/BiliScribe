# 当前未提交改动审查

日期：2026-11-07（Asia/Shanghai）
检查对象：HEAD `6a8e4323dd16c8925c7bc7629f9f7b9e2b14a55a` 的工作区。
边界：只读审查；未修改产品代码、测试或 Git 历史。

## 分组结论

| 分组 | 文件 | 审查结论 | 建议 |
|---|---|---|---|
| ASR 进度可观测性 | `AGENTS.md`、`biliscribe/asr.py`、`biliscribe/audio.py`、`biliscribe/service.py`、`biliscribe/web/server.py`、`biliscribe/web/static/index.html`、两个测试文件、`.scratch/progress-observability/README.md` | 同一功能链路，正常路径测试通过。无证据表明正常进度显示被破坏 | 单独作为“ASR 进度可观测性”基线候选，不与健康检查/历史文档混合提交 |
| 健康检查证据 | `.scratch/project-health-review-2026-11-07/` | 本轮审计报告、mock 复现、截图说明和哈希证据 | 作为独立文档变更；不属于产品实现提交 |
| 历史功能规划 | `.scratch/local-history/` | 正式规格和五个 ready-for-agent tickets | 作为独立规划提交；产品实现尚未开始 |

## 已验证

- 针对改动链运行 `pytest tests/test_core.py tests/test_audio_source.py`：32 passed。
- 已跟踪的 8 个文件运行定向 `git diff --check`：exit 0，无 whitespace error。
- 正常路径覆盖：模型加载/批次进度、音频下载/转码进度、分 P 阶段、JobManager 的细粒度进度、单调百分比和终态 100%。
- 现有归属、语言、错误映射和默认 ASR 开关测试未被这些进度改动破坏。

## 审查中仍需后续修复

以下问题存在于当前工作区；有些逻辑早于本次进度改动，但位于当前被修改的用户链路中，不能把“进度展示完成”等同于异常处理完成：

1. **部分失败仍显示全部完成**：前端 partial 计入成功数并使用 `okN === results.length` 判全成功。
2. **任务不存在/响应错误时轮询永久停留**：错误对象被静默返回，catch 为空，按钮保持 disabled。
3. **force 空转写仍自称 subtitle_absent**：进度改动保留原调用顺序与结果归并，未修正该语义。
4. **同语种资源仍可能覆盖**：进度位置与 track 循环靠近，但安全导出不属于本次正常进度目标。

这些项目分别进入本包 tickets `03`、`01`。不应在 `implement-spec` 的进度 ticket 中悄悄扩大范围。

## 建议的基线收敛

1. 将进度可观测性改动作为一个逻辑 commit；提交前保留现有测试结果和目标文件 diff-check 证据。
2. 将健康检查证据、历史规格分别作为独立文档 commit，避免产品修复与规划记录混杂。
3. 不把其他 history patch 或修复直接 amend 进进度提交；后续 tickets 从基线新建集成分支。
4. 当前未执行 commit，因为没有收到提交授权。

## 未修改确认

本轮结束前重新计算审查范围内的产品文件哈希，未出现因本轮文档整理导致的产品改动。产品工作区仍保持审查开始时的状态。

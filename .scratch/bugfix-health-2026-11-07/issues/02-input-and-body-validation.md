# 02：校验字幕正文和导出格式

**What to build:** 非法导出格式在任何网络处理前返回参数错误；非法字幕正文返回解析/校验错误，不能缓存或被当作成功 JSON 导出。

**Blocked by:** None (can start immediately).

**Status:** ready-for-agent

**Spec:** [../spec.md](../spec.md)

关联问题：F04、F05；矩阵 S03、S05、X01、U03。

- [ ] Web、CLI 和 MCP 对未知/空/混合格式采用同一明确规则，非法格式在字幕查询、音频下载和模型加载前失败。
- [ ] 格式错误 reason 可机器读取，不被分类为 `subtitle_absent`。
- [ ] 字幕 body 为对象、字符串或其他非片段列表类型时返回稳定 parse/validation 错误。
- [ ] 非法正文不写入正文缓存，后续请求不会命中污染值。
- [ ] 正常的片段数组、空数组和现有缺字段容错行为保持；归属冲突仍优先保留原错误。
- [ ] 测试经公开提取入口和 MCP 注册工具调用执行，真实 B 站请求为零。

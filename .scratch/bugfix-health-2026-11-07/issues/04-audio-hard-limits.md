# 04：对实际下载音频执行硬上限

**What to build:** 无论页面元数据是否正常，下载器返回的实际音频时长超过配置上限时，在转码和 ASR 前明确失败并清理临时数据。

**Blocked by:** None (can start immediately).

**Status:** ready-for-agent

**Spec:** [../spec.md](../spec.md)

关联问题：F06；矩阵 A03。

- [ ] 页面 duration 与配置上限相同、下载 info duration 超出上限时，请求被拒绝。
- [ ] 资源硬上限与归属一致性容差是两个独立检查；容差不能放宽配置上限。
- [ ] ffprobe/下载器可提供的实际时长采用一致策略，失败信息包含上限与检测值但无凭证。
- [ ] 超限发生在 ffmpeg 转码、FunASR 加载和推理之前；临时目录及 Cookie 临时文件被清理。
- [ ] 使用 mock yt-dlp/ffmpeg 的回归通过，并保留既有合法尺寸/时长/归属样本。

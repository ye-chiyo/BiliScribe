# 04：对实际下载音频执行硬上限

**What to build:** 无论页面元数据是否正常，下载器返回的实际音频时长超过配置上限时，在转码和 ASR 前明确失败并清理临时数据。

**Blocked by:** None (can start immediately).

**Status:** ready-for-human — implemented on `codex/fix-04-audio-limits/worktree`

**Spec:** [../spec.md](../spec.md)

关联问题：F06；矩阵 A03。

- [x] 页面 duration 与配置上限相同、下载 info duration 超出上限时，请求被拒绝。
- [x] 资源硬上限与归属一致性容差是两个独立检查；容差不能放宽配置上限。
- [x] ffprobe/下载器可提供的实际时长采用一致策略，失败信息包含上限与检测值但无凭证。
- [x] 超限发生在 ffmpeg 转码、FunASR 加载和推理之前；临时目录及 Cookie 临时文件被清理。
- [x] 使用 mock yt-dlp/ffmpeg 的回归通过，并保留既有合法尺寸/时长/归属样本。

## Evidence

- `biliscribe/audio.py` 在下载信息校验阶段先用下载器报告的时长执行配置硬上限，再用独立的归属容差比较页面时长；两者不再共用容差。
- 下载文件存在后使用 `ffprobe` 探测实际时长并再次执行同一硬上限。`ffprobe` 不可用或输出不可解析时回退到下载器时长；两个来源都无法确认正时长时拒绝转码。
- 所有时长拒绝都发生在 `_to_wav` 与 `extract_one` 的模型调用之前。上下文退出会删除下载音频、Cookie 临时文件及整个任务临时目录。
- 定向回归：`D:\AI\BiliScribe\.venv\Scripts\python.exe -m pytest tests\test_audio_source.py -q`，`8 passed`。
- 默认离线回归：`D:\AI\BiliScribe\.venv\Scripts\python.exe -m pytest`，`101 passed`。
- 离线维护回归：`D:\AI\BiliScribe\.venv\Scripts\python.exe -m unittest tests.test_offline_maintenance`，`5 passed`。
- 自动化未访问真实 B 站，也未使用真实 Cookie；yt-dlp、ffprobe、ffmpeg 和 FunASR 边界均由 mock 或受控临时文件替代。

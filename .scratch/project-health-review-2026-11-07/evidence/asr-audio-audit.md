# ASR、音频与 Service 编排审计

日期：2026-11-07（Asia/Shanghai）
审计对象：当前工作树，HEAD `6a8e4323dd16c8925c7bc7629f9f7b9e2b14a55a`
范围：`biliscribe/asr.py`、`biliscribe/audio.py`、`biliscribe/service.py` 的 ASR 编排，以及相关 CLI/Web 入口、渲染和测试；不评价历史功能设计。

## 结论

- **已确认缺陷 3 项**：音频时长上限可被宽差放行；CLI force ASR 在未查询字幕时错误判定 `subtitle_absent`；多数 ASR 导出格式没有保留要求的溯源信息。
- ASR 自动回退的调用条件总体符合 `AGENTS.md`：只有成功查询得到空轨道才回退；语言不匹配、空正文和字幕接口/归属错误不会触发 ASR。force 模式也正确跳过字幕查询，但其结果分类错误。
- 父代理已提供 97 个 pytest、5 个 unittest、缓存 CUDA 样本、静音和 3 个合成 TTS 样本的运行结果。当前相关源码 SHA-256 与 `product-hashes.json` 一致。
- 实测冷路径约 `13.45s import + 18.14s load`，热路径中位数 `0.177s`、RTF `0.0391`。当前每个新 Job 创建新的 `ParaformerEngine`，所以跨 Job 不会获得上述热复用收益；这是有实测支撑但尚未直接计时跨 Job 的性能风险。

## 对象与证据边界

相关源码哈希均与现有 `product-hashes.json` 一致：

| 文件 | SHA-256 |
|---|---|
| `biliscribe/asr.py` | `b992bce78be83d93a10bce6ce606f976a609cb592c0c55bc9322f68187b6cb47` |
| `biliscribe/audio.py` | `baa1842e03bd08e438409841b94c08f25f741e9b2d157333fc2e92a5d2178bf1` |
| `biliscribe/service.py` | `7c6522212a0d8f5f025010e1ab6552cf83f6acac43e411aedbdc501afcc77337` |
| `biliscribe/subtitles.py` | `048b1c62837ba3f30539ab84fdfd467e06ef32ba56dde386736bee3f7f619612` |

已读取 `AGENTS.md`、健康检查计划、`docs/mcp-local-ai.md`、`docs/agents/domain.md`、`diagnosing-bugs`、`improve-codebase-architecture` 和 `codebase-design`。仓库没有 `GLOSSARY.md`、`CONTEXT.md` 或 `docs/adr/` 文件。
原生子代理接口和 CLI 子代理 shell 分别受运行时注册/请求问题阻塞；随后用嵌入源码的两个只读 exploration lane 完成独立复核。未运行产品修复、git 写操作、真实 B 站请求、凭证读取、模型推理或完整测试套件。

## 精确 ASR 回退表

依据：`AGENTS.md:20-23` 与 `plan.md` 第 2 节。这里的“通过”是源码/mocked 路径证据，不等于真实网络验收。

| ID / 条件 | 当前行为 | 证据 | 判定与限制 |
|---|---|---|---|
| A01 成功查询且轨道为空，ASR 已启用 | 下载/转写；无轨页面记为 absent | `service.py:165-210`; `tests/test_core.py:261-298` | 通过；mock 编排证据 |
| A01 成功查询且无轨，ASR 未启用 | 不构造音频源/不调用引擎，返回无字幕 | `service.py:173`, `service.py:493-495` | 源码通过；无独立 disabled-process 运行证据 |
| A01 有轨道但没有所选语言 | 不转写，最终 `language_unavailable` | `service.py:167`, `service.py:245-247`, `service.py:333-335`; `tests/test_core.py:470-500` | 通过；mock 编排证据 |
| A01 网络、登录、限流、解析错误 | 字幕列表异常在 ASR 分支前抛出，保留 `BiliError` | `service.py:164-166`, `service.py:502-506`; `tests/test_core.py:503-523` | 通过；现有测试覆盖限流典型分支 |
| A01 字幕归属校验错误 | 列表或正文 `BiliError` 不进入 ASR；不导出 | `service.py:253-269`; `tests/test_core.py:301-322` | 通过；`fetch_track` 双侧校验见 `api.py:493-517` |
| A01 有轨道但正文为空 | 不把空正文当“无轨”；最终 `subtitle_body_empty` | `service.py:272-294`, `service.py:330-332` | 通过；与“成功空列表”区分 |
| A01 CLI force | 跳过字幕查询并直接尝试 ASR | `service.py:158-170`; `cli.py:171-172` | 调用顺序通过；结果分类有缺陷，见 BUG-2 |

## 已确认缺陷

### BUG-1 / A03：下载后校验可放过超过配置时长上限的音频

下载前只检查页面元数据 `page["duration"] <= max_duration_seconds`（`audio.py:33-39`）。下载后虽然比较 yt-dlp 时长和页面时长，却允许 `max(8s, 3%)` 的差异，且不再检查实际时长是否超过配置上限（`audio.py:116-124`）。随后整段转码并交给 ASR（`audio.py:168-179`），因此默认 7200 秒上限可接受实际 7300 秒音频。

临时目录 mock 复现驱动真实 `BilibiliAudioSource.open_audio()`，只替换 yt-dlp 和 ffmpeg 转码：

```powershell
@'
from pathlib import Path
import tempfile
from biliscribe.audio import BilibiliAudioSource

class FakeYDL:
    def __init__(self, options): self.options = options
    def __enter__(self): return self
    def __exit__(self, *_): return False
    def extract_info(self, url, download):
        Path(self.options["outtmpl"].replace("%(ext)s", "m4a")).write_bytes(b"mock")
        return {"id": "BV11gYd6UEPv_p1",
                "webpage_url": "https://www.bilibili.com/video/BV11gYd6UEPv/?p=1",
                "duration": 7300}

class Source(BilibiliAudioSource):
    @staticmethod
    def _to_wav(source, target): target.write_bytes(b"wav")

with tempfile.TemporaryDirectory() as td:
    source = Source(cookies={}, max_duration_seconds=7200, temp_dir=td, ydl_factory=FakeYDL)
    with source.open_audio(bvid="BV11gYd6UEPv", aid=456,
                           page={"page": 1, "duration": 7200}) as wav:
        print(wav.is_file())
'@ | .\.venv\Scripts\python.exe -
```

结果：输出 `True`，进程以 1 退出；说明违规音频被接受。未使用 B 站、真实凭证、ffmpeg 或模型。

### BUG-2 / A01：force 模式把“未查询”错误写成“字幕不存在”

force 模式正确跳过 `get_subtitle_list()`，但无条件把分 P 加入 `subtitle_absent_pages`（`service.py:158-171`）。当引擎返回空片段时，最终原因成为 `subtitle_absent` 和“字幕接口未返回 CC/AI 字幕轨”（`service.py:328-338`），尽管根本没有查询字幕。

临时目录、假客户端、假音频源和空引擎复现：字幕查询 `0` 次、转写 `1` 次，输出为：

```text
FORCE queries=0 transcribes=1 status=no_subtitle reason=subtitle_absent subtitle_absent_pages=[1]
```

红测断言要求“查询为 0、转写为 1、不得声称字幕不存在”，进程因当前 `subtitle_absent` 而退出 1。正确的调用分支应保留，但结果需要独立状态，例如 `force_asr_empty`，且 force 不应伪造 absent 证据。

### BUG-3 / A05：ASR 溯源在多数导出格式中丢失

Service 已构造机器转写标签、source、model、device 和 timestamp source（`service.py:215-229`），但渲染器只给 JSON/Markdown 传 `meta`（`subtitles.py:100-102`）。SRT/VTT/TXT 完全不传，Markdown 仅输出 `lan_doc`（`subtitles.py:68-77`），所以默认 Markdown 也不保留 model/device/timestamp source。

使用固定正文和完整 meta 调真实纯函数 `subtitles.render()`，要求五种格式均含 `machine transcription`、`paraformer-zh`、`cuda`、`paraformer_sentence_info`：

```text
PROVENANCE srt: []
PROVENANCE vtt: []
PROVENANCE txt: []
PROVENANCE json: ['machine transcription', 'paraformer-zh', 'cuda', 'paraformer_sentence_info']
PROVENANCE md: ['machine transcription']
```

进程退出 1。文件名 `.asr` 只提示来源，不能替代文件内的模型、设备和时间戳来源；JSON 当前满足要求。

## 风险与未验证项

### P03 / P04：跨 Job 模型不复用，冷加载成本会重复

- 引擎只在实例内保存模型，热调用直接复用（`asr.py:90-93`, `asr.py:129-147`）。同一 Job 的多个链接/P 复用同一实例（`service.py:491-494`）。
- 但每次启用 ASR 的新 Job 在 `JobManager.create()` 中创建新的 `ParaformerEngine`（`service.py:378-382`），因此跨 Web 任务的模型热复用没有实现。
- 父代理数据：同一引擎首次 `import 13.452s`、`load 18.135s`，热路径 4 次为 `0.622s, 0.177s, 0.173s, 0.211s`，热中位数 `0.177s`；峰值已分配 GPU 内存 `2,208,582,656` bytes。设备上存在其他 GPU 工作，不能当作干净设备基准。
- 未直接测量连续真实 Job 的加载次数、释放时延、显存回收和内存泄漏；因此这是确定的复用缺口和性能风险，不是已测泄漏。

### A03：音频归属校验对缺失/异常身份字段过宽

`_validate_download_info()` 只拒绝存在且能识别的冲突；缺少 `id`、`webpage_url` 和 `duration` 的 Mapping 可通过（`audio.py:93-127`）。`id` 只有 `_p` 后为数字时才校验分 P，URL 使用 BV 子串匹配。真实 yt-dlp 元数据形状未验证，因此列为风险；若上游字段缺失或异常，不能证明音频属于目标 P。

### A03 / A06：固定转码超时与可配置时长限制不一致

时长限制可通过环境配置（`service.py:466-471`），但 ffmpeg 超时固定为 7500 秒（`audio.py:170-180`）。配置上限高于 7500 秒时，合法上限内音频仍可能转码超时；配置更低时则不是预检上限。未运行长音频分支。

### Q01 / Q03：并发启动与聚合终态仍有不确定性

- `_ensure_worker()` 无锁检查并设置 `_worker_started`（`service.py:396-399`）。FastAPI 的同步 endpoint 经线程池并发调用时，存在并发创建 worker 的竞态风险；未做并发复现。
- 每个链接异常会写入 error result，但循环后 Job 仍统一调用 `_finish_job(..., "done", ...)`（`service.py:490-520`）。Web 结果卡仍能显示单项失败，因此这不是已确认的用户成功误报；但 Job 聚合状态与全部失败结果不一致，重启/批量契约尚未验证。
- 部分文件已写出后，后续 `BiliError` 会丢掉当前 `extract_one()` 尚未返回的 `files` 清单，Job 只能记录 `files: []`。这是现有 service 的部分结果风险，发生在 ASR 分支之外的正文提取序列。

### A06 与设备回退

`auto` 只在初始化选择可用 CUDA，否则 CPU；显式 CUDA 不可用时明确报错（`asr.py:103-120`）。未验证 CUDA 已存在但模型/推理运行时失败时是否应回退 CPU、离线首次加载、取消和不同设备成功率。

## 父代理运行证据

来源：`evidence/asr-runtime.json`、`evidence/asr-runtime.log`、`evidence/pytest.txt`。

| 项目 | 实际结果 | 限制 |
|---|---|---|
| 官方缓存样本 | 4.523s 音频；热中位数 0.177s，RTF 0.0391；热运行输出一致 | 无独立人工参考文本；有其他 GPU 负载 |
| 静音 | 2s；0 segments；0.021s | 单个受控样本 |
| Windows TTS 3 条 | clear/terms/numbers 规范化 CER 均为 0；RTF 约 0.034-0.037 | 合成语音，不代表自然、噪声、多人或长音频准确率 |
| 测试 | pytest 97 passed；父代理另报 unittest 5 passed | 完整套件由父代理运行；本报告未重跑 |

## 矩阵结果

| 矩阵 ID | 结果 | 本报告证据 | 局限 |
|---|---|---|---|
| A01 | **发现问题** | 回退表；BUG-2 force 分类 | 未做真实 B 站；登录/解析种类未逐一运行 |
| A02 | **源码/测试通过，部分未验证** | Web checkbox `index.html:424`, POST `:718`, Web env `cli.py:142-145`; CLI `cli.py:105-106,171-172`; env gate `service.py:363-365`; lazy imports `asr.py:95-99`, `audio.py:130-137` | 未在缺可选包的新进程逐入口运行全部组合 |
| A03 | **发现问题** | BUG-1；限时限量/清理源码与 mock 测试；duration cleanup tests `test_audio_source.py:32-135` | 未真实下载/ffmpeg；进程强制终止和 Windows 文件锁未验证 |
| A05 | **发现问题** | BUG-3；JSON 通过，SRT/VTT/TXT/MD 部分/全部丢失 | 未走 Web 下载 UI，但同一 render 函数是正式导出路径 |
| A06 | **CUDA 可用路径通过，分支未验证** | 父运行时 CUDA；设备选择 `asr.py:103-120` | CPU、显式 CUDA 失败、运行时回退、首次离线下载未运行 |
| P03 | **冷/热基线已建立，跨 Job 未测** | 父运行时；Job 引擎创建 `service.py:378-382` | 非干净 GPU；未测跨 Job 总耗时 |
| P04 | **风险/未验证** | 临时目录 `audio.py:41-91`; 实例内复用 `asr.py:90-93` | 未连续采样真实 Job 的显存/内存与临时目录 |
| Q01 | **串行设计存在，竞态未验证** | `service.py:396-405`, `service.py:441-443` | 未并发投入 Web 请求 |
| Q03 | **部分证据，未验证** | ASR 异常按页记录 `service.py:237-240`; Job 终态和部分文件风险 `service.py:490-520` | 未做服务中途退出、重启和批量部分失败 |

## 建议处理顺序

1. 先修 BUG-1：下载后对实际/解码时长再做硬上限，并让昂贵转码受同一限制。
2. 修 BUG-3：对所有格式的机器标签和必要 provenance 建立统一契约；无法键入字幕正文的格式需在邻近元数据或明确的配套 sidecar 中保留。
3. 修 BUG-2：把 force 的“未查询”、空转写和真实字幕不存在拆成独立结果语义。
4. 有测量目标后再评估跨 Job 引擎复用和模型生命周期；当前热推理已足够快，冷加载/重复加载是明显但尚需跨 Job 基线的瓶颈。
5. 音频身份缺失、ffmpeg 超时和 worker 竞态用最小 mock/并发测试锁定后再改实现。

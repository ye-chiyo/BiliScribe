# BiliScribe · B站字幕与 AI 验真工作台

> 看一条三十分钟的 B 站干货视频，最耗神的往往不是“看完”，而是两件小事：**回头找不到那句原话**，以及**分不清视频里引用的数据是真有出处，还是顺口夸大**。
>
> **BiliScribe** 把这两件事做成了一体化的本地工作台：
> - **关闭「AI 核查」时**，它是一个安静纯净的 B 站字幕提取工具——优先读取官方 CC/AI 字幕，做字幕归属防串轨校验，无字幕时按需回退本地 ASR，一键导出 Markdown / SRT / VTT / TXT / JSON。
> - **开启「AI 核查」时**，它调度你本机已有的 Agent CLI（`agy` / `codex` / `dsh` / `gemini` / 自定义 CLI）在隔离沙箱中联网查证，再由程序完成**确定性后验校验**（中转链接还原、真实域名与 404/主页提示、SSRF 防护、原字幕原话核对），并把过程落盘为结构化运行追踪 `meta.trace`；同时提供 MCP 工具扩展与自动化 Eval 评测标尺。
>
> **不越界，不盲信：默认纯粹提字幕，开启核查后，每条结论都有原话与出处可查。**

当前版本：**v1.0.0** · [快速开始](#快速开始windows) · [核心功能](#核心功能) · [MCP](#ai-客户端mcp) · [评测标尺](#自动化-eval-评测标尺) · [目录结构](#目录结构) · [开发与测试](#开发与测试) · [更新日志](#更新日志)

## 云端版本

私有 Sites 站点：[BiliScribe Cloud](https://biliscribe-cloud.shatancool1981.chatgpt.site)。云端版源代码在 [`site/`](site/)；它是原生 JavaScript Worker/Sites，不读取本机 `data/cookies.json`，首次使用需单独扫码登录。云端仅提取视频已有的 CC/AI 字幕，不执行 ASR 或 AI 核查。凭证加密后保存在浏览器的 HttpOnly、Secure、SameSite 会话 Cookie 中；字幕最多在 Worker 实例内存缓存 24 小时，实例回收即清除，导出由浏览器下载且不会永久保存。云端每次最多处理 3 个链接、单视频 8 个分 P；本地版适合更大的批量任务。

## 核心功能

### 1. 纯净字幕提取与归属防串轨

- **扫码登录与本地安全持久**：一次扫码约 **180 天**有效，登录凭证以临时文件原子写入 `data/cookies.json`，日志不输出 Cookie；支持断网区分「网络异常」与「未登录」。
- **多形态链接与串行队列**：支持 `bilibili.com/video/BV...`、`b23.tv` 短链（自动清洗尾标点并跟随跳转）、带 `?p=` 的分 P 链接、多链接与多 P 批量提取；任务通过**串行队列**自动排队，配合设备指纹预热、请求限速与有限退避重试控制 B 站访问频率。
- **语言筛选与多格式导出**：支持**仅中文（默认）/ 全部语言 / 仅英文**；支持导出 **Markdown（默认）/ SRT（UTF-8 BOM）/ VTT / TXT / JSON**，时间轴统一处理毫秒进位。
- **字幕归属防串轨与视频级隔离缓存**：缓存键绑定稳定字幕资源 ID，缓存与导出前均校验字幕归属；确认串轨时保留归属错误，不会将串轨误判为无轨或回退 ASR；本地缓存默认保留 24 小时，服务启动时自动清理失效条目。
- **可选本地 ASR 回退与真实溯源**：仅在字幕查询成功且确认无有效字幕轨时按入口设置下载音频并由本地 Paraformer 转写，输出明确标注为机器转写并生成版本化 `provenance`（含伴生 `.provenance.json` 或内嵌字段）。

### 2. 可验证 AI 验真工作台（本地 Web 专属，默认关闭）

- **双页社论工作台与严格隔离**：关闭开关时界面彻底隐藏核查与裁决元素，回归纯粹字幕提取；开启后升级为「总览页 + 分论点与证据页」双页工作台（冰川电光蓝暗/浅双主题），支持整片可信度裁决、中文衬线「视频核心主张」（`thesis_statement`）、三栏内容总结、主从双栏非零筛选与 `↑ / ↓` 键盘导航。
- **本机 Agent CLI 隔离沙箱调度**：在独立空临时目录中调度本机已安装的 **Antigravity CLI (`agy`) / Codex CLI (`codex`) / DeepSeek Harness (`dsh`) / Gemini CLI / 自定义 CLI**，剥离敏感环境变量、绝不传入 B 站 Cookie，并以 `<untrusted_video_content>` 边界隔离字幕内容防注入；未安装 CLI 时也可一键复制完整核查任务包（架构决策见 [`docs/adr/0001-local-agent-cli-architecture.md`](docs/adr/0001-local-agent-cli-architecture.md)）。
- **确定性后验校验**：报告返回后由后端执行纯代码确定性校验——还原 Google 中转重定向链接、批量检查全量外链 HTTP 状态（标出 404/失效与站点主页级模糊出处）、执行 SSRF 防护（拦截内网回环同时兼容代理 TUN `198.18.0.0/15` Fake-IP DNS 场景），并对原字幕引用执行确定性核对（`quote_verified`）。
- **任务控制、本地历史与双格式导出**：支持实时流式进度、随时取消与强杀子进程树、本地历史持久化及 Markdown / HTML 独立报告导出。

### 3. 运行可观测性与隐私保护

- **结构化运行追踪 `meta.trace`**：每次核查自动记录分阶段耗时（提示词准备、引擎执行、解析与外链校验、历史记录落盘）、工具调用/报错计数及限长动态活动时间线。
- **敏感信息自动脱敏**：`meta.trace` 与实时活动日志在入库及展示前统一对潜在 Cookie、Bearer Token、密钥等敏感字段脱敏为 `[REDACTED]` 并限制长度，避免塞入大段原始字幕；失败或超时场景精准记录 `error_stage` 与 `error_stage_label` 辅助排障。

### 4. MCP 协议扩展与离线/按需 Eval 评测标尺

- **6 个受限边界 MCP 工具**：在基础的 `get_capabilities`、`extract_subtitles`、`transcribe_local_audio` 之外，新增 `build_audit_package`、`list_audit_history`、`get_audit_report`；坚持不下载 B 站视频音频、不嵌套拉起本机 Agent CLI（`audit_cli_execution: false`）、不自动重探外链、`get_audit_report` 默认省略大字幕正文（`include_transcript=false`）的上下文安全边界。
- **12 条客观 Eval 评测集**：[`eval/`](eval/) 内置覆盖 4 类无争议场景的 12 条短切片样本（硬伤谣言 `hard_false`、修辞防误杀 `rhetoric_guard`、ASR 听错字 `asr_typo`、提示词注入与标题党 `injection_and_clickbait`）与确定性规则评分器，支持零花销 `--mock` 离线回归和按需 `--engine` 真实 CLI 评测。

## 快速开始（Windows）

1. 安装 **Python 3.10+**（勾选 *Add Python to PATH*）：https://www.python.org/downloads/
   （`启动.bat` 会自动检测版本，低于 3.10 会给出明确提示）
2. 双击 **`启动.bat`**（首次会自动创建虚拟环境并安装依赖，需联网，约 1–3 分钟）
3. 浏览器自动打开 `http://127.0.0.1:8765`（若端口被占，命令行窗口会显示实际端口）
4. 首次使用点「**扫码登录**」，用手机 B 站 App 扫码确认（建议小号）
5. 粘贴视频链接 → 选择格式与语言 →「开始提取」，完成后可直接下载或点「打开文件夹」

关闭黑色命令行窗口即停止服务；下次使用再双击 `启动.bat` 即可。

## 命令行用法

```bash
# 在项目目录激活虚拟环境后：
python -m biliscribe login                 # 扫码登录
python -m biliscribe status                # 查看登录状态与凭证到期时间
python -m biliscribe extract "视频链接"      # 默认导出 md（仅中文）
python -m biliscribe extract "链接" --fmts srt,md --pages 1,3-5
python -m biliscribe extract "链接" --langs zh      # 仅中文轨
python -m biliscribe extract "链接" --langs en      # 仅英文轨
python -m biliscribe extract "链接" --asr local    # 无字幕分P时启用本地 ASR
python -m biliscribe extract "链接1" "链接2"
echo "链接文本" | python -m biliscribe extract      # 支持管道输入
python -m biliscribe web --port 8765       # 启动网页控制台
python -m biliscribe logout                # 删除本地凭证
```

## AI 客户端（MCP）

可选安装 `requirements-mcp.txt` 后，通过 stdio MCP 对外提供 `get_capabilities`、`extract_subtitles`、`transcribe_local_audio`、`build_audit_package`、`list_audit_history`、`get_audit_report` 共 6 个工具。ASR 默认关闭，且 MCP 侧不会下载 B 站视频音频或嵌套拉起本地 Agent CLI；Windows 客户端配置示例与允许目录说明见 [`docs/mcp-local-ai.md`](docs/mcp-local-ai.md)。

网页默认勾选“无字幕时使用本地 ASR”，Windows `启动.bat` 会为本地 Web 服务启用该能力；只有字幕查询成功并确认没有任何有效字幕轨时才会下载音频并转写；网络、登录、限流、解析和字幕归属错误会保留为错误，不会启动 ASR。首次配置需按本机硬件安装 `requirements-asr.txt` 中的 FunASR/PyTorch（CUDA 版请先选择匹配的 PyTorch wheel）、安装 `requirements-audio.txt` 中的 yt-dlp，并确保 ffmpeg/ffprobe 在 PATH 中。CLI 仍需显式传入 `--asr local` 且设置 `BILISCRIBE_ASR_ENABLED=true`；MCP 的 ASR 开关也继续独立控制，默认关闭。未安装可选依赖时，取消网页勾选仍可正常提取 CC/AI 字幕。

## 输出文件与命名

- 默认输出到项目下的 `output/` 目录
- 本地 Web 的 `out_dir` 默认只接受项目 `output/`；确有合法自定义根时，可在启动服务前设置 `BILISCRIBE_WEB_ALLOWED_ROOTS`，例如 PowerShell：

  ```powershell
  $env:BILISCRIBE_WEB_ALLOWED_ROOTS = 'D:\字幕输出;E:\共享输出'
  ```

  该变量使用主机路径列表分隔符（Windows 为 `;`，其他系统遵循 `os.pathsep`，通常为 `:`），建议每项填写绝对路径。默认 `output/` 始终保留；自定义根是附加授权。Web 创建任务和 `/api/download` 共用这组根，并在解析 `..`、前缀相似路径和符号链接/junction 后验证目标仍位于允许根内。该配置仅作用于本地 Web，不改变 CLI、MCP 或云端输出策略。
- 单 P 视频：`{视频标题}_{BV号}.{语言}.{格式}`，例如 `堵桥来_BV11gYd6UEPv.ai-zh.srt`（文件名带 BV 号，不同视频同名标题也不会互相覆盖）
- 多 P 视频：自动建立 `{标题}_{BV号}/` 子文件夹，文件名为 `P{序号}-{分P标题}.{语言}.{格式}`
- **SRT 文件带 UTF-8 BOM**，Windows 记事本 / Pr / 剪映可直接正确识别中文，不会乱码
- VTT / TXT / JSON / Markdown 为 UTF-8 编码；时间轴已做毫秒进位处理（不会出现 `,1000` 毫秒）
- 本地 ASR 文件使用 `*.asr.*` 标识。SRT/VTT/TXT 旁会生成同名的 `.provenance.json`；JSON 内嵌完整 `provenance`，Markdown 在页头显示机器转写标识、来源、模型、设备和时间戳来源。重复导出时字幕与伴生文件都会编号避让，不会覆盖旧结果。

## 目录结构

```
BiliScribe/
├─ biliscribe/
│  ├─ api.py            # B站接口客户端（链接解析/视频信息/字幕/扫码登录）
│  ├─ auth.py           # 登录凭证本地持久化（原子写入，防损坏）
│  ├─ subtitles.py      # SRT/VTT/TXT/JSON/MD 转换（时间轴进位/缺字段容错）
│  ├─ service.py        # 提取编排、语言筛选、串行作业队列、文件命名
│  ├─ exports.py        # 字幕与 ASR 溯源伴生文件独占写入及避让命名
│  ├─ asr.py            # 可选 Paraformer 引擎与字幕片段接口
│  ├─ provenance.py     # 本地 ASR 与 MCP 共用的版本化机器转写溯源
│  ├─ audio.py          # 可选 B 站音频下载、ffmpeg 转码、临时文件清理
│  ├─ agent_engines.py  # 本机 Agent CLI 沙箱调度与流式事件解析
│  ├─ lie_detector.py   # 核查编排、后验校验、SSRF 防护、Trace 脱敏持久化与导出
│  ├─ mcp_server.py     # 可选 stdio MCP 服务（6 个工具，无嵌套安全边界）
│  ├─ cli.py            # 命令行入口
│  └─ web/
│     ├─ server.py      # FastAPI 本地网页控制台与提取 API
│     ├─ audit_api.py   # AI 测谎仪配置、任务队列、SSE 进度与历史导出路由
│     └─ static/        # 原生 HTML/CSS/JS 双页社论工作台（index.html / audit.js / audit.css）
├─ eval/
│  ├─ cases.json        # 12 条 4 维度无争议离线/真机评测样本
│  └─ run_eval.py       # 离线 Mock 与按需真实 CLI 确定性评测器
├─ site/                # 原生 JavaScript Worker/Sites 云端纯字幕版
├─ docs/
│  ├─ adr/
│  │  └─ 0001-local-agent-cli-architecture.md  # 本地 Agent CLI 调度架构决策记录
│  ├─ mcp-local-ai.md   # 本地 MCP 客户端配置、工具边界与 ASR 指南
│  └─ ...               # 架构调研、字幕归属规范与事故/验证复盘文档
├─ tests/               # 离线单元测试、Mock 基准与手工 Web E2E 脚本
├─ data/                # 本地运行目录：登录凭证与缓存（请勿外传、勿截图分享）
├─ output/              # 本地运行目录：导出的字幕与核查报告（请勿外传）
├─ DESIGN.md            # 双页社论工作台与冰川电光蓝视觉设计系统规范
├─ pytest.ini           # 固定离线 pytest 收集范围配置
├─ requirements*.txt    # 基础 / MCP / ASR / 音频可选依赖清单
├─ 启动.bat             # Windows 一键启动与版本检查脚本
└─ README.md
```

## 开发与测试

本地版使用 Python 3.10+、FastAPI、Uvicorn、httpx 和 qrcode；云端版使用原生 JavaScript Worker/Sites 与 Node.js 内置测试运行器。当前保留同步 `httpx.Client`，连接在单个串行作业中复用；队列和请求间隔用于控制 B 站访问频率，批量任务的实际速度受网络、字幕轨数和服务端限流影响。

### 全量离线验收与前端/云端校验

[`pytest.ini`](pytest.ini) 将默认收集范围固定为 [`tests/`](tests/) 中的离线单元测试（默认零联网、零 AI 花销，避免误扫嵌套目录）：

```powershell
# 1. Python 全量离线单元测试
.\.venv\Scripts\python.exe -m pytest -q

# 2. 前端静态语法检查
node --check biliscribe/web/static/audit.js

# 3. 云端 Worker 测试与构建
cd site
npm test
npm run build
```

无 `pytest` 环境下的最小 Python 离线回归与编译检查：

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_offline_maintenance
.\.venv\Scripts\python.exe tests\test_subtitle_guard.py
.\.venv\Scripts\python.exe -m compileall -q biliscribe
.\.venv\Scripts\python.exe tests\benchmark_mock.py
```

### 自动化 Eval 评测标尺

[`eval/run_eval.py`](eval/run_eval.py) 基于 [`eval/cases.json`](eval/cases.json) 中的 12 条样本运行纯代码确定性评分：

```powershell
# 零网络、零花销离线 Mock 回归（默认模式）
.\.venv\Scripts\python.exe -m eval.run_eval --mock

# 按需真跑本机已安装的真实 CLI 引擎（agy / codex / dsh / gemini）
.\.venv\Scripts\python.exe -m eval.run_eval --engine <agy|codex|dsh|gemini>
```

### 手工端到端脚本与本地运行数据

`tests/test_web.py`、`tests/test_web_extras.py` 和 `tests/test_web_extract.py` 是面向已启动本地网页服务的手工端到端脚本（前两者需要真实登录或 B 站访问，默认不由 `pytest` 收集）；准备好本地环境后可显式运行：

```powershell
.\.venv\Scripts\python.exe -m biliscribe web --port 8765
# 在另一个终端中：
.\.venv\Scripts\python.exe tests/test_web.py
.\.venv\Scripts\python.exe tests/test_web_extras.py
.\.venv\Scripts\python.exe tests/test_web_extract.py
```

本地缓存位于 `data/cache/`，默认有效 24 小时；失效文件在本地服务启动时清理。登录凭证位于 `data/cookies.json`，通过临时文件原子替换保存，登出时删除。`data/` 与 `output/` 均为本地运行数据，不应提交或分享；日志不会记录 Cookie 值。

## 更新日志

### v1.0.0 更新要点

- **双页社论工作台与核心主张拆分**：本地 Web UI 升级为「总览页 + 分论点与证据页」双页结构，采用冰川电光蓝高对比色阶与暗/浅双主题切换（设计规范见 [`DESIGN.md`](DESIGN.md)）；总览页聚焦整片可信度裁决、中文衬线「视频核心主张」（`thesis_statement`）与三栏「视频内容总结」，第 2 页提供主从双栏筛选、`↑ / ↓` 键盘导航、原字幕高亮上下文与证据卡片；关闭 AI 核查开关时彻底隐藏双页切换与裁决元素，回归纯粹字幕提取体验。
- **全量外链与原字幕确定性后验校验**：对报告内全部外链执行中转链接还原、HTTP 存活（含 404/主页提示）与 SSRF 防护校验（允许合理代理 TUN Fake-IP 场景同时拦截内网回环），并对原字幕引用执行确定性核对（`quote_verified`），减少幻觉引用与无效来源误导。
- **运行追踪 `meta.trace` 持久化与脱敏**：核查报告持久化结构化阶段耗时、工具调用统计及限长动态日志至 `meta.trace`，入库与展示前对潜在 Cookie/密钥等敏感信息做统一脱敏（`[REDACTED]`）与体积裁剪，异常时记录 `error_stage`。
- **MCP 核查扩展与无套娃边界**：新增 `build_audit_package`、`list_audit_history`、`get_audit_report` 三个打包/只读核查工具；坚守不下载视频音频、不嵌套拉起本地 Agent CLI、不自动重探外链与默认省略大字幕正文的上下文安全边界。
- **离线与按需自动化评测标尺**：新增 `eval/` 评测套件，支持 `--mock` 零花销离线回归与 `--engine <id>` 按需真实 CLI 评测。

### v0.3.1 更新要点

- **降低「提取到其他视频字幕」的风险**：当字幕资源 id 含有 aid+cid 归属段时，校验其是否属于当前视频；确认串轨时保留字幕归属错误，不会将该错误视为无轨，也不会下载音频或启动本地 ASR。部分纯十六进制资源 id 不含可核验的归属段；生产请求会同时使用字幕作者归属信息进行校验。
- 字幕列表查询统一走 bvid 形式（av 号链接经视频信息接口换算为 bvid），不再使用 aid 形式
- 正文缓存键改为稳定的字幕资源 id（不再含时效签名 auth_key），同一字幕轨刷新签名后仍命中缓存，且缓存天然按视频隔离
- 本地缓存的字幕列表同样经过归属校验，历史脏缓存会自动丢弃重拉

### v0.3.0 更新要点

- 网页控制台重新设计：深色影院风单栏布局、账号状态胶囊、扫码登录居中弹层、Toast 提示、移动端自适应
- 修复「字幕语言」选择在网页端不生效的问题（此前始终下载全部语言）
- 修复 SRT/VTT 毫秒四舍五入到 1000 时不进位、Markdown 时间戳超过 1 小时不显示小时的问题
- 修复字幕条目缺字段时可能报错中断的问题
- 文件名加入 BV 号，避免同名视频互相覆盖；SRT 改为带 BOM 的 UTF-8
- 提取作业改为串行队列，网页端可见「排队中」状态，任务列表自动限流清理
- 端口被占用时自动寻找可用端口，不再直接崩溃
- 断网时区分「网络异常」与「未登录」，不再误报登录失效
- 凭证文件改为原子写入，避免写入中途异常损坏
- 短链尾随中文标点（句号、括号等）自动清洗
- `启动.bat` 增加 Python 版本检测；命令行无参数运行时给出提示而非挂起

## 常见问题

- **提示未登录 / 字幕为空？** B 站字幕接口必须登录，游客拿不到字幕列表；请先扫码登录。
- **顶栏显示「网络异常，登录态未校验」？** 断网时无法联网校验凭证，本地凭证仍在；网络恢复后刷新页面即可。
- **二维码失效？** 二维码 180 秒有效，失效后点弹层中的「重新获取二维码」即可；重复点扫码会自动释放上一个二维码会话。
- **视频提示「无所选语言的 CC/AI 字幕」？** 视频可能没有所选语言的字幕；仅当字幕查询成功并确认没有任何有效字幕轨时，网页才会按设置回退到本地 ASR。网络、登录、限流、解析和字幕归属错误会保留为错误，不会启动 ASR。
- **网页上明明有字幕，软件却偶尔提示无字幕？** 短时间高频请求会触发 B 站临时限流（字幕列表概率性返回空）。软件会逐轮更换缓存破坏参数并退避重试；空正文不会写入 24 小时缓存，成功提取过的视频再次导出才会走缓存。遇到持续限流时等几分钟再试即可。
- **字幕接口返回其他视频的轨道？** 程序会保留字幕归属错误，不下载音频、不启动 ASR，也不会导出疑似其他视频的字幕。
- **支持哪些字幕语言？** 视频提供几种语言就可导出几种（实测可同时拿到中、英、西、葡等 AI 翻译轨）；语言代码按词缀和常见别名匹配，如 `zh` 同时命中 `ai-zh`、`zh-CN`、`zh-Hans` 和 `cmn`。
- **换电脑 / 重新安装？** 复制整个项目目录即可；`data/` 里是登录凭证，不要分享给他人。
- **安全吗？** 程序对 B 站的请求用于登录、视频与字幕接口以及可选的音频下载，字幕正文来自 B 站字幕 CDN。首次配置可选本地 ASR 时需要额外安装 PyTorch/FunASR 等依赖，首次转写还会从 ModelScope、Hugging Face 等模型仓库下载模型；随后音频下载、ffmpeg 转码与 ASR 均在本机执行，不会上传到你运行的云端 Worker。云端版仅提取 B 站已有 CC/AI 字幕，不下载或转写音频。开启 AI 核查时，本机 Agent CLI 运行在独立空临时目录中且不接收 B 站凭证。本地凭证保存在 `data/`（原子写入），日志不会打印 Cookie。

## 合规声明

本工具仅供**个人学习与研究**：请使用本人账号访问你本有权限观看的内容，不得用于大规模爬取、
公开再发布/转售字幕、绕过付费或权限控制。字幕版权归 UP 主与哔哩哔哩所有，因使用产生的
后果由使用者自行承担。

## 致谢

接口行为参考社区文档 [bilibili-API-collect](https://github.com/SocialSisterYi/bilibili-API-collect)
与 [BBDown](https://github.com/nilaoda/BBDown)、[yt-dlp](https://github.com/yt-dlp/yt-dlp) 等开源项目。

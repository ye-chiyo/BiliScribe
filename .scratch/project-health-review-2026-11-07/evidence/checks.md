# 本轮命令与环境摘要

日期：2026-11-07。所有命令在仓库根执行，Worker 命令在 site 目录。PowerShell 的终端编码偶尔显示乱码；JSON/Markdown持久证据用显式 UTF-8，未据终端乱码判产品缺陷。

| 命令/方法 | 实际结果 | 输出归档 |
|---|---|---|
| `.venv/Scripts/python.exe -m pytest -q` | 97 passed / 75.76s / exit0 | pytest.txt |
| `.venv/Scripts/python.exe -m unittest tests.test_offline_maintenance` | Ran5 /0.964s /OK/exit0 | 本轮工具输出，摘要在此 |
| `node --test tests/*.test.mjs` | 39pass/0fail/0skip/12.430s/exit0 | 本轮工具输出，摘要在此 |
| `audit_checks.py` | 正常请求成功；非法格式误报；自定义目录下载403；临时build/check exit0 | backend-probes.json |
| `extraction_edge_probes.py` | 7组边界行为完成，exit0 | extraction-edge-results.json |
| `node cloud-session-repro.mjs` | 无缓存权限拒绝对照 + 跨会话缓存复用重现，exit0 | cloud-session-repro.json |
| `cloud-mcp-repro.py` | 格式/覆盖/溯源问题重现，exit0 | cloud-mcp-repro.json |
| `mcp_protocol.py` | stdio初始化/工具发现/ASR关闭拒绝，exit0 | mcp-protocol.json |
| `cache_benchmark.py` | 4组×3次，exit0 | cache-benchmark.json |
| `make_speech_fixtures.ps1` / `asr_runtime.py` | 本地TTS及真实CUDA推理完成，exit0 | synthetic-audio/、asr-runtime.json/.log |
| Sites get_site | 对本地配置项目返回 Sites project not found；未变更站点 | deployment-metadata.json |

环境：Windows，Python3.13.13；httpx0.28.1、FastAPI0.141.1、Uvicorn0.53.0、pytest9.1.1、MCP1.30.0、FunASR1.4.16、torch/torchaudio2.11.0+cu128；RTX4060Laptop8GiB；ffmpeg/ffprobe可定位；Node24.16.0。SDK握手返回的 server version 1.30.0 是 SDK/server 报告，不是 BiliScribe 产品版本；产品自报 v0.3.1。

重跑所有脚本可能消耗GPU或启动本地临时服务，须按需要选择；不把审计脚本加入默认测试发现。审计原型 Response 首次缺 status_code 的错误已在审计脚本内补齐，重跑成功；没有修改产品代码来让探针通过。

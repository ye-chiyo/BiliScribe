"""Actual stdio handshake and tool discovery; does not read credentials or call Bilibili."""
import json
import os
import sys
from pathlib import Path
import anyio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
ROOT = Path(__file__).resolve().parents[3]

async def main():
    env = dict(os.environ)
    env.update(BILISCRIBE_ASR_ENABLED="false", PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    params = StdioServerParameters(command=sys.executable, args=["-m", "biliscribe.mcp_server"], cwd=str(ROOT), env=env)
    with anyio.fail_after(45):
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                initialized = await session.initialize()
                tools = await session.list_tools()
                invalid = await session.call_tool("transcribe_local_audio", {"audio_path": str(ROOT / "not-existing-audit.wav")})
                result = {"server": initialized.serverInfo.model_dump(),
                    "tools": [{"name": t.name, "input_schema": t.inputSchema} for t in tools.tools],
                    "disabled_asr_call": invalid.model_dump(mode="json"),
                    "scope": "Actual stdio handshake/list/tools; disabled ASR call only. No credential-dependent tools called."}
                (Path(__file__).parent / "mcp-protocol.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
                print(json.dumps({"server": result["server"], "tools": [t.name for t in tools.tools],
                                  "disabled_asr_is_error": invalid.isError}, ensure_ascii=False))

if __name__ == "__main__": anyio.run(main)

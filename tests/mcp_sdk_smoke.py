"""Optional real-client smoke: python -m pip install mcp; python tests/mcp_sdk_smoke.py."""
import asyncio
import json
from pathlib import Path
import sys
import tempfile
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
import subprocess

ROOT=Path(__file__).resolve().parents[1]

async def main():
    with tempfile.TemporaryDirectory() as folder:
        launch=StdioServerParameters(command=sys.executable,args=[str(ROOT/"mcp_server.py"),"--data-dir",folder])
        async with stdio_client(launch) as (r,w):
            async with ClientSession(r,w) as session:
                await session.initialize()
                tool_list=(await session.list_tools()).tools
                names={t.name for t in tool_list}
                assert {"grow_propose","grow_mentor_context","grow_checkin"} <= names
                assert "grow_owner_decide" not in names and "grow_export" not in names
                p=await session.call_tool("grow_propose",{"action":"save_protocol","request_id":"sdk-init","payload":{"mentor_name":"SDK 演示伙伴","timezone":"Asia/Shanghai"}})
                assert not p.isError,p
                proposal=json.loads(p.content[0].text)
                assert proposal["state"]=="pending"
        subprocess.run([sys.executable,str(ROOT/"app.py"),"--data-dir",folder,"call","owner_decide",
                        json.dumps({"proposal_id":proposal["id"],"decision":"approve"})],check=True,capture_output=True)
        async with stdio_client(launch) as (r,w):
            async with ClientSession(r,w) as session:
                await session.initialize()
                d=await session.call_tool("grow_mentor_context",{})
                assert not d.isError and json.loads(d.content[0].text)["protocol"]["mentor_name"]=="SDK 演示伙伴"
        print("OK: Python MCP SDK listed",len(tool_list),"tools; persisted state survived a new server process.")

asyncio.run(main())

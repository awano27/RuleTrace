"""Verify the optional adapter via a real child process and the Python MCP SDK."""
import asyncio
import json
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def test_mcp():
    proc=StdioServerParameters(command=sys.executable,args=["-B","-m","ruletrace","mcp"])
    async with stdio_client(proc) as (reader,writer):
        async with ClientSession(reader,writer) as client:
            await client.initialize()
            tools=(await client.list_tools()).tools
            assert {t.name for t in tools}=={"meeting_rules","compare_sql","replay_rule"}
            for tool,params,key in [
                ("meeting_rules",{"decisions":"決済は注文店舗で照合。秘密文字列 XYZ_FICTION"},"suggestions"),
                ("compare_sql",{"sql_path":"ruletrace/samples/orders.sql"},"actual"),
                ("replay_rule",{"rule_path":"examples/order.rule.json"},"diff")]:
                result=await client.call_tool(tool,params)
                text=result.content[0].text
                assert not result.isError and key in json.loads(text),result
                assert "XYZ_FICTION" not in text and "demo-reviewer" not in text
            print("MCP stdio: 3 tools passed")
if __name__=="__main__":
    asyncio.run(test_mcp())

"""Verify the optional adapter via a real child process and the Python MCP SDK."""
import asyncio
import json
import sys
import tempfile
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def test_mcp(root):
    proc=StdioServerParameters(command=sys.executable,args=["-B","-m","ruletrace","--root",str(root),"mcp"])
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
            for tool,params in [("compare_sql",dict(sql_path="boundary.sql")),("replay_rule",dict(rule_path="examples/order.rule.json"))]:
                result=await client.call_tool(tool,params)
                text=result.content[0].text
                assert not result.isError and "378923" not in text and "378922" not in text
                assert not json.loads(text)["allMatch"]
            result=await client.call_tool("compare_sql",dict(sql_path="boundary.sql",points=[{"field":"payment","value":378923}]))
            text=result.content[0].text
            assert "378923" in text and "378922" not in text and "378924" not in text
            result=await client.call_tool("compare_sql",dict(sql_path="cancel.sql",kind="cancel",rule="inclusive",hours=48,fee=25))
            assert "48時間前まで無料" in result.content[0].text and "25%" in result.content[0].text
            print("MCP stdio: 3 tools passed, hidden and shared boundaries verified")
if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        (root/"examples").mkdir()
        (root/"ruletrace/samples").mkdir(parents=True)
        (root/"ruletrace/samples/orders.sql").write_bytes(Path("ruletrace/samples/orders.sql").read_bytes())
        for name in ("order.rule.json","fixed.sql"):
            (root/"examples"/name).write_bytes((Path("examples")/name).read_bytes())
        (root/"cancel.sql").write_bytes(Path("ruletrace/samples/cancel.sql").read_bytes())
        query=Path("examples/fixed.sql").read_text("utf-8").strip().rstrip(";")+" WHERE p.amount <> 378923"
        for path in (root/"boundary.sql",root/"examples"/"fixed.sql"):
            path.write_text(query,encoding="utf-8")
        asyncio.run(test_mcp(root))

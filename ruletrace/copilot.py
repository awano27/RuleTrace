"""Read-only MCP tools. No file discovery, approvals or writes."""
from .cases import inspect, make, read_subject, safe_result, encode
from .meeting import parse

def build(root):
    from mcp.server.fastmcp import FastMCP
    from .__main__ import check, load
    app=FastMCP("RuleTrace",log_level="ERROR")
    @app.tool()
    def meeting_rules(decisions:str)->str:
        """Preview sanitized rule suggestions from a short Work IQ decision excerpt. No approval."""
        return encode(safe_result(parse,decisions,"workiq"))
    @app.tool()
    def compare_sql(sql_path:str,kind:str="orders",rule:str="order",hours:int=24,fee:int=50,
                    schema_path:str="",mode:str="any")->str:
        """Compare SQL against fictional examples. Use relative paths. orders: order/pickup; cancel: inclusive/exclusive."""
        def run():
            schema=load(root,schema_path) if schema_path else None
            opts=dict(kind=kind,rule=rule,mode=mode,hours=hours,fee=fee,origin="copilot")
            r=inspect(make(opts,sql_path,schema),read_subject(root,sql_path))
            r.pop("mutations",None)
            return r
        return encode(safe_result(run))
    @app.tool()
    def replay_rule(rule_path:str)->str:
        """Re-read the target SQL and check a locally reviewed .rule.json; never save or approve."""
        return encode(safe_result(check,root,rule_path))
    return app

def start(root):
    build(root).run(transport="stdio")

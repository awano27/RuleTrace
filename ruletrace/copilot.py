"""Read-only MCP tools. No file discovery, approvals or writes."""
from .cases import inspect, make, read_subject, safe_result, encode
from .meeting import parse

def for_copilot(result,shared=None):
    """Keep auto-discovered literals local, including during approved-case replay."""
    if "analysis" not in result:
        return result
    info=result["analysis"]
    result["analysis"]=dict(comparisons=len(info["terms"]),truncated=info["truncated"],
                            skipped=len(info["unavailable"]),partial=info.get("partial",False))
    def visible(trial):
        allowed={r[-1] for r in trial["expected"]}
        trial["actual"]=[r[:-1]+[r[-1] if r[-1] in allowed else "?"] for r in trial["actual"]]
        return trial
    visible(result)
    result["probes"]=[
        {k:p[k] for k in ("key","diff","rows")} if "point" in p and p["point"] not in (shared or [])
        else visible(p) for p in result["probes"]]
    return result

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
                    schema_path:str="",mode:str="any",points:list[dict]|None=None)->str:
        """Compare SQL against fictional examples. Use relative paths. orders: order/pickup; cancel: inclusive/exclusive."""
        def run():
            schema=load(root,schema_path) if schema_path else None
            opts=dict(kind=kind,rule=rule,mode=mode,hours=hours,fee=fee,origin="copilot")
            if points is not None:
                opts["points"]=points
            r=inspect(make(opts,sql_path,schema),read_subject(root,sql_path))
            r.pop("mutations",None)
            return for_copilot(r,points)
        return encode(safe_result(run))
    @app.tool()
    def replay_rule(rule_path:str)->str:
        """Re-read the target SQL and check a locally reviewed .rule.json; never save or approve."""
        return encode(for_copilot(safe_result(check,root,rule_path)))
    return app

def start(root):
    build(root).run(transport="stdio")

"""Bounded integer trials. SQL supplies inputs only, never the expected result."""
import json
import re
from copy import deepcopy
from pathlib import Path

from . import Problem
from .engine import violations

LIMITS=json.loads((Path(__file__).parent/"samples"/"boundaries.json").read_text("utf-8"))
EXPRESSION=re.compile(LIMITS["pattern"],re.I|re.ASCII)
REVERSE={"<":">",">":"<","<=":">=",">=":"<="}

def checked(points,kind):
    fields=("minutes",) if kind=="cancel" else ("payment","order")
    if not isinstance(points,list) or not 1<=len(points)<=LIMITS["maxSaved"]:
        raise Problem("保存する境界例は1～24件にしてください。")
    out=[]
    for p in points:
        if (not isinstance(p,dict) or set(p)!={"field","value"} or p["field"] not in fields
                or type(p["value"])!=int or not 0<=p["value"]<=LIMITS["maxValue"] or p in out):
            raise Problem("境界例の項目・値・重複を確認してください。")
        out.append(dict(field=p["field"],value=p["value"]))
    return out

def analyze(sql,kind,tables):
    if kind=="cancel":
        fields={"minutes_left":"minutes"}
    else:
        fields={}
        for role,name in [("orders","order"),("payments","payment")]:
            key=list(tables[role]["columns"])[-1].lower()
            fields[key]=name if key not in fields else None
    terms=[]
    truncated=False
    for match in EXPRESSION.finditer(sql):
        left,op,right=match.groups()
        if left.isdigit():
            left,right=right,left
            op=REVERSE.get(op,op)
        field=fields.get(left.split(".")[-1].strip().lower())
        if not field or not right.isdigit():
            continue
        term=dict(field=field,op=op,limit=int(right))
        if term not in terms:
            if len(terms)>=LIMITS["maxTerms"]:
                truncated=True
                break
            terms.append(term)
    points=[]
    for term in terms:
        for n in (term["limit"]-1,term["limit"],term["limit"]+1):
            p=dict(field=term["field"],value=n)
            if n>=0 and p not in points:
                points.append(p)
    return terms,points,truncated

def generate(base,tables,links,point):
    data=deepcopy(base)
    field,value=point["field"],point["value"]
    if field=="minutes":
        return {"bookings":[["B9",value]]}
    if not links:
        return None
    oid,pid,_=links[0]
    order=next(row for row in data["orders"] if row[0]==oid)
    payment=next(row for row in data["payments"] if row[0]==pid)
    # A second, unrelated payment must not decide this point's outcome.
    data={"orders":[order],"payments":[payment]}
    target,other=(order,payment) if field=="order" else (payment,order)
    target[-1]=value
    if any(violations(tables,data)):
        other[-1]=value
        if any(violations(tables,data)):
            return None
    return data

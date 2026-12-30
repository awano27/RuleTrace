"""Bounded integer trials. SQL supplies inputs only, never the expected result."""
import json
import re
from copy import deepcopy
from pathlib import Path

from . import Problem
from .engine import violations

LIMITS=json.loads((Path(__file__).parent/"samples"/"boundaries.json").read_text("utf-8"))
TOKEN=re.compile(LIMITS["token"],re.I|re.ASCII)
REVERSE=LIMITS["reverse"]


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

def _operands(tokens, fields, start):
    """Parse only a whole integer, a field or a field with one fixed offset."""
    def atom(i, depth=0):
        if depth > 12 or i >= len(tokens):
            raise ValueError
        t=tokens[i]
        if t=="(":
            value,i=expression(i+1, depth+1)
            if tokens[i]!=")":
                raise ValueError
            return value,i+1
        if t.isascii() and t.isdecimal() and len(t)<=13 and int(t)<=LIMITS["maxValue"]:
            return (None,int(t)),i+1
        field=fields.get(t)
        if not field:
            raise ValueError
        return (field,0),i+1

    def expression(i, depth=0):
        (field,n),i=atom(i,depth)
        if field and not n and tokens[i] in ("+","-"):
            sign=1 if tokens[i]=="+" else -1
            (rhs,offset),i=atom(i+1,depth)
            if rhs:
                raise ValueError
            n=sign*offset
        return (field,n),i

    def number(i):
        (field,n),i=atom(i)
        if field:
            raise ValueError
        return n,i

    (field,offset),i=expression(start)
    negate=tokens[i]=="not"
    if negate:
        i+=1
    op=tokens[i]
    i+=1
    if op in REVERSE and not negate:
        (rhs,n),i=expression(i)
        if bool(field)==bool(rhs):
            raise ValueError
        if rhs:
            field,n,offset,op=rhs,offset,n,REVERSE[op]
        values=[(op,n)]
    elif field and op=="between":
        low,i=number(i)
        if tokens[i]!="and":
            raise ValueError
        high,i=number(i+1)
        values=[("not between" if negate else "between",n) for n in (low,high)]
    elif field and op=="in" and tokens[i]=="(":
        values=[]
        while True:
            n,i=number(i+1)
            values.append(("not in" if negate else "in",n))
            if tokens[i]==")":
                i+=1
                break
            if tokens[i]!=",":
                raise ValueError
    else:
        raise ValueError
    if tokens[i] not in LIMITS["ends"]:
        raise ValueError
    return [(field,op,n-offset) for op,n in values]


def _simple_cases(tokens, fields):
    """Expose comparisons in CASE column WHEN n without changing executed SQL."""
    result, stack = [], []
    partial = False
    for i, token in enumerate(tokens):
        if token == "case":
            field = None
            if tokens[i+1] != "when":
                j = i+1
                while tokens[j] == "(":
                    j += 1
                end = j+1+(j-i-1)
                if (end < len(tokens) and tokens[end] == "when" and fields.get(tokens[j])
                        and all(v == ")" for v in tokens[j+1:end])):
                    field = tokens[j]
                else:
                    partial = True
            stack.append(field)
        if token == "end" and stack:
            stack.pop()
        result.append(token)
        if token == "when" and stack and stack[-1]:
            result.extend([stack[-1], "="])
    return result, partial


def analyze(sql,kind,tables):
    """SQL suggests inputs only. Every expected result still comes from the rule."""
    terms,seen=[],set()
    truncated=partial=False
    for part in re.split(r"\bunion\s+all\b",sql.lower(),flags=re.ASCII):
        fields={}
        aliases={t:a for t,a in re.findall(r"\b(?:from|join)\s+(\w+)\s+(?:as\s+)?(\w+)",part)}
        roles=[("bookings","minutes")] if kind=="cancel" else [("orders","order"),("payments","payment")]
        if kind=="custom":
            roles=[("custom","input")]
        for role,field in roles:
            name=tables[role]["table"].lower()
            key=list(tables[role]["columns"])[-1].lower()
            fields[key]=field if key not in fields else None
            fields[name+"."+key]=field
            if role!="bookings" and name in aliases:
                fields[aliases[name]+"."+key]=field
        tokens=[re.sub(r"\s","",t) for t in TOKEN.findall(part)]+[""]
        tokens, skipped_case = _simple_cases(tokens, fields)
        partial = partial or skipped_case
        for idx,t in enumerate(tokens):
            if t not in LIMITS["starts"]:
                continue
            i=idx+1
            # Skip grouping parentheses and NOT, never a function name or operand.
            while True:
                try:
                    values=_operands(tokens,fields,i)
                    break
                except (IndexError,ValueError):
                    if tokens[i] not in ("(","not"):
                        values=[]
                        break
                    i+=1
            if not values:
                fragment=[]
                for j in range(i,len(tokens)):
                    if tokens[j] in ("and","or","then","order","end","when","where",""):
                        break
                    fragment.append(tokens[j])
                if any(k in fields for k in fragment) and any(re.match(r"[.0-9]",k) for k in fragment):
                    partial=True
            for field,op,n in values:
                if not 0<=n<=LIMITS["maxValue"]:
                    partial=True
                elif (field,n) not in seen:
                    seen.add((field,n))
                    if len(terms)>=LIMITS["maxTerms"]:
                        truncated=True
                    else:
                        terms.append(dict(field=field,op=op.upper(),limit=n))
    points=[]
    for term in terms:
        for n in (term["limit"]-1,term["limit"],term["limit"]+1):
            p=dict(field=term["field"],value=n)
            if 0<=n<=LIMITS["maxValue"] and p not in points:
                points.append(p)
    return terms,points,truncated,partial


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

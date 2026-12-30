"""Test expectations come from a selected rule, never from running the subject."""
import hashlib
import json
import re
import sqlite3
import time
from copy import deepcopy
from pathlib import Path

from . import VERSION, Problem
from . import boundaries
from .engine import BOOK, DEFAULT, ROLES, alternatives, compare, examples, execute, statement, validate_schema, violations
from .meeting import ORIGINS

RULES={"orders":("order","pickup"), "cancel":("inclusive","exclusive")}
AMOUNT_CASES=json.loads((Path(__file__).parent/"samples"/"amount-cases.json").read_text("utf-8"))
CHOICES={"order":"注文店舗","pickup":"受取店舗","inclusive":"境界を含む","exclusive":"境界を含まない"}

def encode(data):
    return json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+"\n"

def stamp(c):
    return hashlib.sha256(encode(c).encode()).hexdigest()

def clean(opts):
    kind=opts.get("kind","orders")
    if kind not in RULES:
        raise Problem("検証の種類が不明です。")
    fixed={"kind":kind, "rule":opts.get("rule",RULES[kind][0]), "mode":opts.get("mode","any"),
           "source":opts.get("source","manual"),"origin":opts.get("origin","machine"),
           "hours":opts.get("hours",24), "fee":opts.get("fee",50),
           "cardinality":opts.get("cardinality","1:1"),"db":opts.get("db","SQLite")}
    if (fixed["rule"] not in RULES[kind] or fixed["mode"] not in ("any","same","different","unconfirmed")
        or fixed["source"] not in ORIGINS or fixed["origin"] not in ("machine","human","copilot","saved")
        or fixed["db"] not in ("SQLite","SQL Server","PostgreSQL","MySQL","Other")
        or fixed["cardinality"] not in ("1:1","1:N")):
        raise Problem("規則の指定を確認してください。")
    if not (type(fixed["hours"])==int and 1<=fixed["hours"]<=720 and type(fixed["fee"])==int and 1<=fixed["fee"]<=100):
        raise Problem("時間は1～720、割合は1～100の整数にしてください。")
    if opts.get("pairs"):
        if kind!="orders" or opts["pairs"] not in ("00","10","01","20","02","12","21"):
            raise Problem("決済の指定は1対1にしてください。","review")
        fixed["pairs"]=opts["pairs"]
    if "points" in opts:
        fixed["points"]=boundaries.checked(opts["points"],kind)
    return fixed

def synthetic(opts, tables, avoid=()):
    if opts["kind"]=="cancel":
        limit=opts["hours"]*60
        return {"bookings":[[f"B{i+1}",v] for i,v in enumerate([limit+1,limit,limit-1,0])]}
    if opts["cardinality"]!="1:1":
        raise Problem("分割決済は1対1の検証対象外です。対応関係を確認してください。","review")
    start=time.monotonic()
    for data in examples(tables,opts["mode"],avoid,opts["rule"]):
        if time.monotonic()-start>.5:
            raise Problem("例の生成が制限時間を超えました。")
        if not any(row[1]!=row[2] for row in data["orders"]):
            continue
        return data
    raise Problem("確認した制約では店舗の違いを示す例が見つかりません。各表2行、探索は最大0.5秒です。合否は未確定です。","same")

def oracle(opts, data):
    if opts["kind"]=="cancel":
        t=opts["hours"]*60
        return [[ident,0 if minutes>t or (minutes==t and opts["rule"]=="inclusive") else opts["fee"]]
                for ident,minutes in data["bookings"]]
    idx=1 if opts["rule"]=="order" else 2
    return [[o[0],p[0],p[3]] for o in data["orders"] for p in data["payments"] if (o[idx],o[3])==(p[1],p[2])]

def summary(opts):
    if opts["kind"]=="orders":
        if opts.get("pairs"):
            return "指定した組　"+"、".join(f"O{i} → "+(f"P{v}" if v!="0" else "対応なし")
                                         for i,v in enumerate(opts["pairs"],1))
        return f'決済は{CHOICES[opts["rule"]]}と注文番号で照合する。'
    border="まで" if opts["rule"]=="inclusive" else "より前は"
    return f'予約の{opts["hours"]}時間前{border}無料。それ以降のキャンセル料は{opts["fee"]}%。'

def make(opts, path, schema=None, avoid=()):
    opts=clean(opts)
    kind=opts["kind"]
    tables=(schema or DEFAULT) if kind=="orders" else BOOK
    if kind=="orders":
        validate_schema(tables)
    try:
        data=synthetic(opts,tables,avoid)
    except Problem as ex:
        if ex.state!="same":
            raise
        return dict(format=1,options=opts,target=path,tables=tables,reason=str(ex))
    probes=[]
    if kind=="orders":
        # A store-only join can give the correct pairings for a cross-store
        # permutation. Also exercise different numbers at the same store.
        for rows in examples(tables,opts["mode"],avoid,opts["rule"]):
            left=rows["orders"]
            if left[0][1]==left[1][1] and left[0][3]!=left[1][3]:
                probes.append({"fixture":rows,"expected":oracle(opts,rows)})
                break
    rejected=next(x for x in RULES[kind] if x!=opts["rule"])
    expected=oracle(opts,data)
    if opts.get("pairs"):
        expected=[[data["orders"][i][0],data["payments"][int(v)-1][0],data["payments"][int(v)-1][-1]]
                  for i,v in enumerate(opts["pairs"]) if v!="0"]
        if compare(expected,oracle({**opts,"rule":rejected},data))["ok"]:
            rejected=opts["rule"]
    result=dict(format=1,options=opts,target=path,tables=tables,fixture=data,
                expected=expected,known_wrong=rejected,probes=probes,
                output=["left_id","right_id","amount"] if kind=="orders" else ["booking_id","fee_rate"])
    if opts.get("points"):
        result.update(format=2,boundaries=[])
        for point in opts["points"]:
            trial=boundaries.generate(data,tables,oracle(opts,data),point)
            if trial is None:
                raise Problem("保存した境界例と現在の制約が一致しません。","review")
            result["boundaries"].append(dict(point=point,fixture=trial,expected=oracle(opts,trial)))
    return result

def check_path(root, name, suffix=".sql"):
    if not isinstance(name,str) or "\\" in name or any(v in name for v in [":","\0",".."]) or name.startswith("/"):
        raise Problem("プロジェクト内の相対パスを指定してください。")
    root=Path(root).resolve()
    p=(root/name).resolve()
    if not p.is_relative_to(root) or not p.name.lower().endswith(suffix) or not p.is_file() or p.stat().st_size>300000:
        raise Problem("対象ファイルを開けません。相対パスとサイズを確認してください。")
    return p

def read_subject(root, name):
    try:
        return check_path(root,name).read_text("utf-8-sig")
    except (OSError,UnicodeError):
        raise Problem("SQLをUTF-8で読み取れません。") from None

def query_for(case,rule=None):
    o=case["options"]
    return statement(o["kind"],rule or o["rule"],case["tables"],o["hours"],o["fee"])

def paired_amounts(opts,base,values):
    varied=deepcopy(base)
    amounts=dict(zip((r[0] for r in base["orders"]),values,strict=True))
    payments={pid:amounts[oid] for oid,pid,_ in oracle(opts,base)}
    for order in varied["orders"]:
        order[-1]=amounts[order[0]]
    for payment in varied["payments"]:
        payment[-1]=payments.get(payment[0],payment[-1])
    return varied

def runtime_probes(case):
    """Derive reproducible checks without rewriting a format-1 approval or its digest."""
    opts=case["options"]
    if opts["kind"]=="cancel":
        t=opts["hours"]*60
        return [("time",{"bookings":[["B5",t*2+17],["B6",t//2],["B7",1],["B8",t+30]]})], []
    schema,base=case["tables"],case["fixture"]
    checks=[("number",p["fixture"]) for p in case["probes"]]
    skipped=[] if checks else ["number"]
    # Preserve the order-payment mapping, including the pickup-store permutation.
    links=oracle(opts,base)
    cash=base["payments"][0][-1]
    for amounts in ((3200,4800),(cash,cash+1),(cash-1,cash)):
        if min(amounts)<0 or max(amounts)>10**15:
            continue
        varied=deepcopy(base)
        by_order=dict(zip((r[0] for r in base["orders"]),amounts))
        by_payment={pid:by_order[oid] for oid,pid,_ in links}
        for payment in varied["payments"]:
            payment[-1]=by_payment.get(payment[0],cash)
        # Prefer to distinguish the payment amount from the order amount.
        # A confirmed reference may require the amounts to move together.
        if any(violations(schema,varied)):
            for order in varied["orders"]:
                order[-1]=by_order[order[0]]
        if len(set(by_payment.values()))==2 and not any(violations(schema,varied)):
            checks.append(("amount",varied))
            break
    else:
        skipped.append("amount")
    stores=("C","D") if opts["rule"]=="order" else ("D","C")
    alternate={"orders":[["O3","C","D","00086",cash],["O4","D","C","791",cash]],
               "payments":[["P3",stores[1],"791",cash],["P4",stores[0],"00086",cash]]}
    if any(violations(schema,alternate)):
        skipped.append("alternate")
    else:
        checks.append(("alternate",alternate))
    for key,amounts in AMOUNT_CASES.items():
        varied=paired_amounts(opts,base,amounts)
        if any(violations(schema,varied)):
            varied["orders"]=base["orders"]
        if any(violations(schema,varied)):
            skipped.append(key)
        else:
            checks.append((key,varied))
    return checks,skipped

def visible_rows(data,actual):
    allowed={r[0] for rows in data.values() for r in rows}
    return [[v if v in allowed else "?" for v in r[:-1]]+[r[-1]] for r in actual]

def assess(case, sql, confirmed=False):
    if "reason" in case:
        raise Problem(case["reason"],"same")
    opts=clean(case["options"])
    schema,data=case["tables"],case["fixture"]
    kind=opts["kind"]
    if kind=="orders":
        validate_schema(schema)
    elif schema!=BOOK:
        raise Problem("対象の予約スキーマではありません。")
    if any(len({row[0] for row in rows})!=len(rows) for rows in data.values()):
        raise Problem("行IDの重複を確認してください。","review")
    if opts["cardinality"]!="1:1":
        raise Problem("1対多の規則は別途確認が必要です。","review")
    actual=execute(schema,data,sql,kind)
    expected=case["expected"]
    bad=execute(schema,data,query_for(case,case["known_wrong"]),kind)
    if compare(expected,bad)["ok"]:
        raise Problem("既知の誤りを検出できません。期待値と制約を見直してください。")
    diff=compare(expected,actual)
    probe_results=[]
    checks,skipped=runtime_probes(case)
    for key,fixture in checks:
        wanted=oracle(opts,fixture)
        got=execute(schema,fixture,sql,kind)
        probe_results.append(dict(key=key,fixture=fixture,expected=wanted,actual=visible_rows(fixture,got),
                                  diff=compare(wanted,got),rows=len(got)))
    terms,points,truncated,partial=boundaries.analyze(sql,kind,schema)
    saved=opts.get("points",[])
    links=oracle(opts,data)
    unavailable=[]
    for point in saved+[p for p in points if p not in saved]:
        fixture=boundaries.generate(data,schema,links,point)
        if fixture is None:
            if point in saved:
                raise Problem("保存した境界例を再現できません。","review")
            unavailable.append(point)
            continue
        wanted=oracle(opts,fixture)
        got=execute(schema,fixture,sql,kind)
        probe_results.append(dict(key="boundary",point=point,pinned=point in saved,
                                  fixture=fixture,expected=wanted,actual=visible_rows(fixture,got),
                                  diff=compare(wanted,got),rows=len(got)))
    if unavailable:
        skipped.append("boundary")
    ok=diff["ok"] and all(p["diff"]["ok"] for p in probe_results)
    active=confirmed and opts["mode"]!="unconfirmed"
    state=("pass" if ok else "fail") if active else "review"
    return dict(state=state,rule=summary(opts),actual=visible_rows(data,actual),expected=expected,fixture=data,diff=diff,
                probes=probe_results,allMatch=ok,suiteVersion=4,skipped=skipped,
                analysis=dict(terms=terms,truncated=truncated,partial=partial,unavailable=unavailable),
                catchesWrong=True,version=VERSION,sqlite=sqlite3.sqlite_version,db=opts["db"],
                engine="SQLite",scope="承認テスト" if active else "候補の比較",origin=opts["origin"],
                limits={"rowsPerTable":2 if kind=="orders" else 4,"searchSeconds":0.5},
                evaluation="SQLite上での判定",output=case["output"])

def inspect(case,sql):
    if "reason" in case:
        return dict(state="same",message=case["reason"],options=case["options"],
                    question=question(case),target=case["target"])
    r=assess(case,sql)
    suggested=None if case["options"].get("pairs") else query_for(case)
    opts=case["options"]
    r.update(suggested=suggested,options=opts,question=question(case),target=case["target"])
    if opts["kind"]=="orders":
        variants=alternatives(sql,case["tables"])
        r["mutations"]=[]
        for k,s in variants[:20]:
            try:
                tested=[case]+r["probes"]
                changed=any(not compare(t["expected"],execute(case["tables"],t["fixture"],s))["ok"] for t in tested)
                r["mutations"].append({"method":k,"detected":changed})
            except Problem:
                continue
    return r

def question(case):
    o=case["options"]
    if o["kind"]=="orders":
        if "reason" in case:
            return "注文店舗と受取店舗は必ず同じですか？ 別店舗での受け取りができる条件を確認してください。"
        a=case["fixture"]["orders"][0]
        labels=case["tables"]["orders"]["labels"]
        return f"{labels[1]}が{a[1]}店で、{labels[2]}が{a[2]}店の場合、どちらの店舗で決済を照合しますか？"
    return f'予約のちょうど{o["hours"]}時間前にキャンセルすると無料ですか？'

def draft(case,answer="hold"):
    if "reason" in case:
        answer="impossible" if case["options"]["mode"]=="same" else "hold"
    if answer not in ("hold","order","pickup","inclusive","exclusive","impossible","neither"):
        raise Problem("回答の形式が不正です。")
    return {"version":1,"case":case,"answer":answer,"digest":stamp(case)}

def verify(record):
    c=record["case"]
    approval=record.get("approval") or {}
    if ("reason" in c or record["version"]!=1 or c["format"] not in (1,2) or record.get("digest")!=stamp(c)
            or record.get("answer")!=c["options"]["rule"]
            or not all(approval.get(k) for k in ("account","reference","date"))
            or approval.get("digest")!=stamp(c)):
        raise Problem("未回答、または規則・期待値が変更されています。端末で再確認してください。","review")
    if c["known_wrong"]==c["options"]["rule"] and not c["options"].get("pairs"):
        raise Problem("既知の誤りが正解と同じです。")
    if c!=make(c["options"],c["target"],c["tables"]):
        raise Problem("固定した規則から例を再現できません。","review")
    return c

def safe_result(fn, *args, **kw):
    try:
        return fn(*args, **kw)
    except Problem as e:
        return {"state":e.state, "message":str(e)}
    except (KeyError,TypeError,ValueError,IndexError,OverflowError,RecursionError,AttributeError,OSError,EOFError):
        return {"state":"unknown","message":"入力形式または対象ファイルを確認してください。"}
    except KeyboardInterrupt:
        return {"state":"unknown","message":"検証を中断しました。"}

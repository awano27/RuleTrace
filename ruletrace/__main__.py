import argparse
import json
import os
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

from . import Problem, STATES
from .cases import (CHOICES, RULES, assess, check_path, clean, draft, encode, inspect, make, question,
                    read_subject, safe_result, stamp, verify)
from .engine import DEFAULT, ROLES, execute, read_csv, validate_schema, violations
from .meeting import graph, parse
from .server import TARGETS, serve

def load(root,path):
    return json.loads(check_path(root,path,".json").read_text("utf-8-sig"))

def git_view(root,ref,name):
    if not re.fullmatch(r"[A-Za-z0-9][\w./-]{0,120}",ref) or ".." in ref:
        raise Problem("基準コミットを確認してください。")
    try:
        result=subprocess.run(["git","-C",str(root),"show",ref+":./"+name],
                              capture_output=True,timeout=8,check=False)
    except subprocess.TimeoutExpired:
        raise Problem("基準コミットの取得がタイムアウトしました。") from None
    if result.returncode or len(result.stdout)>300000:
        raise Problem("基準コミットからファイルを取得できません。")
    return result.stdout.decode("utf-8-sig").replace("\r\n","\n")

def replay(root,record,base=None):
    c=verify(record)
    sql=read_subject(root,c["target"])
    r=assess(c,sql,True)
    r["approval"]="provisional"
    if base:
        prev=git_view(root,base,c["target"])
        r["before"]=assess(c,prev,True)["state"]
        r["sqlChanged"]=sql!=prev
    return r

def check(root,name,base=None):
    rec=load(root,name)
    r=safe_result(replay,root,rec,base)
    if base:
        try:
            old=json.loads(git_view(root,base,name))
        except (ValueError,Problem):
            old={}
        r["changedFields"]=[key for key in ("options","expected","tables","fixture","probes","boundaries","known_wrong","target")
                            if old.get("case",{}).get(key)!=rec["case"].get(key)]
        if old.get("approval")!=rec.get("approval"):
            r["changedFields"].append("approval")
        if old==rec and r.get("approval"):
            r["approval"]="baseline"
        elif old!=rec and r.get("state")=="pass":
            r.update(state="review",message="保存物の差分をレビューしてください。")
    return r

def confirm(root,args):
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise Problem("承認には対話端末が必要です。","review")
    raw=load(root,args.draft)
    c=raw["case"]
    if "reason" in c:
        raise Problem("差が見つからないため、制約を再確認してください。","review")
    if raw["digest"]!=stamp(c) or c!=make(c["options"],c["target"],c["tables"]):
        raise Problem("下書きが変更されています。比較をやり直してください。","review")
    opts=c["options"]
    print(encode(inspect(c,read_subject(root,c["target"]))))
    keys=RULES[opts["kind"]]
    manual=" / 3 どちらでもない（組を指定）" if opts["kind"]=="orders" else ""
    choice=input(f"1 {CHOICES[keys[0]]} / 2 {CHOICES[keys[1]]}{manual} / その他 保留 > ").strip()
    if opts["mode"]=="unconfirmed":
        raise Problem("未確定です。制約と回答を確認してください。","review")
    if choice in ("1","2"):
        opts.pop("pairs",None)
        opts["rule"]=keys[int(choice)-1]
    elif choice=="3" and manual:
        print("指定した組は基本例だけに適用します。すべての追加例には元の規則を使います。")
        pairs=input("O1 と O2 の順に、各々 1=P1、2=P2、0=対応なし の2桁で指定 > ").strip()
        if not pairs:
            raise Problem("未確定です。","review")
        opts.update(pairs=pairs,origin="human")
    else:
        raise Problem("回答を保留しました。","review")
    c=make(opts,c["target"],c["tables"])
    r=assess(c,read_subject(root,c["target"]),True)
    print(encode(c))
    author=input("承認者のアカウント名 > ").strip()
    ref=input("根拠の管理番号（例 SPEC-12、会議の本文は入力しない） > ").strip()
    if not re.fullmatch(r"[\w.@-]{1,60}",author) or not re.fullmatch(r"[\w.-]{1,60}",ref):
        raise Problem("承認記録の形式を確認してください。","review")
    name=args.out
    if not re.fullmatch(r"[\w./-]+\.rule\.json",name) or ".." in name or not (root/name).resolve().is_relative_to(root):
        raise Problem("出力先に新しい相対パス *.rule.json を指定してください。")
    if input(f"上記の期待値を {name} に仮承認として保存するには SAVE > ")!="SAVE":
        raise Problem("保存を中止しました。","review")
    rec=draft(c,opts["rule"])
    rec["approval"]={"account":author,"reference":ref,"date":date.today().isoformat(),"digest":stamp(c)}
    rec["run"]="python -m ruletrace check "+name
    with (root/name).open("x",encoding="utf-8",newline="\n") as f:
        f.write(encode(rec))
    return r

def csv_report(root,args,schema,opts):
    if not (args.orders_csv and args.payments_csv and opts["kind"]=="orders"):
        raise Problem("注文・決済の両方のCSVを指定してください。")
    validate_schema(schema)
    tbls={role:read_csv(schema,role,Path(file),args.encoding,"\t" if args.tsv else ",")
          for role,file in zip(ROLES,[args.orders_csv,args.payments_csv])}
    from .cases import query_for
    from collections import Counter
    case=make(opts,args.sql,schema,{x for rows in tbls.values() for row in rows for x in row})
    a,b=[Counter(map(tuple,execute(schema,tbls,s))) for s in (read_subject(root,args.sql),query_for(case))]
    return {"state":"review","violations":violations(schema,tbls),"onlyCurrent":sum((a-b).values()),
            "onlyCandidate":sum((b-a).values())}

def dispatch(root,a):
    if a.cmd=="custom":
        from .custom import report
        return report(load(root,a.file),read_subject(root,a.sql))
    if a.cmd=="notes":
        return parse(Path(a.file).read_text("utf-8-sig"),a.source)
    if a.cmd=="graph":
        return graph(a.user,a.meeting)
    if a.cmd=="approve":
        return confirm(root,a)
    if a.cmd=="check":
        return check(root,a.file,a.base)
    schema=load(root,a.schema) if a.schema else DEFAULT
    validate_schema(schema)
    if a.cmd=="serve":
        if not a.sql and not all((root/p).is_file() for p in TARGETS.values()):
            root=Path(__file__).resolve().parents[1]
        paths={a.kind:a.sql} if a.sql else TARGETS
        for path in paths.values():
            read_subject(root,path)
        try:
            serve(root,a.port,paths,schema,not a.no_browser)
        except OSError as e:
            if not a.no_browser and (e.errno in (48,98,10048) or getattr(e,"winerror",0) in (10048,10013)):
                print("ポートは使用中です。別のポートで開きます。保存済みの条件は元のポートで参照できます。")
                serve(root,0,paths,schema,True)
            else:
                raise Problem("起動できません。別のポートを --port で指定してください。") from None
        return
    opts=clean(vars(a))
    if a.orders_csv or a.payments_csv:
        return csv_report(root,a,schema,opts)
    case=make(opts,a.sql,schema)
    info=inspect(case,read_subject(root,a.sql))
    if a.out:
        failed=[p["point"] for p in info.get("probes",[]) if "point" in p and not p["diff"]["ok"]]
        if failed:
            case=make(dict(opts,points=failed),a.sql,schema)
            info["savedPoints"]=failed
        if not re.fullmatch(r"[\w./-]+\.draft\.json",a.out) or ".." in a.out or not (root/a.out).resolve().is_relative_to(root):
            raise Problem("新しい *.draft.json の相対パスを指定してください。")
        with (root/a.out).open("x",encoding="utf-8",newline="\n") as f:
            f.write(encode(draft(case)))
    return info

def main():
    if hasattr(sys.stdout,"reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p=argparse.ArgumentParser(prog="ruletrace")
    p.add_argument("--root",type=Path,default=Path.cwd())
    sub=p.add_subparsers(dest="cmd",required=True)
    for cmd in ["serve","compare"]:
        a=sub.add_parser(cmd)
        a.add_argument("--kind",choices=RULES,default="orders")
        a.add_argument("--sql",required=cmd=="compare")
        a.add_argument("--schema")
        if cmd=="serve":
            a.add_argument("--port",type=int,default=8765)
            a.add_argument("--no-browser",action="store_true")
        else:
            a.add_argument("--rule")
            a.add_argument("--pairs",help="架空例のO1、O2の順にP1=1、P2=2、なし=0の2桁")
            a.add_argument("--mode",default="any")
            a.add_argument("--origin",default="machine")
            a.add_argument("--source",default="manual")
            a.add_argument("--cardinality",default="1:1")
            a.add_argument("--hours",type=int,default=24)
            a.add_argument("--fee",type=int,default=50)
            a.add_argument("--db",default="SQLite")
            a.add_argument("--out")
            a.add_argument("--orders-csv")
            a.add_argument("--payments-csv")
            a.add_argument("--tsv",action="store_true")
            a.add_argument("--encoding",default="utf-8-sig")
    d=sub.add_parser("approve")
    d.add_argument("draft")
    d.add_argument("--out",required=True)
    c=sub.add_parser("check")
    c.add_argument("file")
    c.add_argument("--base")
    u=sub.add_parser("custom")
    u.add_argument("file")
    u.add_argument("--sql",required=True)
    n=sub.add_parser("notes")
    n.add_argument("file")
    n.add_argument("--source",default="manual")
    g=sub.add_parser("graph")
    g.add_argument("user")
    g.add_argument("meeting")
    sub.add_parser("mcp")
    a=p.parse_args()
    root=a.root.resolve()
    if a.cmd=="mcp":
        from .copilot import start
        start(root)
        return 0
    if a.cmd=="compare" and not a.rule:
        a.rule=RULES[a.kind][0]
    r=safe_result(dispatch,root,a)
    if r is not None:
        print(encode(r))
        return STATES[r["state"]]
    return 0

if __name__=="__main__":
    raise SystemExit(main())

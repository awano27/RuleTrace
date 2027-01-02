"""Fictional fixtures only. Run from the project folder with unittest discovery."""
import contextlib
import http.client
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import patch

from ruletrace import Problem, STATES
from ruletrace.cases import (make, query_for, inspect, draft, encode, assess, verify, clean,
                             stamp, summary, safe_result, read_subject)
from ruletrace.engine import (execute, compare, DEFAULT, validate_schema, read_csv, violations,
                              alternatives)
from ruletrace.meeting import parse, graph
from ruletrace.__main__ import confirm, check, replay
from ruletrace.server import build
ROOT=Path(__file__).resolve().parents[1]
SAMPLES=ROOT/"ruletrace"/"samples"
WRONG=(SAMPLES/"orders.sql").read_text("utf-8").strip().rstrip(";")
RIGHT=WRONG.replace("o.pickup_store","o.order_store")
RULE=json.loads((ROOT/"examples"/"order.rule.json").read_text("utf-8"))
CANARY="SECRET_NOT_FOR_OUTPUT_115"

class MeetingTests(unittest.TestCase):
    def test_payment_status_is_not_a_matching_rule(self):
        for line in ["未決済の注文には注文店舗と注文番号を表示する",
                     "未決済の注文には注文店舗を表示する", "決済は注文店舗と注文番号で照合するか調整中",
                     "予約の48時間前まで無料、以降25%。調整中",
                     "Match payments by order store and order number. This has not been approved."]:
            with self.subTest(line=line):
                self.assertEqual(parse(line)["suggestions"], [])
        self.assertEqual(parse("決済は注文店舗と注文番号で照合する。")["suggestions"][0]["kind"], "orders")

    def test_qualifiers_are_not_silently_dropped(self):
        for note in [
            "決済の照合には受取店舗を使わない。",
            "決済の照合に受取店舗は不使用。",
            "決済を受取店舗と注文番号で照合する案は却下。",
            "予約の24時間前まで無料、以降50%。\n当日は全額請求。",
            "決済は注文店舗で照合。\n法人のみ受取店舗で照合。",
            "決済は注文店舗だけで照合する。注文番号は使わない。",
            "決済は注文店舗で照合。\n注文番号を使用しません。",
            "決済は受取店舗を使わずに注文店舗で照合。",
            "予約の24時間前まで無料、以降50%。ただし特別会員は常に無料。",
            "予約の24時間前まで無料、以降50%。\nただし特別会員は常に無料。",
            "予約の24時間前まで無料、以降50%。\n法人会員は常に無料。",
            "予約の24時間前まで無料、以降50%。\n当日は100%。",
            "予約の24時間前まで無料、12時間前まで50%、以降100%。",
        ]:
            with self.subTest(note=note):
                result=parse(note+" "+CANARY)
                self.assertEqual(result["suggestions"],[])
                self.assertGreater(result["held"],0)
                self.assertNotIn(CANARY,encode(result))
        kept=parse("決済は注文店舗で照合。\n予約の24時間前まで無料、以降50%。\nただし会員は無料。")
        self.assertEqual([x["rule"] for x in kept["suggestions"]],["order"])
        self.assertFalse(parse("却下事項\n決済は受取店舗で照合。")["suggestions"])
        self.assertFalse(parse("決済は注文店舗で照合。\n上記の案は却下。")["suggestions"])
        self.assertEqual([x["rule"] for x in parse("決済は注文店舗で照合。\n受取店舗での照合案は却下。")["suggestions"]],["order"])

    def test_import_retains_review_flags(self):
        record={"suggestions":[{"kind":"orders","rule":"order","conflict":True}],"pending":4,"held":2}
        result=parse(encode(record))
        self.assertTrue(result["suggestions"][0]["conflict"])
        self.assertEqual((result["pending"],result["held"]),(4,2))
        for invalid in (True,-1,"2"):
            self.assertEqual(safe_result(parse,encode(dict(record,held=invalid)))["state"],"unknown")

    def test_source_and_pending(self):
        result=parse((SAMPLES/"meeting.txt").read_text("utf-8")+CANARY,"workiq")
        self.assertEqual([x["rule"] for x in result["suggestions"]],["order","inclusive"])
        self.assertEqual(result["state"],"review")
        self.assertNotIn(CANARY,encode(result))
        self.assertFalse(parse("未決事項\n決済は受取店舗で照合。")["suggestions"])
        self.assertFalse(parse("決済は受取店舗で照合しない。")["suggestions"])
        self.assertEqual(parse("[決定事項] **24時間前まで無料**、以降50%のキャンセル料")["suggestions"][0]["rule"],"inclusive")
        self.assertEqual(safe_result(parse,'{bad')["state"],"unknown")

    def test_boundaries_round_trip_and_conflict(self):
        rules=["inclusive","exclusive"]
        notes=[]
        for option in rules:
            c=make({"kind":"cancel","rule":option},"q.sql")
            notes.append(summary(c["options"]))
            self.assertEqual(parse(notes[-1])["suggestions"][0]["rule"],option)
            self.assertEqual([x[1] for x in c["fixture"]["bookings"]],[1441,1440,1439,0])
            self.assertEqual([r[1] for r in c["expected"]],[0,0 if option=="inclusive" else 50,50,50])
            self.assertEqual(assess(c,query_for(c),True)["state"],"pass")
            self.assertEqual(assess(c,query_for(c,c["known_wrong"]),True)["state"],"fail")
        items=parse("\n".join(notes))["suggestions"]
        self.assertEqual(len(items),2)
        self.assertTrue(all(item["conflict"] for item in items))
        self.assertFalse(parse("キャンセル料 24時間前 50%")["suggestions"])

    def test_graph_requests_and_permissions(self):
        requests=[]
        def fake(url):
            requests.append(url)
            if len(requests)==1:
                return {"value":[{"id":"a/b"}]}
            return {"meetingNotes":[{"subpoints":[{"text":"決済は注文店舗で照合する。"}]}],
                    "actionItems":[{"text":"決済は受取店舗で照合する。"}],"attendees":[CANARY]}
        out=graph("id@test","x/1",fake)
        self.assertEqual([i["rule"] for i in out["suggestions"]],["order"])
        self.assertEqual(out["suggestions"][0]["source"],"graph")
        self.assertTrue(requests[1].endswith("id%40test/onlineMeetings/x%2F1/aiInsights/a%2Fb"))
        self.assertNotIn(CANARY,encode(out))
        for value in [{"value":[]},{"value":[{}],"@odata.nextLink":"bad"},{"value":[{"id":".."}]}]:
            with self.assertRaises(Problem):
                graph("u","m",lambda url:value)
        with patch("ruletrace.meeting.os.getenv",return_value=None):
            self.assertEqual(safe_result(graph,"u","m")["state"],"unknown")

class EngineTests(unittest.TestCase):
    def setUp(self):
        self.c=make({},"q.sql")
        self.f=self.c["fixture"]

    def test_ten_reference_cases(self):
        normal=deepcopy(self.f)
        for r in normal["orders"]: r[2]=r[1]
        reverse={**self.f,"payments":self.f["payments"][::-1]}
        nostore=RIGHT.split("ON ")[0]+"ON p.ref_no = o.order_no"
        drop=RIGHT+" WHERE o.order_id <> 'O2'"
        shift=RIGHT.replace("p.amount","CASE o.order_id WHEN 'O1' THEN p.amount-1000 ELSE p.amount+1000 END")
        dup=RIGHT+" UNION ALL "+RIGHT+" WHERE o.order_id = 'O1'"
        for i,(rows,sql,count,total,error) in enumerate([
              (normal,WRONG,2,8000,None),(normal,RIGHT,2,8000,None),
              (self.f,WRONG,2,8000,"missing"),(self.f,RIGHT,2,8000,None),
              (self.f,WRONG,2,8000,"extra"),(reverse,RIGHT,2,8000,None),
              (self.f,nostore,4,16000,"duplicates"),(self.f,drop,1,4000,"missing"),
              (self.f,shift,2,8000,"amount"),(self.f,dup,3,12000,"duplicates")],1):
            with self.subTest(example=i):
                actual=execute(DEFAULT,rows,sql)
                self.assertEqual((len(actual),sum(x[-1] for x in actual)),(count,total))
                diff=compare([["O1","P1",4000],["O2","P2",4000]],actual)
                self.assertEqual(diff["ok"],error is None)
                if error: self.assertGreater(diff[error],0)

    def test_order_number_also_required(self):
        store_only=RIGHT.split(" AND ")[0]
        r=assess(self.c,store_only,True)
        self.assertTrue(r["diff"]["ok"])
        self.assertFalse(r["allMatch"])
        self.assertEqual(r["probes"][0]["rows"],4)
        self.assertEqual(r["state"],"fail")
        self.assertEqual(assess(self.c,RIGHT,True)["state"],"pass")
        self.assertEqual(inspect(self.c,RIGHT)["state"],"review")
        self.assertIn("replace",{k for k,s in alternatives(WRONG,DEFAULT) if "o.order_store" in s})
        self.assertTrue(all(m["detected"] for m in inspect(self.c,RIGHT)["mutations"]))

    def test_new_runtime_cases_and_saved_format(self):
        for mode in ("any","different"):
            for rule in ("order","pickup"):
                c=make({"rule":rule,"mode":mode},"q.sql")
                before=encode(c)
                sql=query_for(c)
                result=assess(c,sql,True)
                self.assertEqual(result["state"],"pass")
                self.assertEqual(result["probes"],assess(c,sql,True)["probes"])
                self.assertEqual(encode(c),before)
                self.assertEqual([p["key"] for p in result["probes"]],["number","amount","alternate","small","lower","upper"])
                for p in result["probes"]:
                    self.assertFalse(any(violations(c["tables"],p["fixture"])))
                    if mode=="different":
                        self.assertTrue(all(o[1]!=o[2] for o in p["fixture"]["orders"]))
                fixed=assess(c,(RIGHT if rule=="order" else WRONG).replace("p.amount","4000"),True)
                self.assertEqual(fixed["state"],"fail")
                self.assertTrue(fixed["diff"]["ok"] and fixed["probes"][0]["diff"]["ok"])
                amount=fixed["probes"][1]
                self.assertEqual([r[-1] for r in amount["expected"]],[3200,4800])
                self.assertEqual(amount["diff"]["amount"],2)
                wrong_source=(RIGHT if rule=="order" else WRONG).replace("p.amount","o.order_amount")
                self.assertEqual(assess(c,wrong_source,True)["state"],"fail")
        c=make({"kind":"cancel","rule":"inclusive"},"q.sql")
        limited="SELECT booking_id, CASE WHEN minutes_left=1440 OR minutes_left=1441 THEN 0 ELSE 50 END FROM bookings"
        result=assess(c,limited,True)
        self.assertTrue(result["diff"]["ok"])
        self.assertEqual(result["state"],"fail")
        self.assertEqual(result["probes"][0]["key"],"time")

    def test_amount_ranges(self):
        for clause in ["p.amount >= 1000","p.amount > 1000","p.amount < 1000000","o.order_amount <> 1001"]:
            result=assess(self.c,RIGHT+" WHERE "+clause,True)
            self.assertEqual(result["state"],"fail")
            self.assertTrue(result["diff"]["ok"])
        self.assertTrue(assess(self.c,RIGHT+" WHERE p.amount >= 0",True)["allMatch"])
        schema=deepcopy(DEFAULT)
        for role,field in [("orders","order_amount"),("payments","amount")]:
            schema["constraints"].append(dict(table=role,cols=[field],kind="range",min=4000,max=4000,confirmed=True,source="human"))
            result=assess(make({},"q.sql",schema),RIGHT+" WHERE p.amount >= 1000",True)
            self.assertEqual("small" in result["skipped"],role=="payments")
            self.assertEqual(result["state"],"pass" if role=="payments" else "fail")

    def test_sql_boundaries_detect_real_failures_only(self):
        for rule,sql in [("order",RIGHT),("pickup",WRONG)]:
            c=make({"rule":rule},"x.sql")
            for expr,missing in [("p.amount <> 1739",[1739]),("p.amount >= 1739",[1738]),
                                 ("1739 < p.amount",[1738,1739]),("o.order_amount != 1739",[1739]),
                                 ("p.amount >= 5000",[4999]),("p.amount < 3000",[3000,3001])]:
                r=assess(c,sql+" WHERE "+expr,True)
                pts=[p for p in r["probes"] if "point" in p]
                limit=int(re.search(r"\d+",expr)[0])
                self.assertEqual([p["point"]["value"] for p in pts],[limit-1,limit,limit+1])
                self.assertTrue(all(len(p["expected"])==1 for p in pts))
                self.assertEqual([p["point"]["value"] for p in pts if not p["diff"]["ok"]],missing)
                if expr.endswith("<> 1739"):
                    self.assertTrue(r["diff"]["ok"] and all(p["diff"]["ok"] for p in r["probes"] if "point" not in p))
                self.assertEqual(r["state"],"fail")
            r=assess(c,sql+" WHERE p.amount >= 0",True)
            self.assertTrue(r["allMatch"])
            self.assertEqual([p["point"]["value"] for p in r["probes"] if "point" in p],[0,1])
            self.assertEqual(assess(c,sql+" WHERE p.amount > 13.75")["analysis"]["terms"],[])
            decimal=assess(c,sql+" WHERE p.amount=123.45",True)
            self.assertEqual(decimal["analysis"]["terms"],[])
            self.assertEqual(decimal["state"],"fail")
            limited=assess(c,sql+" WHERE "+" AND ".join(f"p.amount > {n}" for n in range(10,80,10)))
            self.assertTrue(limited["analysis"]["truncated"])
            self.assertEqual(len(limited["analysis"]["terms"]),4)
        c=make(dict(kind="cancel",rule="inclusive"),"c.sql")
        q="SELECT booking_id, CASE WHEN minutes_left=2173 THEN 50 WHEN minutes_left >= 1440 THEN 0 ELSE 50 END FROM bookings"
        r=assess(c,q,True)
        self.assertEqual(r["state"],"fail")
        self.assertEqual([p["point"] for p in r["probes"] if not p["diff"]["ok"]],[{"field":"minutes","value":2173}])

    def test_boundary_constraints_and_input_validation(self):
        schema=deepcopy(DEFAULT)
        schema["constraints"].append(dict(table="payments",kind="range",cols=["amount"],min=2000,max=9999,confirmed=True,source="human"))
        c=make({},"q.sql",schema)
        r=assess(c,RIGHT+" WHERE p.amount <> 1739",True)
        self.assertEqual(len(r["analysis"]["unavailable"]),3)
        self.assertIn("boundary",r["skipped"])
        self.assertTrue(all(not any(violations(schema,p["fixture"])) for p in r["probes"]))
        pt={"field":"payment","value":1739}
        with self.assertRaises(Problem):make(dict(points=[pt]),"q.sql",schema)
        for bad in [[],[pt,pt],[dict(pt,value=True)],[dict(pt,value=-1)],[dict(pt,value=10**13)],
                    [dict(pt,field="minutes")],[dict(pt,expected=[])],[dict(pt,value=n) for n in range(25)]]:
            with self.assertRaises(Problem):make(dict(points=bad),"q.sql")

    def test_constraints_and_hold(self):
        schema=deepcopy(DEFAULT)
        def constraint(kind,cols,**kw):
            schema["constraints"].append(dict(kind=kind,cols=cols,table="orders",source="human",confirmed=True,**kw))
        constraint("required",["order_no"])
        constraint("different",["order_store","pickup_store"])
        constraint("range",["order_amount"],min=300,max=500)
        constraint("reference",["order_store","order_no"],to="payments",keys=["pay_store","ref_no"])
        for rule in ["order","pickup"]:
            c=make({"rule":rule},"q.sql",schema)
            for t in [c]+c["probes"]:
                self.assertFalse(any(violations(schema,t["fixture"])))
            result=assess(c,query_for(c),True)
            self.assertEqual(result["state"],"pass")
            for p in result["probes"]:
                self.assertFalse(any(violations(schema,p["fixture"])))
            varied=next(p for p in result["probes"] if p["key"]=="amount")
            self.assertEqual(len({r[-1] for r in varied["expected"]}),2)
        locked=deepcopy(schema)
        locked["constraints"][-2]["max"]=300
        c=make({},"q.sql",locked)
        self.assertNotIn("amount",assess(c,query_for(c),True)["skipped"])
        self.assertEqual(assess(c,RIGHT.replace("p.amount","300"),True)["state"],"fail")
        locked["constraints"].append(dict(kind="range",table="payments",cols=["amount"],min=300,max=300,
                                          source="human",confirmed=True))
        c=make({},"q.sql",locked)
        self.assertIn("amount",assess(c,query_for(c),True)["skipped"])
        linked=deepcopy(DEFAULT)
        linked["constraints"].append(dict(kind="reference",table="orders",cols=["order_amount"],to="payments",
                                          keys=["amount"],source="human",confirmed=True))
        c=make({},"q.sql",linked)
        probe=next(p for p in assess(c,RIGHT,True)["probes"] if p["key"]=="amount")
        self.assertFalse(any(violations(linked,probe["fixture"])))
        constraint("equal",["order_store","pickup_store"])
        self.assertEqual(inspect(make({},"q.sql",schema),RIGHT)["state"],"same")
        schema["constraints"][-1].update(confirmed=False,source="copilot")
        self.assertIn("fixture",make({},"q.sql",schema))
        z=make({"mode":"same"},"q.sql")
        self.assertEqual(draft(z)["answer"],"impossible")
        self.assertEqual(safe_result(verify,draft(z))["state"],"review")
        self.assertEqual(assess(make({"mode":"unconfirmed"},"q.sql"),RIGHT,True)["state"],"review")
        self.assertEqual(safe_result(make,{"cardinality":"1:N"},"q.sql")["state"],"review")
        self.f["orders"][0][0]="O2"
        self.assertEqual(safe_result(assess,self.c,RIGHT,True)["state"],"review")

    def test_manual_pairs_and_known_bad(self):
        c=make({"pairs":"10"},"q.sql")
        self.assertEqual(c["expected"],[["O1","P1",4000]])
        self.assertEqual(assess(c,RIGHT,True)["state"],"fail")
        self.assertIsNone(inspect(c,RIGHT)["suggested"])
        with self.assertRaises(Problem): clean({"pairs":"11"})
        self.c["known_wrong"]="order"
        self.assertEqual(safe_result(assess,self.c,RIGHT,True)["state"],"unknown")

    def test_sql_limits_privacy_and_types(self):
        for sql in ["delete from orders","attach 'x' as q","PRAGMA database_list","select load_extension(1)",
                    RIGHT+"; DROP TABLE orders",RIGHT.replace("p.amount","random()"),
                    RIGHT.replace("o.order_id","'"+CANARY+"'"),RIGHT+" LIMIT 2"]:
            r=safe_result(inspect,self.c,sql)
            self.assertEqual(r["state"],"unknown")
            self.assertNotIn(CANARY,encode(r))
        self.assertEqual(safe_result(execute,DEFAULT,self.f,RIGHT,timeout=0)["state"],"unknown")
        self.assertEqual(safe_result(execute,DEFAULT,self.f,RIGHT.replace("o.order_no","o.order_amount"))["state"],"review")
        with self.assertRaises(Problem): validate_schema({**DEFAULT,CANARY:1})
        for name in ["../q.sql","/q.sql","C:/q.sql","no-file.sql","LICENSE"]:
            with self.assertRaises(Problem): read_subject(ROOT,name)
        def cancel(): raise KeyboardInterrupt()
        self.assertEqual(safe_result(cancel)["state"],"unknown")

    def test_csv_keys_and_empty(self):
        with tempfile.TemporaryDirectory() as folder:
            tbl={}
            for role,rows in self.c["probes"][0]["fixture"].items():
                p=Path(folder)/role
                p.write_text(",".join(DEFAULT[role]["columns"])+"\n"+"\n".join(",".join(map(str,r)) for r in rows),"utf-8")
                tbl[role]=read_csv(DEFAULT,role,p)
            self.assertEqual([r[3] for r in tbl["orders"]],["00123","123"])
            self.assertEqual(len(execute(DEFAULT,tbl,RIGHT)),2)
            for blank,n in [("null",1),("empty",2)]:
                schema=deepcopy(DEFAULT)
                for role in tbl:
                    schema[role]["blank"]=blank
                    p=Path(folder)/role
                    p.write_text(p.read_text("utf-8").replace("00123",""),"utf-8")
                    tbl[role]=read_csv(schema,role,p)
                self.assertEqual(len(execute(schema,tbl,RIGHT)),n)
            p.write_text(p.read_text("utf-8").replace("4000","4.5"),"utf-8")
            with self.assertRaises(Problem): read_csv(schema,role,p)
        avoid={v for rows in self.f.values() for row in rows for v in row}
        other=make({},"q.sql",avoid=avoid)
        self.assertFalse(any(v in avoid for rows in other["fixture"].values() for row in rows for v in row))

class WorkflowTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.sql=self.root/"examples"/"fixed.sql"
        self.sql.parent.mkdir()
        self.sql.write_text(RIGHT,"utf-8")
        self.path=self.root/"q.rule.json"
        self.path.write_text(encode(RULE),"utf-8")

    def test_draft_and_terminal_confirmation(self):
        c=RULE["case"]
        a=SimpleNamespace(draft="q.draft.json",out="verified.rule.json")
        (self.root/a.draft).write_text(encode(draft(c)),"utf-8")
        with patch.object(sys.stdin,"isatty",return_value=False):
            self.assertEqual(safe_result(confirm,self.root,a)["state"],"review")
        self.assertFalse((self.root/a.out).exists())
        with contextlib.redirect_stdout(io.StringIO()),patch.object(sys.stdin,"isatty",return_value=True), \
              patch.object(sys.stdout,"isatty",return_value=True),patch("builtins.input",side_effect=["1","fixture","DEMO","SAVE"]):
            self.assertEqual(confirm(self.root,a)["state"],"pass")
        self.assertEqual(check(self.root,a.out)["state"],"pass")
        self.assertNotIn(RIGHT,(self.root/a.out).read_text("utf-8"))
        self.assertNotIn(b"\r",(self.root/a.out).read_bytes())

    def test_reloads_sql_and_detects_changes(self):
        self.assertEqual(check(self.root,self.path.name)["state"],"pass")
        self.sql.write_text(WRONG,"utf-8")
        self.assertEqual(check(self.root,self.path.name)["state"],"fail")
        self.sql.write_text("BAD","utf-8")
        self.assertEqual(check(self.root,self.path.name)["state"],"unknown")
        bad=deepcopy(RULE)
        bad["case"]["expected"][0][1]="P2"
        self.assertEqual(safe_result(replay,self.root,bad)["state"],"review")
        self.assertEqual(encode(draft(RULE["case"])),encode(draft(make({"source":"sample"},"examples/fixed.sql"))))

    def test_boundary_draft_approval_and_replay(self):
        broken=RIGHT+" WHERE p.amount <> 1739"
        self.sql.write_text(broken,"utf-8")
        a=SimpleNamespace(draft="boundary.draft.json",out="saved.rule.json")
        r=subprocess.run([sys.executable,"-B","-m","ruletrace","--root",str(self.root),"compare",
                          "--sql","examples/fixed.sql","--out",a.draft],cwd=ROOT,capture_output=True)
        self.assertEqual(r.returncode,2,r.stderr)
        record=json.loads((self.root/a.draft).read_text("utf-8"))
        self.assertEqual(record["case"]["options"]["points"],[dict(field="payment",value=1739)])
        self.assertNotIn("WHERE",encode(record))
        self.sql.write_text(RIGHT,"utf-8")
        with contextlib.redirect_stdout(io.StringIO()),patch.object(sys.stdin,"isatty",return_value=True), \
              patch.object(sys.stdout,"isatty",return_value=True),patch("builtins.input",side_effect=["1","fixture","DEMO","SAVE"]):
            self.assertEqual(confirm(self.root,a)["state"],"pass")
        corrected=check(self.root,a.out)
        self.assertTrue(corrected["probes"][-1]["pinned"])
        self.assertEqual(corrected["state"],"pass")
        self.sql.write_text(broken,"utf-8")
        self.assertEqual(check(self.root,a.out)["state"],"fail")
        bad=json.loads((self.root/a.out).read_text("utf-8"))
        bad["case"]["boundaries"][0]["expected"]=[]
        bad["digest"]=bad["approval"]["digest"]=stamp(bad["case"])
        self.assertEqual(safe_result(verify,bad)["state"],"review")

    @unittest.skipUnless(shutil.which("git"),"git required")
    def test_git_baseline(self):
        def git(*args):
            result=subprocess.run(["git",*args],cwd=self.root,capture_output=True)
            self.assertEqual(result.returncode,0,result.stderr.decode("utf-8","replace"))
            return result.stdout.decode().strip()
        git("init","-q")
        self.sql.write_text(WRONG,"utf-8")
        git("add","examples/fixed.sql","q.rule.json")
        base=git("write-tree")
        self.sql.write_text(RIGHT,"utf-8")
        result=check(self.root,self.path.name,base)
        self.assertEqual((result["before"],result["state"],result["approval"]),("fail","pass","baseline"))
        edited=deepcopy(RULE)
        edited["approval"]["reference"]="CHANGED"
        self.path.write_text(encode(edited),"utf-8")
        r=check(self.root,self.path.name,base)
        self.assertEqual(r["state"],"review")
        self.assertIn("approval",r["changedFields"])

    def test_cli_exit_codes_and_csv_separation(self):
        def cli(want,*args):
            p=subprocess.run([sys.executable,"-B","-m","ruletrace","--root",str(self.root),*args],
                             cwd=ROOT,capture_output=True,stdin=subprocess.DEVNULL)
            self.assertEqual(p.returncode,STATES[want],p.stderr)
            self.assertNotIn(CANARY.encode(),p.stdout+p.stderr)
            self.assertEqual(json.loads(p.stdout)["state"],want)
            return json.loads(p.stdout)
        args=["compare","--sql","examples/fixed.sql"]
        cli("review",*args)
        cli("same",*args,"--mode","same","--out","hold.draft.json")
        cli("review","check","hold.draft.json")
        cli("unknown","compare","--sql","missing.sql")
        cli("pass","check",self.path.name)
        self.sql.write_text(WRONG,"utf-8")
        cli("fail","check",self.path.name)
        files=[]
        for role,rows in RULE["case"]["fixture"].items():
            p=self.root/(role+".csv")
            p.write_text(",".join(DEFAULT[role]["columns"])+"\n"+"\n".join(",".join(map(str,r)) for r in rows).replace("O1",CANARY),"utf-8")
            files.extend(["--"+role+"-csv",str(p)])
        before={p:p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        r=cli("review",*args,*files)
        self.assertEqual((r["onlyCurrent"],r["onlyCandidate"]),(2,2))
        self.assertEqual(before,{p:p.read_bytes() for p in self.root.rglob("*") if p.is_file()})

    def test_local_http_guard(self):
        with build(ROOT) as app:
            with self.assertRaises(OSError):
                with build(ROOT,app.server_port):
                    pass
            threading.Thread(target=app.serve_forever,daemon=True).start()
            try:
                def request(path,headers=None):
                    conn=http.client.HTTPConnection(app.address,timeout=3)
                    try:
                        conn.request("POST" if headers else "GET",path,"{}" if headers else None,headers or {})
                        r=conn.getresponse()
                        return r.status,r.read()
                    finally: conn.close()
                status,html=request("/")
                self.assertEqual(status,200)
                token=re.search(rb'name="token" content="([^"]+)"',html)[1].decode()
                request_headers={"Origin":"http://"+app.address,"Content-Type":"application/json","X-Ruletrace":token}
                for invalid in [{"Origin":"https://untrusted.invalid"},{"Host":"elsewhere"},{"X-Ruletrace":"bad"}]:
                    self.assertEqual(request("/api/config",{**request_headers,**invalid})[0],403)
                self.assertEqual(request("/api/config",request_headers)[0],200)
                self.assertEqual(request("/../examples/fixed.sql")[0],404)
                self.assertEqual(json.loads(request("/api/approve",request_headers)[1])["state"],"unknown")
            finally: app.shutdown()

if __name__=="__main__":
    unittest.main()

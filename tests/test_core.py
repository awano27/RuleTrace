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
            self.assertEqual(assess(c,query_for(c),True)["state"],"pass")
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

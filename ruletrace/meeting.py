"""Prepare narrow, non-verbatim suggestions from a meeting, never approvals."""
import json
import os
import re
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

from . import Problem

LIMIT = 250_000
ORIGINS = ("manual", "workiq", "graph", "sample")
PATTERNS = {key: re.compile(value, re.I) for key, value in json.loads(
    (Path(__file__).parent/"samples"/"meeting-patterns.json").read_text("utf-8")).items()}

def _text(obj, depth=0):
    if depth > 12:
        raise Problem("会議データの階層が深すぎます。")
    if isinstance(obj, str):
        yield obj
    if isinstance(obj, list):
        for item in obj:
            yield from _text(item, depth+1)
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in {"value", "meetingNotes", "subpoints", "subPoints", "text", "title",
                     "description", "content", "summary", "decisions", "notes", "points",
                     "body", "決定事項", "decision", "items"}:
                yield from _text(v, depth+1)
            elif k=="actionItems" and v:
                # Action items are work to do. They do not settle a rule.
                yield "要確認"

def parse(text, source="manual"):
    if not isinstance(text, str) or not text.strip() or len(text)>LIMIT or source not in ORIGINS:
        raise Problem("要約を1〜250,000文字で入力してください。")
    results, pending, held, uncertain = [], 0, 0, False
    conflicts=set()
    structured=False
    if re.match(r'^\s*(?:\{|\[\s*[\[\{\"\]])',text):
        structured=True
        try:
            obj = json.loads(text)
        except (ValueError, RecursionError):
            raise Problem("JSONを読み取れません。要約のテキストでも取り込めます。") from None
        if isinstance(obj,dict) and isinstance(obj.get("suggestions"),list):
            pending,held=obj.get("pending",0),obj.get("held",0)
            if any(type(n)!=int or not 0<=n<=LIMIT for n in (pending,held)):
                raise Problem("保留件数を確認してください。")
            pending=max(pending,held)
            for item in obj["suggestions"]:
                if not isinstance(item,dict):
                    raise Problem("候補の形式を確認してください。")
                kind,rule=item.get("kind"),item.get("rule")
                candidate=dict(kind=kind,rule=rule)
                if kind=="cancel" and rule in ("inclusive","exclusive"):
                    h,f=item.get("hours"),item.get("fee")
                    if not (type(h)==int and type(f)==int and 1<=h<=720 and 1<=f<=100):
                        raise Problem("キャンセル期限と料率を確認してください。")
                    candidate.update(hours=h,fee=f)
                elif kind!="orders" or rule not in ("order","pickup"):
                    raise Problem("検証の種類と条件を確認してください。")
                if item.get("conflict") is True:
                    conflicts.add(kind)
                results.append(candidate)
            text=""
        else:
            text = "\n".join(_text(obj))
    text = unicodedata.normalize("NFKC", text)
    previous=None
    for i, line in enumerate(text.splitlines(),1):
        line = re.sub(r"[*`]", "", line).strip().lstrip("-•# [【").strip()
        if not line:
            continue
        if re.match(r"^[#*\s]*(決定事項|決定済み|確定|合意事項|Decision)",line,re.I):
            uncertain = False
            previous=None
        if re.match(r"^[#*\s]*(保留事項|未決事項|検討事項|課題|TODO|Action Items|アクションアイテム)",line,re.I):
            uncertain = True
        if PATTERNS["rejectedHeading"].match(line):
            uncertain=True
            held+=1
        if uncertain:
            pending+=1
            previous=None
            continue
        order=PATTERNS["order"].search(line)
        cancel=PATTERNS["cancel"].search(line)
        compact=re.sub(r"\s","",line)
        h=PATTERNS["deadline"].search(compact)
        fee=PATTERNS["fee"].search(line)
        unsupported=cancel and (not h or not fee or compact.count("時間前")!=1 or line.count("%")!=1
                                or not 1<=int(h[1])<=720 or not 1<=int(fee[1])<=100)
        order_detail=order or PATTERNS["orderDetail"].search(line)
        cancel_detail=cancel or PATTERNS["cancelDetail"].search(line)
        if PATTERNS["rejected"].search(line):
            if previous and (not order_detail and not cancel_detail or re.search("上記|前述|直前|この案",line)):
                results=[r for r in results if r.get("line")!=previous]
                pending+=1
                held+=1
            previous=None
            pending+=1
            held+=1
            continue
        if (PATTERNS["qualifier"].search(line) or PATTERNS["exception"].search(line)
                or unsupported or ("%" in line and not cancel)):
            related=previous and ((results[-1]["kind"]=="orders" and order_detail) or
                                   (results[-1]["kind"]=="cancel" and cancel_detail))
            if previous and (related or (not order_detail and not cancel_detail and PATTERNS["continuation"].search(line))):
                results=[r for r in results if r.get("line")!=previous]
                pending+=1
                held+=1
            previous=None
            held+=1
            pending+=1
            continue
        if PATTERNS["pending"].search(line):
            pending+=1
            previous=None
            continue
        start=len(results)
        if order:
            for key, pat in [("order",r"注文(?:した|時の)?店(?:舗)?|購入店舗|受注店舗|order_store"),
                             ("pickup",r"受(?:け)?取(?:り)?店(?:舗)?|pickup_store")]:
                if re.search(pat,line,re.I):
                    results.append(dict(kind="orders",rule=key,line=i))
        if cancel:
            rule="exclusive" if h[2]=="より前" else "inclusive"
            results.append(dict(kind="cancel",rule=rule,hours=int(h[1]),fee=int(fee[1]),line=i))
        previous=i if len(results)>start else None
    unique = {(r["kind"],r["rule"],r.get("hours"),r.get("fee")):r for r in results}
    result = list(unique.values())
    counts={k:sum(item["kind"]==k for item in result) for k in ("orders","cancel")}
    for item in result:
        item["conflict"] = counts[item["kind"]]>1 or item["kind"] in conflicts
        item["source"] = source
    return {"suggestions":result[:30], "pending":pending, "held":held, "structured":structured, "state":"review"}

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None

def graph(user, meeting, fetch=None):
    """Explicit opt-in only. Do not send credentials through HTTP UI, MCP or argv."""
    if not user or not meeting or any(x in (".","..") or len(x)>1024 for x in [user,meeting]):
        raise Problem("ユーザーIDと会議IDを指定してください。")
    base = "https://graph.microsoft.com/v1.0/copilot/users/{}/onlineMeetings/{}/aiInsights".format(
        urllib.parse.quote(user,safe=""), urllib.parse.quote(meeting,safe=""))
    if fetch is None:
        token = os.getenv("RULETRACE_GRAPH_TOKEN")
        if not token:
            raise Problem("Graph の認証情報がありません。要約貼り付けも利用できます。")
        def fetch(url):
            req = urllib.request.Request(url, headers={"Authorization":"Bearer "+token})
            with urllib.request.build_opener(NoRedirect).open(req, timeout=12) as response:
                return json.loads(response.read(2_000_000))
    try:
        result = fetch(base)
        entries = result["value"]
        if not entries or len(entries)>25 or result.get("@odata.nextLink"):
            raise Problem("取得できる要約がないか、件数上限を超えました。保存済み要約を指定してください。")
        notes = []
        for item in entries:
            key = item["id"]
            if not key or key in (".",".."):
                raise Problem("要約IDが無効です。")
            notes.append(fetch(base+"/"+urllib.parse.quote(key,safe="")))
        return parse(json.dumps(notes,ensure_ascii=False),"graph")
    except Problem:
        raise
    except Exception:
        raise Problem("Graph 取得失敗。会議ID、ライセンス、生成状況とアクセス権をご確認ください。") from None

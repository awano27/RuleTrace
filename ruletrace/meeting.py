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
        if (("status" in obj and not PATTERNS["statusOK"].fullmatch(str(obj["status"])))
                or obj.get("approved") is False or obj.get("isDecision") is False):
            yield "要確認"
            return
        # Visit the heading before its content, regardless of JSON key order.
        for k, v in sorted(obj.items(), key=lambda item: item[0] != "title"):
            if k in {"value", "meetingNotes", "subpoints", "subPoints", "text", "title",
                     "description", "content", "summary", "decisions", "notes", "points",
                     "body", "決定事項", "decision", "items"}:
                yield from _text(v, depth+1)
            elif k=="actionItems" and v:
                # Action items are work to do. They do not settle a rule.
                yield "要確認"

def _lines(text):
    """Keep source line numbers even when a subtitle splits a single decision."""
    clean=[]
    for n,s in enumerate(unicodedata.normalize("NFKC",text).splitlines(),1):
        s=PATTERNS["subtitle"].sub("",s.replace("*","").replace(chr(96),"")).strip()
        if not s or PATTERNS["timing"].match(s):
            continue
        s=PATTERNS["bullet"].sub("",s).strip()
        if not s:
            continue
        if clean and PATTERNS["wrap"].search(s) and PATTERNS["fee"].search(s):
            prior,start,_=clean[-1]
            if PATTERNS["cancel"].search(prior) and not PATTERNS["fee"].search(prior):
                clean[-1]=(prior+" "+s,start,n)
                continue
        clean.append((s,n,n))
    return clean


def _cancellation(line):
    compact=re.sub(r"\s","",line)
    ja=PATTERNS["deadline"].search(compact)
    en=PATTERNS["englishDeadline"].search(line)
    fee=PATTERNS["fee"].search(line)
    if not fee or len(re.findall(r"%|\bpercent\b",line,re.I))!=1 or not 1<=int(fee[1])<=100:
        return None
    if len(re.findall(r"(?:時間|日)前|\b(?:hours?|days?)\b",line,re.I))!=1:
        return None
    free=re.search(r"無料|\bfree\b",line,re.I)
    if not free or fee.start()<=free.start() or not PATTERNS["feeContext"].search(line[free.end():]):
        return None
    if ja:
        hours=int(ja[1])*(24 if ja[2]=="日" else 1)
        exclusive=ja[3]=="より前"
    elif en and re.search(r"\bfree\b",line,re.I):
        hours=int(en[2])*(24 if en[3].lower().startswith("day") else 1)
        exclusive=en[1].lower() in ("more than","over","earlier than")
    else:
        return None
    if not 1<=hours<=720:
        return None
    return dict(kind="cancel",rule="exclusive" if exclusive else "inclusive",hours=hours,fee=int(fee[1]))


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
    previous=None
    issues=[]
    for line,i,end in _lines(text):
        def has(key):
            return bool(PATTERNS[key].search(line))
        location={"line":i}
        if end!=i:
            location["endLine"]=end
        if has("acceptedHeading"):
            uncertain=False
            previous=None
        if has("pendingHeading"):
            uncertain=True
        if has("rejectedHeading"):
            uncertain=True
            held+=1
        if uncertain:
            pending+=1
            previous=None
            if len(issues)<30:
                issues.append(dict(line=i,reason="pending"))
            continue
        order,cancel=has("order"),has("cancel")
        cancellation=_cancellation(line) if cancel else None
        order_detail=order or has("orderDetail")
        cancel_detail=cancel or has("cancelDetail")
        rejected=has("rejected")
        qualified=has("qualifier") or has("exception")
        unsupported=(cancel and not cancellation) or (not cancel and has("fee"))
        if rejected or qualified or unsupported:
            related=previous and ((results[-1]["kind"]=="orders" and order_detail) or
                                   (results[-1]["kind"]=="cancel" and cancel_detail))
            same=previous and any(x.get("line")==previous and x["kind"]=="orders" and
                                  has(x["rule"]+"Store") for x in results[-2:])
            if previous and cancel_detail and results[-1]["kind"]=="cancel":
                prev=results[-1]
                same=not cancellation or all(prev[k]==v for k,v in cancellation.items())
            refer=has("reference") or (not order_detail and not cancel_detail)
            if previous and ((rejected and (refer or same)) or
                             (not rejected and (related or (refer and has("continuation"))))):
                while results and results[-1].get("line")==previous:
                    results.pop()
                pending+=1
                held+=1
            previous=None
            held+=1
            pending+=1
            if len(issues)<30:
                issues.append(dict(line=i,reason="rejected" if rejected else "exception" if qualified else "unsupported"))
            continue
        if has("pending"):
            if previous and has("reference"):
                while results and results[-1].get("line")==previous:
                    results.pop()
                held+=1
                pending+=1
            pending+=1
            previous=None
            if len(issues)<30:
                issues.append(dict(line=i,reason="pending"))
            continue
        start=len(results)
        if order:
            for key in ("order","pickup"):
                if has(key+"Store"):
                    results.append(dict(kind="orders",rule=key,**location))
        if cancellation:
            results.append({**cancellation,**location})
        previous=i if len(results)>start else None
    unique = {(r["kind"],r["rule"],r.get("hours"),r.get("fee")):r for r in results}
    result = list(unique.values())
    counts={k:sum(item["kind"]==k for item in result) for k in ("orders","cancel")}
    for item in result:
        item["conflict"] = counts[item["kind"]]>1 or item["kind"] in conflicts
        item["source"] = source
    return {"suggestions":result[:30], "pending":pending, "held":held, "structured":structured, "issues":issues, "state":"review"}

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

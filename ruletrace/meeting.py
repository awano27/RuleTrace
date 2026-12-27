"""Prepare narrow, non-verbatim suggestions from a meeting, never approvals."""
import json
import os
import re
import unicodedata
import urllib.parse
import urllib.request

from . import Problem

LIMIT = 250_000
ORIGINS = ("manual", "workiq", "graph", "sample")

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
    if re.match(r'^\s*(?:\{|\[\s*[\[\{\"\]])',text):
        try:
            obj = json.loads(text)
            text = "\n".join(_text(obj))
        except (ValueError, RecursionError):
            raise Problem("JSONを読み取れません。要約のテキストでも取り込めます。") from None
    text = unicodedata.normalize("NFKC", text)
    results, pending, uncertain = [], 0, False
    for i, line in enumerate(text.splitlines(),1):
        line = re.sub(r"[*`]", "", line).strip().lstrip("-•# [【").strip()
        if not line:
            continue
        if re.match(r"^[#*\s]*(決定事項|決定済み|確定|合意事項|Decision)",line,re.I):
            uncertain = False
        if re.match(r"^[#*\s]*(保留事項|未決事項|検討事項|課題|TODO|Action Items|アクションアイテム)",line,re.I):
            uncertain = True
        if uncertain or re.search(r"未定|未確定|検討|次回|保留|要確認|見送り|廃止|未決|疑問|提案|暫定|予定|確認する|しない|禁止|[?]",line):
            pending += 1
            continue
        if re.search("決済|照合|突合|紐付|ひも付|照らし|結合|採番|支払|payment",line,re.I):
            for key, pat in [("order",r"注文(?:した|時の)?店(?:舗)?|購入店舗|受注店舗|order_store"),
                             ("pickup",r"受(?:け)?取(?:り)?店(?:舗)?|pickup_store")]:
                if re.search(pat,line,re.I):
                    results.append(dict(kind="orders",rule=key,line=i))
        if re.search(r"キャンセル|取消|無料|cancel",line,re.I):
            h = re.search(r"([0-9]{1,3})\s*時間前",line)
            fee = re.search(r"([0-9]{1,3})\s*%",line)
            if h and fee and 0<int(h[1])<=720 and 0<int(fee[1])<=100:
                after = re.sub(r"\s", "", line[h.end():])
                if re.match(r"(?:まで|以前|以上前)(?:は|なら|のキャンセルは)?無料",after):
                    rule="inclusive"
                elif re.match(r"より前(?:は|なら|のキャンセルは)?無料",after):
                    rule="exclusive"
                else:
                    pending+=1
                    continue
                results.append(dict(kind="cancel",rule=rule,hours=int(h[1]),fee=int(fee[1]),line=i))
    unique = {(r["kind"],r["rule"],r.get("hours"),r.get("fee")):r for r in results}
    result = list(unique.values())
    for item in result:
        item["conflict"] = sum(r["kind"]==item["kind"] for r in result)>1
        item["source"] = source
    return {"suggestions":result[:30], "pending":pending, "state":"review"}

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

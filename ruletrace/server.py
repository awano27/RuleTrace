"""Local-only UI. No dynamic file endpoints and no approval or write API."""
import json
import hashlib
import secrets
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import webbrowser

from . import VERSION, Problem, custom, boundaries
from .cases import clean, draft, inspect, make, read_subject, safe_result
from .meeting import parse
from .engine import DEFAULT

WEB=Path(__file__).with_name("web")
ASSETS={"/":("index.html","text/html"),"/ui.css":("ui.css","text/css"),
        "/app.js":("app.js","application/javascript"),"/mark.svg":("mark.svg","image/svg+xml")}
ASSETS["/tools.css"]=("tools.css","text/css")
for script in ("english","locale","predicates","custom","lab"):
    ASSETS["/"+script+".js"]=(script+".js","application/javascript")
TARGETS={"orders":"ruletrace/samples/orders.sql", "cancel":"ruletrace/samples/cancel.sql"}

class LocalServer(ThreadingHTTPServer):
    # On Windows SO_REUSEADDR can let two listeners serve the same origin.
    allow_reuse_address=not hasattr(socket,"SO_EXCLUSIVEADDRUSE")

    def server_bind(self):
        if hasattr(socket,"SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
        super().server_bind()

def api(app,route,data):
    if route=="/api/config":
        return dict(version=VERSION,custom=custom.POLICY,boundaries=boundaries.LIMITS,targets=app.targets,workspace=app.workspace,customSchema=bool(app.schema and app.schema!=DEFAULT),
                    meeting=(WEB.parent/"samples"/"meeting.txt").read_text("utf-8"),
                    sql={k:read_subject(app.root,v) for k,v in app.targets.items()})
    if route=="/api/custom":
        return custom.inspect(data.get("record"),data.get("sql"))
    if route=="/api/meeting":
        return parse(data.get("text",""),data.get("source","manual"))
    opts=clean(data.get("options",{}))
    target=app.targets.get(opts["kind"])
    if not target:
        raise Problem("このプロジェクトでは検証対象が未登録です。")
    case=make(opts,target,app.schema)
    if route=="/api/inspect":
        sql=data["sql"] if "sql" in data else read_subject(app.root,target)
        return {**inspect(case,sql),"sql":sql}
    if route=="/api/draft":
        return draft(case,data.get("answer","hold"))
    raise Problem("不明な操作です。")

def build(root, port=0, targets=None, schema=None):
    token=secrets.token_urlsafe(28)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass
        def reply(self, body, mime="application/json",code=200):
            self.send_response(code)
            self.send_header("Content-Type",mime+"; charset=utf-8")
            self.send_header("Content-Length",str(len(body)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("Content-Security-Policy","default-src 'self'; connect-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(body)
        def local(self):
            return self.headers.get("Host")==self.server.address
        def do_GET(self):
            if not self.local() or self.path not in ASSETS:
                return self.reply(b"{}",code=404)
            name,mime=ASSETS[self.path]
            body=(WEB/name).read_bytes()
            if self.path=="/":
                body=body.replace(b"{{TOKEN}}",token.encode())
            self.reply(body,mime)
        def do_POST(self):
            if (not self.local() or self.headers.get("Origin")!="http://"+self.server.address
                or self.headers.get("X-Ruletrace")!=token
                or self.headers.get_content_type()!="application/json"):
                return self.reply(b"{}",code=403)
            try:
                n=int(self.headers.get("Content-Length","0"))
                if not 0<n<=1_200_000:
                    return self.reply(b"{}",code=413)
                data=json.loads(self.rfile.read(n))
                res=safe_result(api,self.server,self.path,data)
                self.reply(json.dumps(res,ensure_ascii=True).encode())
            except (ConnectionError,TimeoutError):
                pass
            except Exception:
                self.reply(b'{"state":"unknown"}',code=400)
    app=LocalServer(("127.0.0.1",port),Handler)
    app.address="127.0.0.1:"+str(app.server_port)
    app.root,app.targets,app.schema=root,targets or TARGETS,schema
    app.workspace=hashlib.sha256(str(Path(root).resolve()).encode()).hexdigest()[:20]
    return app

def serve(root,port,targets,schema,launch):
    with build(root,port,targets,schema) as httpd:
        url="http://"+httpd.address
        print(f"RuleTrace  {url}   Ctrl+C で終了",flush=True)
        if launch:
            threading.Timer(.35,webbrowser.open,args=(url,)).start()
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass

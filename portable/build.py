"""Generate a portable HTML artifact from the checked-in source. No downloads."""
from base64 import b64encode
from hashlib import sha256
from html import escape
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
WEB=ROOT/"ruletrace"/"web"
SAMPLES=ROOT/"ruletrace"/"samples"
VENDOR=HERE/"vendor"/"sql.js"
OUT=ROOT/"RuleTrace.html"
VERSION="0.4.0"
# VERSION tracks the public download links. The build is a separate preview.
BUILD_VERSION="0.5.0-preview"

def read(path):
    return path.read_text("utf-8")

def build():
    vendor=(VENDOR/"sql-wasm-inline.js").read_bytes()
    if sha256(vendor).hexdigest()!="b2e4d04078fbf750e1d8d4b5b1a6e8e704aa770b88ff2a9a424838ba4ae95259":
        raise ValueError("Vendor digest mismatch: sql.js 1.17.0")
    policy_data={k:json.loads(read(SAMPLES/(k+".json"))) for k in ("custom","boundaries")}
    worker="\n;\n".join([vendor.decode(),"const workerPolicy="+json.dumps(policy_data),
        read(WEB/"predicates.js"),read(WEB/"custom.js"),read(HERE/"custom-worker.js"),read(HERE/"worker.js")])
    data=json.dumps(dict(
        version=BUILD_VERSION,workspace="portable",
        **policy_data,kit=json.loads(read(HERE/"kit.json")),
        amounts=json.loads(read(SAMPLES/"amount-cases.json")),
        patterns=json.loads(read(SAMPLES/"meeting-patterns.json")),
        targets={k:"ruletrace/samples/"+k+".sql" for k in ("orders","cancel")},
        sql={k:read(SAMPLES/(k+".sql")) for k in ("orders","cancel")},
        meeting=read(SAMPLES/"meeting.txt"),prompt=read(HERE/"m365.txt")),
        ensure_ascii=False).replace("<","\\u003c")
    icon="data:image/svg+xml;base64,"+b64encode((WEB/"mark.svg").read_bytes()).decode()
    css=read(WEB/"ui.css")+"\n"+read(HERE/"ui.css")+"\n"+read(WEB/"tools.css")+"\n"+read(HERE/"inbox.css")
    js="\n;\n".join(read(p) for p in [WEB/"english.js",WEB/"locale.js",WEB/"predicates.js",WEB/"custom.js",WEB/"lab.js",HERE/"engine.js",HERE/"workflow.js",HERE/"kit.js",HERE/"receipt.js",HERE/"inbox.js",WEB/"app.js"]).replace("/mark.svg",icon)
    if any("</script" in script.lower() for script in [worker,js]):
        raise ValueError("Unexpected script closing tag")
    policy=("default-src 'none'; script-src 'unsafe-inline' 'wasm-unsafe-eval'; style-src 'unsafe-inline'; "
            "img-src data:; worker-src blob:; connect-src 'none'; form-action 'none'; base-uri 'none'; object-src 'none'")
    body=read(WEB/"index.html").split("<body>",1)[1].split("</body>",1)[0]
    licenses=escape(read(ROOT/"LICENSE")+"\nsql.js 1.17.0\nhttps://github.com/sql-js/sql.js\n"+read(VENDOR/"LICENSE"))
    html=f"""<!doctype html>
<html lang="ja"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{policy}">
<meta name="referrer" content="no-referrer">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>RuleTrace — インストール不要版</title>
<link rel="icon" href="{icon}">
<style>{css}</style></head><body spellcheck="false">{body}
<noscript>この画面には JavaScript が必要です。組織で許可されていない場合は同梱のテキスト手順をお使いください。</noscript>
<template id="notices"><pre>{licenses}</pre></template>
<script type="application/json" id="sample">{data}</script>
<script type="text/plain" id="runner">{worker}</script>
<script>'use strict';\n{js}</script>
</body></html>
"""
    OUT.write_text(html,"utf-8",newline="\n")
    print(OUT.name,OUT.stat().st_size,"bytes")

if __name__=="__main__":
    build()

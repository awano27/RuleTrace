"""Acceptance gaps for the app handoff. No accounts, network, or OS clipboard."""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile

from playwright.sync_api import expect, sync_playwright
from receipt import MOCK

ROOT = Path(__file__).resolve().parents[1]
ALL = {f"{prefix}{n}" for prefix, count in dict(S=4, I=6, V=4, H=2, G=8, D=2).items()
       for n in range(0 if prefix == "H" else 1, count+1)}


def check(browser, file, shots):
    page = browser.new_page(offline=True, accept_downloads=True, viewport={"width": 1390, "height": 925})
    page.set_default_timeout(4500)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: errors.append("external request") if not r.url.startswith(("file:", "data:", "blob:")) else None)
    page.on("console", lambda m: errors.append(m.text[:100]) if m.type == "error" else None)
    page.add_init_script(MOCK)
    page.goto(file.as_uri())
    js, loc = page.evaluate, page.locator

    def click(cmd):
        loc(f'[data-act="{cmd}"]:visible').first.click()

    def approve():
        page.check("#prOK")
        page.click("#prCommit")
        expect(loc("#dialog")).not_to_be_visible()

    def snapshot():
        return js("async()=>Promise.all((await projectData.index()).projects.map(p=>projectData.read(p.id)))")

    def fit():
        assert js("""[document.documentElement,...document.querySelectorAll(
            '.acRow,.acceptance,.acGrid,.acSection,.acConfig,.acControls,.acceptance button,.prForm,.prSwitch,.prTools,dialog[open]')]
            .filter(el=>el.clientWidth&&el.scrollWidth>el.clientWidth+1)
            .map(el=>[el.className,el.scrollWidth,el.clientWidth])""") == []

    def image(name):
        if shots:
            shots.mkdir(exist_ok=True, parents=True)
            page.wait_for_timeout(200)
            page.screenshot(path=shots / (name + ".png"))

    click("nav:inbox")
    page.select_option("#inboxMode", "manual")
    page.fill("#inboxTopic", "PRIVATE_TOPIC")
    click("inbox:start")
    key = page.inner_text("#inboxKey")
    page.click("#inboxFallback summary")
    js("""()=>{const parse=receipt.parse;receipt.parse=(...args)=>new Promise(resolve=>{
        window.resumeParse=()=>{receipt.parse=parse;resolve(parse(...args))}
    })}""")
    page.fill("#inboxPaste", f"RTBEGIN-{key}\nDOC | RULE | - | OLD_REPLY\nRTEND-{key}")
    click("inbox:paste")
    page.fill("#inboxPaste", "Edited while waiting")
    js("resumeParse()")
    page.wait_for_timeout(75)
    expect(loc("#inboxPaste")).to_have_value("Edited while waiting")
    assert not loc(".evidence").count()
    page.fill("#inboxPaste", f"RTBEGIN-{key}\nMEETING | RULE | - | 料率20%\n"
              f"DOC | RULE | - | 料率25%\nMAIL | NA | - | 参照不可\nRTEND-{key}")
    click("inbox:paste")
    expect(loc(".inboxResults")).to_contain_text("回答なし")
    expect(loc(".inboxResults")).to_contain_text("参照不可")
    expect(loc(".evidence").filter(has_text="候補が競合")).to_have_count(2)
    assert not loc("[name=brief]").count()
    click("inbox:keep:0")
    expect(loc("#prState")).to_have_value("OPEN")
    expect(loc("#prState")).to_be_disabled()
    click("close")
    assert not snapshot()

    # No automatic pairing between unrelated issues or dates.
    assert js("""async()=>{
        const id=receipt.key(), selected=['DOC','MAIL']
        const read=(a,b)=>receipt.parse(['RTBEGIN-'+id,'DOC | RULE | - | '+a,
            'MAIL | RULE | - | '+b,'RTEND-'+id].join('\\n'),{id,selected})
        return (await read('Limit is 10 files.','Limit is 20 files.')).every(r=>r.conflict)&&
            (await read('上限は10件です。','上限は20件です。')).every(r=>r.conflict)&&
            (await read('料率２０．５％','料率25%')).every(r=>r.conflict)&&
            (await read('保存上限は1,000件','保存上限は1000件')).every(r=>!r.conflict)&&
            (await read('表示件数は1.0件','表示件数は1件')).every(r=>!r.conflict)&&
            (await read('上限は１，０００．１００件','上限は1000.1件')).every(r=>!r.conflict)&&
            (await read('料率0.010%','料率0.01%')).every(r=>!r.conflict)&&
            (await read('料率 20 %','料率25%')).every(r=>r.conflict)&&
            (await read('上限10-20件','上限10-25件')).every(r=>r.conflict)&&
            (await read('気温-10度','気温10度')).every(r=>r.conflict)&&
            (await read('対象日2025-01-01','対象日2026-01-01')).every(r=>!r.conflict)&&
            (await read('対象日2025/12/12','対象日2026/12/12')).every(r=>!r.conflict)&&
            (await read('対象日2025年1月1日','対象日2026年1月1日')).every(r=>!r.conflict)&&
            (await read('上限9007199254740992件','上限9007199254740993件')).every(r=>r.conflict)&&
            (await read('料率20%','割引25%')).every(r=>!r.conflict)&&
            (await read('上限10件','上限10日')).every(r=>!r.conflict)&&
            (await read('注文番号123','注文番号456')).every(r=>!r.conflict)&&
            (await read('案件ID: 123','案件ID: 456')).every(r=>!r.conflict)&&
            (await read('案件ID: 123-456','案件ID: 123-457')).every(r=>!r.conflict)&&
            (await read('案件番号: AB-123-01','案件番号: AB-123-02')).every(r=>!r.conflict)&&
            (await read('案件ID: AB123 料率20%','案件ID: AB123 料率25%')).every(r=>r.conflict)&&
            (await read('参照 AB12','参照 AB13')).every(r=>!r.conflict)&&
            (await read('上限は10件です。','上限は１０件です。')).every(r=>!r.conflict)&&
            (await read('上限は10件です。','保存期間は20日です。')).every(r=>!r.conflict)
    }""")

    # The inbox should never offer the original text after the user edited
    # a summary or demoted it to an open question during review.
    click("inbox:clear")
    click("inbox:demo")
    page.check("[name=brief]")
    click("inbox:keep:0")
    page.fill("#prName", "Project A")
    page.fill("#prTitle", "Rate")
    page.select_option("#prState", "OPEN")
    page.fill("#prText", "手数料の例外はありますか")
    approve()
    expect(loc("#prSaved")).to_contain_text("Project A")
    assert "25%" in loc(".inboxResults").inner_text()  # evidence is unmodified
    assert not loc("[name=brief],[data-act^='inbox:rule:']").count()
    click("inbox:brief")
    expect(loc("#inboxError")).not_to_be_empty()
    a, = snapshot()
    assert a["items"][0]["versions"][0]["state"] == "OPEN"
    assert "25%" not in json.dumps(a)
    click("nav:projects")
    loc('[data-act^="projects:ask:"]').click()
    expect(loc("#prQuestion")).to_have_value("手数料の例外はありますか")
    approve()
    expect(loc("#inboxTopic")).to_have_value("手数料の例外はありますか")
    assert js("writes.length") == 1
    click("inbox:demo")
    click("inbox:keep:0")
    page.select_option("#prItem", index=1)
    page.check("#prOK")
    page.click("#prSwitch")
    page.click('[data-target=""]')
    expect(loc("#prOK")).not_to_be_checked()
    expect(loc("#prItem")).to_have_count(0)
    page.fill("#prName", "Project B")
    page.fill("#prTitle", "Rate")
    page.fill("#prText", "料率は40%")
    approve()
    expect(loc(".prBound")).to_contain_text("Project B")
    first, b = snapshot()
    assert first == a and "40%" in b["items"][0]["versions"][0]["summary"]

    # Start a read in A, cancel, then reopen the form on B. Late reads and
    # item IDs from the previous destination cannot populate the new review.
    click("inbox:clear")
    click("inbox:demo")
    click("inbox:keep:0")
    page.click("#prSwitch")
    js("""()=>{const read=projectData.read;projectData.read=id=>{
         projectData.read=read;return new Promise(resolve=>window.resumePicker=()=>resolve(read(id)))}}""")
    page.click('[data-target="' + a["id"] + '"]')
    click("close")
    click("inbox:keep:0")
    js("resumePicker()")
    expect(loc(".prDestination")).to_contain_text("Project B")
    page.select_option("#prItem", index=1)
    page.check("#prOK")
    page.click("#prSwitch")
    page.click('[data-target="' + a["id"] + '"]')
    expect(loc(".prDestination")).to_contain_text("Project A")
    expect(loc("#prOK")).not_to_be_checked()
    expect(loc("#prItem")).to_have_value("")
    page.select_option("#prItem", index=1)
    expect(loc("#prDifference")).to_contain_text("手数料の例外")
    page.fill("#prText", "料率は25%")
    fit()
    image("destination")
    approve()
    expect(loc("#prSaved")).to_contain_text("Project A")
    a2, b2 = snapshot()
    assert b2 == b and a2["generation"] == a["generation"] + 1
    assert not loc("[name=brief]").count()

    # Late clipboard outcomes belong to the initiating field only.
    click("inbox:clear")
    click("inbox:demo")
    page.check("[name=brief]")
    click("inbox:brief")
    page.fill("#inboxBrief","First reviewed text")
    js("""()=>{const old=navigator.clipboard.writeText;navigator.clipboard.writeText=text=>{
        navigator.clipboard.writeText=old;return new Promise(resolve=>window.resolveOld=()=>{
            writes.push(text);resolve()
        })}}""")
    page.check("#briefOK")
    click("inbox:copy")
    expect(loc("#inboxBrief")).to_have_attribute("readonly", "")
    click("close")
    click("inbox:brief")
    expect(loc("#briefOK")).not_to_be_checked()
    page.fill("#inboxBrief", "Second reviewed text")
    page.check("#briefOK")
    click("inbox:copy")
    expect(loc("#dialogError")).to_contain_text("前のコピー")
    js("resolveOld()")
    expect(loc("#copyStatus")).to_be_empty()
    assert js("writes.at(-1)") == "First reviewed text"
    click("inbox:copy")
    expect(loc("#copyStatus")).to_contain_text("コピー")
    expect(loc("#dialogError")).to_be_empty()
    assert js("writes.slice(-2)") == ["First reviewed text", "Second reviewed text"]
    click("close")

    # An imported legacy project remains readable but uncertain decisions
    # cannot be copied or shared without explicit revision.
    legacy = json.loads(json.dumps(b))
    legacy.update(id="1"*32, name="Legacy")
    legacy["items"][0]["versions"][0]["summary"] = "審査はpendingです"
    click("inbox:keep:1")
    page.click("#prSwitch")
    page.set_input_files("#prHereFile", {"name":"old.json","mimeType":"application/json",
        "buffer":json.dumps({"format":"ruletrace.project/1","project":legacy}).encode()})
    expect(loc(".prDestination")).to_contain_text("Legacy")
    page.fill("#prTitle", "Question")
    approve()
    click("nav:projects")
    card = loc(".prCard").filter(has_text="審査はpendingです")
    expect(card).to_contain_text("要確認")
    assert not card.locator("[name=prInclude]").count()
    card.locator('[data-act^="projects:edit:"]').click()
    for pending in ("未定", "未承認", "承認待ち", "保留", "Pending approval", "unapproved",
                    "審査はpendingです", "Not   yet approved", "未確定", "回答なし"):
        page.fill("#prText", "Fee " + pending)
        expect(loc("#prOK")).to_be_disabled()
    page.fill("#prText", "料率は25%")
    approve()
    for item in loc("[name=prInclude]").all():
        item.check()
    click("projects:brief")
    prompt = page.input_value("#prBrief")
    assert prompt.index("【決定】") < prompt.index("【要確認・質問】")
    assert "pending" not in prompt and "Legacy" not in prompt
    assert "v2" in prompt and "25%" in prompt and "通知" in prompt
    js("window.blockWrite=true")
    page.check("#prOK")
    page.click("#prCommit")
    expect(loc("#dialogError")).to_contain_text("Ctrl+C")
    brief = loc("#prBrief")
    expect(brief).to_have_value(prompt)
    expect(brief).to_be_focused()
    expect(brief).to_have_js_property("selectionStart", 0)
    expect(brief).to_have_js_property("selectionEnd", len(prompt.encode("utf-16-le")) // 2)
    assert js("writes.length===3")
    click("close")

    # Fake a delayed native stop while switching to a different project.
    # The real file operations and return value are tested in WindowsChecks.
    assert js("""async ([a,b])=>{
        const access=projectHandoff.access, read=projectData.read
        projectData.native=true
        try{
          for(const mode of ['complete','loading','fail']){
            await projects.show(a)
            $('#toast').classList.remove('show')
            projectHandoff.access=()=>new Promise((resolve,reject)=>{
              window.finishStop=()=>mode==='fail'?reject(Error('old stop')):resolve(read(a))
            })
            const result=projects.act('stopall')
            if(mode==='loading')projectData.read=id=>{
              projectData.read=read
              return new Promise(resolve=>window.finishRead=()=>resolve(read(id)))
            }
            const switchProject=projects.show(b)
            if(mode==='loading')await Promise.resolve()
            else await switchProject
            finishStop();await result
            if(mode==='loading'){finishRead();await switchProject}
            if($('#main h1').innerText!=='Project B'||$('#toast').classList.contains('show'))return false
          }
          return true
        }finally{
          projectData.native=false;projectHandoff.access=access;projectData.read=read
          await projects.show(b)
        }
    }""", [a["id"], b["id"]])

    # Delayed file loads must not change the selected project after leaving.
    js("""()=>{const read=File.prototype.arrayBuffer;File.prototype.arrayBuffer=function(){
        File.prototype.arrayBuffer=read;return new Promise(resolve=>window.resumeFile=()=>resolve(read.call(this)))}}""")
    legacy.update(id="2"*32, name="Delayed")
    page.set_input_files("#prFile", {"name":"late.json","mimeType":"application/json",
        "buffer":json.dumps({"format":"ruletrace.project/1","project":legacy}).encode()})
    click("nav:kit")
    js("resumeFile()")
    assert len(snapshot()) == 3
    # A rejected background copy must not report an error in a new dialog.
    js("""()=>{const old=navigator.clipboard.writeText;navigator.clipboard.writeText=()=>{
       navigator.clipboard.writeText=old;return new Promise((_,reject)=>window.rejectOld=()=>reject(Error('denied')))
    }}""")
    click("kit:copy:m365")
    click("kit:projects")
    js("rejectOld()")
    expect(loc("#dialog")).to_be_visible()
    expect(loc("#dialogError")).to_be_empty()
    assert not js("document.querySelector('#kit-m365-prompt').closest('details').open")
    click("close")
    click("kit:handoff")

    def pick(name, val):
        page.select_option("#ac-"+name, val)

    def codes():
        return set(loc("[data-check]").evaluate_all("els=>els.map(el=>el.dataset.check)"))

    def save():
        with page.expect_download() as dl:
            click("kit:exportchecks")
        data = json.loads(dl.value.path().read_text(encoding="utf-8"))
        assert data["service_connection_verified"] is False
        assert all(v not in json.dumps(data, ensure_ascii=False) for v in
                   ["PRIVATE_", "pending", "25%", "40%", "Rate", a["id"], key, "Legacy", "RTBEGIN"])
        assert set(data["results"]) == codes()
        return data

    def pass_all():
        js("""()=>{for(const s of document.querySelectorAll('[data-check]')){
          s.value='PASS';s.dispatchEvent(new Event('change',{bubbles:true}))
        }}""")

    seen = codes()
    assert seen == {"I4", "I5", "V1", "V2", "V3", "V4", "D2"}
    assert all(v == {"result":"NOT_RUN"} for v in save()["results"].values())
    pass_all()
    rehearsal = save()
    assert not rehearsal["route_pass_self_reported"] and not rehearsal["stage_results"]
    pick("evidence","sample")
    assert not codes().intersection({"S1","S2","S3","S4"})
    pick("delivery","once")
    seen |= codes()
    assert codes() == {"I1","I4","I5","H0"}
    assert all(v["result"]=="NOT_RUN" for v in save()["results"].values())
    pass_all()
    page.check("#acWitness")
    record = save()
    assert record["route_pass_self_reported"] and not record["source_to_development_self_reported"]
    assert record["stage_results"] == {"intake":"PASS","handoff":"PASS"}
    pick("H0", "FAIL")
    page.select_option('[data-cause="H0"]', "scope")
    expect(loc("#acWitness")).not_to_be_checked()
    assert save()["results"]["H0"] == {"result":"FAIL","reason":"scope"}
    pick("intake","I2")
    seen |= codes()
    assert codes() == {"I2","I4","I5","I6","H0"}
    pick("delivery","brief")
    seen |= codes()
    pick("evidence","sources")
    pick("intake","I3")
    pick("delivery","mcp")
    seen |= codes()
    assert seen == ALL
    assert len(codes())==22
    assert not loc(".acceptance textarea,.acceptance input:not([type=checkbox])").count()
    pick("S1","PASS")
    pick("I3","BLOCKED")
    page.select_option('[data-cause="I3"]',"policy")
    assert save()["results"]["I3"] == {"result":"BLOCKED","reason":"policy"}
    js("window.scrollTo(0,0)")
    image("acceptance")
    click("kit:projects")
    guide = page.inner_text("#prGuide")
    assert all(f"{code}　" in guide for code in ALL)
    assert "2,879" in guide and "PRIVATE_TOPIC" not in guide and key not in guide
    with page.expect_download() as practice:
        click("kit:practice")
    assert practice.value.suggested_filename == "RuleTrace-07-practice.zip"
    with ZipFile(practice.value.path()) as archive:
        names = ["cancellation.js","cancellation.test.js"]
        assert archive.namelist() == ["07-practice/"+name for name in names]
        for name in names:
            content = archive.read("07-practice/"+name)
            assert content == (ROOT/"portable/practice"/name).read_text("utf-8").encode()
    click("close")
    expect(loc("#ac-I3")).to_have_value("BLOCKED")
    for language in ["en","ja"]:
        click("lang")
        assert js("document.documentElement.lang")==language
        for width in (320,390,768,985,1050,1210,1390):
            page.set_viewport_size({"width":width,"height":890})
            fit()
            if width==320:
                js("window.scrollTo(0,0)")
                image("acceptance-narrow."+language)
                click("kit:projects")
                expect(loc("#prGuide")).to_contain_text("G8")
                fit()
                click("close")
        if language=="en":
            expect(loc("#acOutcome")).to_contain_text("blocked")
            js("window.scrollTo(0,0)")
            image("acceptance.en")
    page.uncheck('[name=acSource][value="S2"]')
    assert "S2" not in codes() and loc("#ac-I3").input_value()=="NOT_RUN"
    page.check('[name=acSource][value="S2"]')
    assert loc("#ac-I3").input_value()=="BLOCKED"
    click("kit:back")
    click("kit:demo")
    expect(loc(".kitTable")).to_be_visible()
    click("kit:handoff")
    expect(loc("#ac-I3")).to_have_value("BLOCKED")
    pass_all()
    assert not save()["route_pass_self_reported"]
    page.check("#acWitness")
    assert not save()["source_to_development_self_reported"]
    page.check("#acEndToEnd")
    assert save()["source_to_development_self_reported"]
    for case, outcome, stage in [("D1","FAIL","development"),("D1","NOT_RUN","development"),
                                 ("D2","NOT_RUN","development"), ("S1","BLOCKED","sources")]:
        pick(case,outcome)
        state = save()
        assert state["route_pass_self_reported"] and not state["source_to_development_self_reported"]
        assert state["stage_results"] == {k:outcome if k == stage else "PASS" for k in
                                          ["intake","handoff","development","sources"]}
        expect(loc("#acEndToEnd")).to_be_disabled()
        pick(case,"PASS")
        expect(loc("#acEndToEnd")).not_to_be_checked()
        page.check("#acEndToEnd")
    pick("G7","NOT_RUN")
    state = save()
    assert not state["route_pass_self_reported"] and not state["source_to_development_self_reported"]
    assert state["stage_results"]["handoff"]=="NOT_RUN"
    expect(loc("#acWitness")).to_be_disabled()
    pick("G7","PASS")
    pick("I6","BLOCKED")
    state = save()
    assert not state["route_pass_self_reported"] and state["stage_results"]["intake"]=="BLOCKED"
    assert state["stage_results"]["handoff"]=="PASS"
    page.once("dialog",lambda d:d.accept())
    click("kit:clearchecks")
    assert all(v["result"]=="NOT_RUN" for v in save()["results"].values())
    pick("evidence","sample")
    pick("intake","I1")
    pick("delivery","once")
    expect(loc("#ac-H0")).to_have_value("FAIL")
    assert not js("localStorage.length||sessionStorage.length")
    assert js("reads===0&&writes.length===3")
    assert not errors,errors
    page.close()


def resume_checks(browser, file):
    page = browser.new_page(offline=True, accept_downloads=True, viewport={"width":390, "height":820})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.add_init_script(MOCK)
    page.set_default_timeout(4500)
    page.goto(file.as_uri())
    loc = page.locator

    def button(action):
        return loc(f'[data-act="{action}"]:visible').first

    def open_sheet():
        button("menu").click()
        button("nav:kit").click()
        button("kit:handoff").click()

    def export():
        with page.expect_download() as dl:
            button("kit:exportchecks").click()
        data = json.loads(dl.value.path().read_text("utf-8"))
        if loc("#acConfirmFile").is_visible():
            loc("#acConfirmFile").click()
            expect(loc("#acPending")).to_be_empty()
        return data

    def load(data):
        payload = data if isinstance(data, bytes) else json.dumps(data).encode()
        with page.expect_file_chooser() as chooser:
            button("kit:resumechecks").click()
        chooser.value.set_files({"name":"practice.json","mimeType":"application/json","buffer":payload})

    open_sheet()
    page.select_option("#ac-evidence", "sources")
    page.uncheck('[name=acSource][value="S2"]')
    page.select_option("#ac-intake", "I3")
    page.select_option("#ac-delivery", "mcp")
    for check in ["V1", "V2", "V3"]:
        page.select_option("#ac-"+check, "PASS")
    # An attempted download is not proof of a saved file.
    page.evaluate("()=>{const save=download;download=()=>{download=save}}")
    button("kit:exportchecks").click()
    expect(loc("#acConfirmFile")).to_be_visible()
    assert page.evaluate("!window.dispatchEvent(new Event('beforeunload',{cancelable:true}))")
    page.select_option("#ac-I3", "BLOCKED")
    expect(loc("#acConfirmFile")).not_to_be_visible()
    page.select_option('[data-cause="I3"]', "policy")
    saved = export()
    assert saved["method"] == "sources.I3.mcp.S1.S3.S4"
    assert page.evaluate("window.dispatchEvent(new Event('beforeunload',{cancelable:true}))")
    page.reload()
    open_sheet()
    expect(loc("#ac-V1")).to_have_value("NOT_RUN")
    load(saved)
    expect(loc("#ac-V1")).to_have_value("PASS")
    expect(loc("#ac-V4")).to_have_value("NOT_RUN")
    expect(loc('[data-cause="I3"]')).to_have_value("policy")
    expect(loc('[name=acSource][value="S2"]')).not_to_be_checked()
    assert export() == saved
    page.select_option("#ac-V4", "PASS")
    page.once("dialog", lambda d:d.dismiss())
    load(saved)
    expect(loc("#acFileStatus")).to_contain_text("現在の記録を残しました")
    expect(loc("#ac-V4")).to_have_value("PASS")
    page.once("dialog", lambda d:d.accept())
    load(saved)
    expect(loc("#ac-V4")).to_have_value("NOT_RUN")

    # Strict schema, no extra or cross-route fields; atomic rejection.
    for invalid in [b"{", b"\xff", b" "*33000 + json.dumps(saved).encode(),
                    {**saved,"format":"ruletrace.project/1"}, {**saved,"extra":"PRIVATE"},
                    {**saved,"version":"unsupported"}, {**saved,"service_connection_verified":True},
                    {**saved,"method":"sources.I3.mcp.S1.S3.S4.S4"}, {**saved,"method":"sample.I3.mcp"},
                    {**saved,"results":{**saved["results"],"S2":{"result":"PASS"}}},
                    {**saved,"results":{**saved["results"],"I3":{"result":"BLOCKED","reason":"PRIVATE"}}},
                    {**saved,"results":{**saved["results"],"I3":{"result":"constructor"}}},
                    {**saved,"results":{**saved["results"],"V4":{"result":"PASS","extra":1}}}]:
        load(invalid)
        expect(loc("#acFileStatus")).to_contain_text("読み込めません")
    assert export() == saved

    # The old format is supported, but aggregates and attestations are never imported.
    previous = {**saved, "version":"0.7.0-preview", "route_pass_self_reported":True,
                "source_to_development_self_reported":True,
                "results":{k:{"result":"PASS"} for k in saved["results"]}}
    page.once("dialog", lambda d:d.accept())
    load(previous)
    expect(loc("#acWitness")).to_be_enabled()
    expect(loc("#acWitness")).not_to_be_checked()
    expect(loc("#acEndToEnd")).to_be_disabled()
    report = export()
    assert report["version"] == "0.7.0-preview"
    assert not report["service_connection_verified"] and not report["route_pass_self_reported"]
    assert not report["source_to_development_self_reported"] and set(report["stage_results"].values()) == {"PASS"}
    page.select_option("#ac-evidence", "local")
    page.select_option("#ac-I4", "FAIL")
    local = export()
    def delay_load():
        page.evaluate("""()=>{const read=File.prototype.arrayBuffer;File.prototype.arrayBuffer=function(){
             File.prototype.arrayBuffer=read;return new Promise(resolve=>window.releaseRead=()=>resolve(read.call(this)))}}""")
        load(saved)
        expect(loc("#acFileStatus")).to_have_attribute("aria-busy", "true")
    delay_load()
    page.select_option("#ac-I4", "PASS")
    page.evaluate("releaseRead()")
    expect(loc("#acFileStatus")).to_contain_text("読み込みを中止")
    expect(loc("#ac-I4")).to_have_value("PASS")
    export()
    delay_load()
    page.select_option("#ac-evidence", "sample")
    page.evaluate("releaseRead()")
    expect(loc("#ac-evidence")).to_have_value("sample")
    page.select_option("#ac-delivery", "once")
    page.select_option("#ac-H0", "BLOCKED")
    once = export()
    page.reload()
    open_sheet()
    button("lang").click()
    load(once)
    expect(loc("#ac-H0")).to_have_value("BLOCKED")
    assert export() == once
    load(local)
    expect(loc("#ac-I4")).to_have_value("FAIL")
    assert export() == local
    assert not errors, errors
    assert page.evaluate("!localStorage.length && !sessionStorage.length && !reads && !writes.length")
    page.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--browser", nargs="+", choices=["chromium","msedge","chrome"], default=["chromium"])
    parser.add_argument("--file", type=Path, default=ROOT/"RuleTrace.html")
    parser.add_argument("--shots", type=Path)
    args=parser.parse_args()
    with sync_playwright() as pw:
        for choice in args.browser:
            browser=pw.chromium.launch(channel=None if choice=="chromium" else choice)
            try:
                check(browser, args.file.resolve(), args.shots)
                resume_checks(browser, args.file.resolve())
                print(choice, browser.version, "handoff, destination, copy isolation and worksheet save/reopen passed")
            finally:
                browser.close()

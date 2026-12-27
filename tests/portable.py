"""Standalone distribution test. No server, network, real clipboard or accounts."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile
from playwright.sync_api import sync_playwright,expect

ROOT=Path(__file__).resolve().parents[1]
def verify(pw,channel,file):
    browser=pw.chromium.launch(channel=None if channel=="chromium" else channel)
    try:
        p=browser.new_page(offline=True,accept_downloads=True,viewport={"width":1380,"height":970})
        p.set_default_timeout(9000)
        errors=[]
        p.on("pageerror",lambda exc:errors.append(str(exc)))
        p.on("request",lambda req:errors.append(req.url[:80]) if not req.url.startswith(("file:","blob:","data:")) else None)
        p.on("console",lambda msg:errors.append(msg.text[:120]) if msg.type=="error" else None)
        p.add_init_script("""
          Object.defineProperty(navigator,'clipboard',{value:{writeText:async v=>{
            if(window.denyCopy) throw new Error('disabled')
            window.testCopy=v
          }}})
        """)
        def click(act):
            p.locator('button[data-act="'+act+'"]:visible').first.click()
        def has(text):
            expect(p.locator('body')).to_contain_text(text)
        def shot(name):
            if channel=="msedge":
                p.screenshot(path=ROOT/"output"/("portable-"+name+".png"),animations="disabled",full_page=True)
        def board():
            expect(p.locator(".bottom-note")).to_be_visible()
        def apply():
            click("choose")
            click("apply")
            board()
        def save(with_sql=False):
            click("save")
            if with_sql:p.check("#storeSql")
            with p.expect_download() as d:click("persist")
            return json.loads(Path(d.value.path()).read_text("utf-8"))
        def restore(record):
            click("nav:tests")
            p.locator("#jsonFile").set_input_files(dict(name="case.json",mimeType="application/json",buffer=json.dumps(record).encode()))
            click("restore-go")
            expect(p.locator("#editor")).to_be_visible()
        p.goto(file.as_uri())
        has("2件の差異")
        has("8,000")
        shot("board")
        click("import")
        shot("meeting")
        click("m365")
        assert "決済は注文店舗" in p.evaluate("window.testCopy")
        p.evaluate("window.denyCopy=true")
        click("m365")
        expect(p.locator("#mDraft")).to_be_visible()
        assert p.eval_on_selector("#mDraft","e=>e.selectionEnd===e.value.length")
        p.fill("#notes","持ち出し禁止 SECRET_123\n決済は注文店舗と注文番号で照合する。\n決済は受取店舗と注文番号で照合する。")
        click("parse")
        has("同じ会議に異なる条件")
        click("choose")
        has("確認する条件を選んでください")
        p.locator("input[name=pick]").first.check()
        apply()
        click("handoff")
        text=p.locator("#ghDraft").input_value()
        assert "SECRET_123" not in text and "見本SQL" in text and "00123" in text
        click("ghcopy")
        has("Ctrl+C")
        assert p.eval_on_selector("#ghDraft","e=>e.selectionEnd===e.value.length")
        p.evaluate("window.denyCopy=false")
        click("ghcopy")
        assert p.evaluate("window.testCopy")==text
        click("open-editor")
        good=(ROOT/"examples"/"fixed.sql").read_text("utf-8").strip()
        wrong=(ROOT/"ruletrace"/"samples"/"orders.sql").read_text("utf-8").strip()
        p.fill("#editor","```c#\nint secret;\n```\nSECRET_123\n```sql\n"+good+"\n```")
        click("exec")
        expect(p.locator("td .chip.green")).to_have_count(2)
        click("handoff")
        text=p.locator("#ghDraft").input_value()
        assert "一致しました" in text and "SECRET_123" not in text and good not in text
        click("open-editor")
        p.fill("#editor","DELETE FROM orders")
        click("handoff")
        text=p.locator("#ghDraft").input_value()
        assert "未検証" in text and "一致しました" not in text
        click("open-editor")
        expect(p.locator("#editor")).to_have_value("DELETE FROM orders")
        click("exec")
        expect(p.locator("#sqlError")).to_contain_text("読み取り専用")
        click("nav:board")
        has("未検証")
        assert not p.locator(".wires").count()
        click("nav:sql")
        p.fill("#editor",("```sql\n"+good+"\n```\n")*2)
        click("exec")
        expect(p.locator("#sqlError")).to_contain_text("1つだけ")
        p.fill("#editor",good.split(" AND ")[0])
        click("exec")
        has("追加検証で差異")
        click("nav:sql")
        p.locator("#sqlFile").set_input_files(dict(name="order.sql",mimeType="text/plain",buffer=wrong.encode()))
        expect(p.locator("#editor")).to_have_value(wrong)
        click("exec")
        has("2件の差異")
        rec=save()
        assert rec["input"]=="paste" and "sql" not in rec and "SECRET_123" not in str(rec)
        with_sql=save(True)
        assert with_sql["sql"]==wrong
        click("import")
        p.fill("#notes","決済は受取店舗と注文番号で照合する。")
        click("parse")
        has("保存済みルールと異なります")
        apply()
        expect(p.locator("td .chip.green")).to_have_count(2)
        click("nav:tests")
        click("export:0")
        assert json.loads(p.locator("#exported").input_value())==with_sql
        click("close")
        assert p.evaluate("localStorage.length")==0
        p.reload()
        board()
        restore(rec)
        expect(p.locator("#editor")).to_have_value("")
        restore(with_sql)
        expect(p.locator("#editor")).to_have_value(wrong)
        has("未検証")
        click("exec")
        has("2件の差異")
        click("nav:sql")
        click("use")
        click("exec")
        expect(p.locator("td .chip.green")).to_have_count(2)
        for how,bad in [("まで",1),("より前は",0)]:
            click("import")
            p.fill("#notes",f"予約の24時間前{how}無料。それ以降のキャンセル料は50%。")
            click("parse")
            apply()
            expect(p.locator("tbody tr")).to_have_count(4)
            assert p.locator("td .chip.red").count()==bad
        click("nav:copilot")
        has("2つの Copilot と使う")
        shot("guide")
        click("nav:board")
        for w in [320,390,600,740,900,1024,1280]:
            p.set_viewport_size({"width":w,"height":810})
            assert p.evaluate("document.body.scrollWidth<=innerWidth"),w
        assert not errors,errors
        print(channel,browser.version,"offline HTML flow passed, no HTTP(S) requests")
    finally:
        browser.close()

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--browser",nargs="+",default=["chromium"])
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="単体 テスト ") as tmp,sync_playwright() as pw:
        page=Path(tmp)/"RuleTrace.html"
        shutil.copyfile(ROOT/page.name,page)
        assert len(list(Path(tmp).iterdir()))==1
        for engine in args.browser:verify(pw,engine,page)

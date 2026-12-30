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
                p.screenshot(path=ROOT/"output"/("portable-"+name+".png"),animations="disabled",
                             full_page=name in ("guide","meeting"))
        def board():
            expect(p.locator(".bottom-note")).to_be_visible()
        def overall(text):
            status=p.locator(".overall [role=status]")
            expect(status).to_contain_text(text)
            box=status.bounding_box()
            assert box["y"]>=0 and box["y"]+box["height"]<=p.viewport_size["height"],box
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
        overall("全7例中6例に差異")
        shot("board")
        assert not p.evaluate("async()=>!!(await portableEngine.api('inspect',{options:{kind:'orders',rule:'order',mode:'same'},sql:'PRIVATE_NOTE\\nSELECT 1'})).sql")
        click("import")
        shot("meeting")
        click("m365")
        assert "決済は注文店舗" in p.evaluate("window.testCopy")
        p.evaluate("window.denyCopy=true")
        click("m365")
        expect(p.locator("#mDraft")).to_be_visible()
        assert p.eval_on_selector("#mDraft","e=>e.selectionEnd===e.value.length")
        for note in ["決済の照合には受取店舗を使わない。",
                     "決済を受取店舗と注文番号で照合する案は却下。",
                     "却下事項\n決済は受取店舗で照合。",
                     "決済は注文店舗で照合。\n上記の案は却下。",
                     "予約の24時間前まで無料、以降50%。\n当日は全額請求。",
                     "決済の照合に受取店舗は不使用。",
                     "決済は注文店舗で照合。\n法人のみ受取店舗で照合。",
                     "予約の24時間前まで無料、以降50%。\n法人会員は常に無料。",
                     "決済は注文店舗だけで照合する。注文番号は使わない。",
                     "決済は注文店舗で照合。\n注文番号は使用しません。",
                     "予約の24時間前まで無料、以降50%。ただし特別会員は常に無料。",
                     "予約の24時間前まで無料、以降50%。\nただし特別会員は常に無料。"]:
            p.fill("#notes",note)
            click("parse")
            expect(p.locator("#dialogError")).to_contain_text("保留")
            expect(p.locator("input[name=pick]")).to_have_count(0)
        p.fill("#notes",json.dumps({"suggestions":[{"kind":"orders","rule":"order","conflict":True}],"pending":4,"held":2}))
        click("parse")
        has("4 行を保留")
        expect(p.locator("input[name=pick]:checked")).to_have_count(0)
        p.locator('#dialog [data-act="import"]').click()
        p.fill("#notes","決済は注文店舗で照合。<b>PRIVATE_NOTE</b>\n予約の24時間前まで無料、以降50%。\nただし会員は無料。")
        click("parse")
        expect(p.locator(".original")).to_have_count(1)
        expect(p.locator(".original")).to_contain_text("<b>PRIVATE_NOTE</b>")
        expect(p.locator(".original b")).to_have_count(0)
        has("注文番号も使う想定")
        p.keyboard.press("Escape")
        click("import")
        expect(p.locator("#notes")).to_have_value("")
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
        overall("全7例で一致")
        click("handoff")
        text=p.locator("#ghDraft").input_value()
        assert "一致しました" in text and "SECRET_123" not in text and good not in text
        click("close")
        click("rules")
        click("apply")
        board()
        expect(p.locator(".overall")).to_contain_text("全7例で一致")
        click("import")
        p.fill("#notes","決済は注文店舗と注文番号で照合する。SECRET_NEXT")
        click("parse")
        click("choose")
        has("前の入力SQLを外し")
        click("close")
        click("handoff")
        assert "回帰テスト案" in p.locator("#ghDraft").input_value()
        click("close")
        click("import")
        p.fill("#notes","決済は注文店舗と注文番号で照合する。SECRET_NEXT")
        click("parse")
        apply()
        click("handoff")
        text=p.locator("#ghDraft").input_value()
        assert "現行の挙動" in text and "見本SQL" in text and "回帰テスト案" not in text and "SECRET_NEXT" not in text
        click("open-editor")
        expect(p.locator("#editor")).to_have_value(wrong)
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
        p.set_viewport_size({"width":1366,"height":768})
        p.fill("#editor",good.split(" AND ")[0])
        click("exec")
        has("追加検証で差異")
        overall("期待 2件 / 実際 4件")
        expect(p.locator(".bar .chip.green")).to_have_count(0)
        shot("number")
        click("handoff")
        text=p.locator("#ghDraft").input_value()
        assert "期待 2件 / 実際 4件" in text and "修正案" in text and "3200" in text
        click("open-editor")
        p.fill("#editor",good.replace("p.amount","4000"))
        click("exec")
        overall("金額差 2件")
        expect(p.locator(".overall")).to_contain_text("全7例中4例に差異")
        expect(p.locator(".overall")).not_to_contain_text("注文番号")
        shot("amount")
        click("probes")
        expect(p.locator("#dialog .probe[open]")).to_have_count(4)
        expect(p.locator("#dialog .probe[open]").first).to_contain_text("3,200")
        expect(p.locator("#dialog .probe[open]").first).to_contain_text("4,800")
        shot("detail")
        click("close")
        click("handoff")
        text=p.locator("#ghDraft").input_value()
        assert "金額・料率差 2" in text and "修正案" in text and "SELECT o." not in text
        click("close")
        click("nav:history")
        click("detail:0")
        expect(p.locator("#dialog .probe[open]").first).to_contain_text("金額差 2件")
        click("close")
        click("detail:1")
        expect(p.locator("#dialog .probe[open]")).to_contain_text("期待 2件 / 実際 4件")
        click("close")
        click("nav:board")
        for w in [320,390,740,1024,1366]:
            p.set_viewport_size({"width":w,"height":768})
            assert p.evaluate("document.body.scrollWidth<=innerWidth"),w
        click("nav:sql")
        p.fill("#editor",good.replace("p.amount","o.order_amount"))
        click("exec")
        overall("金額差 2件")
        click("nav:sql")
        p.fill("#editor",good.rstrip(";")+" WHERE o.order_id IN ('O1','O2')")
        click("exec")
        overall("別の店舗・番号と決済順")
        for clause,description in [("p.amount >= 1000","少額の決済"),("p.amount < 1000000","1,001円と100万円")]:
            click("nav:sql")
            p.fill("#editor",good.rstrip(";")+" WHERE "+clause)
            click("exec")
            overall(description)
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
        click("nav:sql")
        p.fill("#editor","SELECT booking_id, CASE WHEN minutes_left=1441 THEN 0 ELSE 50 END FROM bookings")
        click("exec")
        overall("期限から離れた時刻")
        expect(p.locator(".overall")).to_contain_text("料率差 2件")
        p.set_viewport_size({"width":1380,"height":970})
        click("nav:copilot")
        has("2つの Copilot と使う")
        shot("guide")
        p.reload()
        board()
        click("nav:sql")
        p.fill("#editor","PRIVATE_RESPONSE\n```sql\n"+good+"\n```")
        click("exec")
        board()
        click("rules")
        p.select_option("#mode","same")
        click("apply")
        board()
        assert "sql" not in save()
        held=save(True)
        assert held["options"]["mode"]=="same" and held["sql"]==good and not held["selected"]
        restore(held)
        expect(p.locator("#editor")).to_have_value(good)
        has("未検証")
        p.reload()
        board()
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

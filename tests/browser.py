"""Run with python tests/browser.py from the repository. No external URLs."""
from pathlib import Path
import json
import sys
import threading
import tempfile
from playwright.sync_api import sync_playwright, expect
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from ruletrace.server import build
from ruletrace.cases import stamp
from review import review_example

def verify_ui(browser,url):
    pg=browser.new_page(viewport={"width":1440,"height":990},accept_downloads=True)
    pg.set_default_timeout(5000)
    pg.add_init_script("Object.defineProperty(navigator,'clipboard',{value:{writeText:async v=>window.testCopy=v}})")
    unexpected=[]
    pg.on('pageerror',lambda exc:unexpected.append(str(exc)))
    pg.on('request',lambda r:unexpected.append(r.url) if not r.url.startswith((url,'blob:')) else None)
    def click(act):
        pg.locator('button[data-act="'+act+'"]:visible').first.click()
    def has(text):
        expect(pg.locator('body')).to_contain_text(text)
    pg.goto(url)
    has('2件の差異')
    review_example(pg, portable=False)
    pg.screenshot(path='output/board.png',animations='disabled')
    click("segment:actual")
    assert pg.locator('.wires > svg > path').count()==2
    click("segment:expected")
    assert pg.locator('.wires > svg > path').count()==2
    click("segment:both")
    assert pg.locator('.wires > svg > path').count()==4
    click("inputs")
    has('00123')
    click("close")
    click("import")
    pg.locator("#notes").fill("決済の照合には受取店舗を使わない。")
    click("parse")
    expect(pg.locator("#dialogError")).to_contain_text("保留")
    pg.locator("#notes").fill("決済は注文店舗と注文番号で照合する。\n決済は受取店舗で照合する。\n確認不可 SECRET_927")
    click("parse")
    has("同じ会議に異なる条件")
    click("choose")
    has('確認する条件を選んでください')
    pg.locator('input[name=pick]').first.check()
    click("choose")
    click("apply")
    has("条件を選択済み")
    click("nav:sql")
    pg.locator('#editor').fill('DELETE FROM orders')
    click('exec')
    expect(pg.locator('#sqlError')).not_to_be_empty()
    click("reload-sql")
    expect(pg.locator("#suggest")).to_contain_text("order_store")
    pg.locator("#editor").fill(pg.locator("#suggest").inner_text().split(" AND ")[0])
    click("exec")
    has("追加検証で差異")
    expect(pg.locator(".overall")).to_contain_text("期待 2件 / 実際 4件")
    click("nav:sql")
    pg.locator("#editor").fill(pg.locator("#suggest").inner_text().replace("p.amount","4000"))
    click("exec")
    expect(pg.locator(".overall")).to_contain_text("金額差 2件")
    click("nav:sql")
    click("use")
    click("exec")
    has("データの対応関係")
    assert pg.locator('td .chip.green').count()==2
    click("filter")
    has("差異はありません")
    click("save")
    with pg.expect_download() as d:
        click("persist")
    body=Path(d.value.path()).read_text('utf-8')
    assert 'SECRET_927' not in body
    rec=json.loads(body)
    assert stamp(rec["case"])==rec["digest"]
    assert "SECRET_927" not in pg.evaluate("JSON.stringify(localStorage)")
    pg.reload()
    click("nav:tests")
    click('load:0')
    has("2件の差異")
    click("import")
    click("example")
    click("parse")
    pg.locator('input[name=pick]').last.check()
    click("choose")
    click("apply")
    has("キャンセル料の判定")
    expect(pg.locator('tbody tr')).to_have_count(4)
    has("24時間前")
    assert pg.locator('td .chip.red').count()==1
    click("nav:history")
    click("detail:0")
    has("履歴の詳細")
    click("close")
    click("nav:copilot")
    has("meeting_rules")
    click("import")
    pg.fill("#notes","予約の48時間前まで無料、以降25%。")
    click("parse")
    click("choose")
    click("apply")
    expect(pg.locator(".meeting")).to_contain_text("48時間")
    click("nav:copilot")
    click("copy-prompt")
    args=json.loads(pg.evaluate("window.testCopy").splitlines()[-1])
    assert args==dict(kind="cancel",rule="inclusive",hours=48,fee=25,mode="any",sql_path="ruletrace/samples/cancel.sql")
    click("nav:board")
    click("import")
    pg.locator('#file').set_input_files(dict(name="graph.json",mimeType="application/json",
        buffer=json.dumps({"meetingNotes":[{"text":"決済は注文店舗で照合する。"}]}).encode()))
    expect(pg.locator('#notes')).not_to_be_empty()
    click("parse")
    click("choose")
    pg.select_option('#mode','same')
    click("apply")
    has("差なし")
    assert not pg.locator('.wires').count()
    with pg.expect_download() as q:
        click('question')
    assert '必ず同じ' in Path(q.value.path()).read_text('utf-8')
    click("save")
    with pg.expect_download() as constraint:
        click("persist")
    pending=json.loads(Path(constraint.value.path()).read_text("utf-8"))
    assert pending['answer']=='impossible' and 'reason' in pending['case']
    pg.reload()
    click("nav:tests")
    click("load:0")
    has("差なし")
    click('rules')
    expect(pg.locator('#mode')).to_have_value('same')
    pg.select_option('#mode','any')
    click('apply')
    has("2件の差異")
    click('rules')
    pg.locator('#dialog summary').click()
    pg.locator("#manualPairs").check()
    pg.select_option('#pair0','1')
    pg.select_option('#pair1','1')
    click('apply')
    has("同じ決済は複数の注文")
    pg.select_option('#pair1','0')
    click('apply')
    has("O2 → 対応なし")
    pg.reload()
    expect(pg.locator('.overall')).to_be_visible()
    click("nav:sql")
    correct=pg.locator("#suggest").inner_text().strip()
    pg.fill("#editor",correct.rstrip(";")+" WHERE p.amount >= 5000")
    click("exec")
    expect(pg.locator(".trials .miss")).to_have_count(1)
    expect(pg.locator(".trials .miss")).to_contain_text("4,999")
    click("nav:copilot")
    assert "4999" not in pg.locator("#comparisonPrompt").inner_text()
    pg.check("#sharePoints")
    click("copy-prompt")
    args=json.loads(pg.evaluate("window.testCopy").splitlines()[-1])
    assert args["points"]==[dict(field="payment",value=4999)]
    click("nav:board")
    click("pin")
    with pg.expect_download() as d:click("persist")
    record=json.loads(Path(d.value.path()).read_text('utf-8'))
    assert record["case"]["format"]==2 and record["case"]["options"]["points"]==args["points"]
    expect(pg.locator(".trials .miss")).to_contain_text("保存済み")
    pg.reload()
    click("nav:tests")
    click("load:0")
    expect(pg.locator(".trials")).to_contain_text("保存済み")
    click("nav:sql")
    pg.fill("#editor",correct)
    click("exec")
    expect(pg.locator(".overall")).to_contain_text("全8例で一致")
    pg.set_viewport_size({"width":390,"height":844})
    pg.reload()
    has('2件の差異')
    pg.screenshot(path='output/mobile.png',full_page=True,animations='disabled')
    for width in [320,390,600,740,900,968,1120,1280]:
        pg.set_viewport_size({"width":width,"height":860})
        assert pg.evaluate("document.body.scrollWidth<=innerWidth"), width
    pg.set_viewport_size({"width":390,"height":844})
    click("menu")
    click("nav:sql")
    click("use")
    click("exec")
    has("データの対応関係")
    click("import")
    click("example")
    click("parse")
    has('決定事項の候補')
    assert not unexpected,unexpected
    pg.close()

def verify_pending_example(browser, url):
    with browser.new_context() as ctx:
        page = ctx.new_page()
        page.set_default_timeout(5000)
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))

        def click(action):
            page.locator(f'button[data-act="{action}"]:visible').first.click()

        def pause_next_inspection():
            page.evaluate("""() => {
              const originalFetch = window.fetch
              window.fetch = async (...args) => {
                const response = await originalFetch(...args)
                if (args[0] === '/api/inspect') {
                  window.fetch = originalFetch
                  await new Promise(done => {
                    window.resumeCheck = done
                    document.documentElement.dataset.inspection = 'waiting'
                  })
                }
                return response
              }
            }""")

        page.goto(url)
        toggle = page.locator('[data-act="switch-example"]')
        expect(toggle).to_be_visible()
        # A failed trial must leave the original comparison available for a retry.
        page.route("**/api/inspect", lambda route: route.fulfill(
            json={"state":"unknown", "message":"Example temporarily unavailable"}), times=1)
        click("switch-example")
        expect(page.locator("#exampleError")).to_contain_text("Example temporarily unavailable")
        expect(page.locator(".overall.failed")).to_contain_text("全7例中6例に差異")
        expect(toggle).to_be_enabled()
        click("switch-example")
        expect(page.locator(".review")).to_have_attribute("data-example","revised")
        pause_next_inspection()
        click("switch-example")
        expect(page.locator("html")).to_have_attribute("data-inspection","waiting")
        click("nav:sql")
        page.fill("#editor","SELECT 'draft'")
        page.evaluate("window.resumeCheck()")
        expect(page.locator("#editor")).to_have_value("SELECT 'draft'")
        click("nav:board")
        expect(toggle).to_have_count(0)
        expect(page.locator(".overall")).to_have_count(0)
        page.reload()
        expect(toggle).to_be_visible()
        pause_next_inspection()
        click("import")
        page.fill("#notes","予約の48時間前まで無料、以降25%。")
        click("parse")
        click("choose")
        click("apply")
        expect(page.locator("html")).to_have_attribute("data-inspection","waiting")
        expect(toggle).to_have_count(0)
        expect(page.locator(".loading")).to_be_visible()
        page.evaluate("window.resumeCheck()")
        expect(page.locator("h1")).to_have_text("キャンセル料の判定")
        expect(page.locator(".meeting")).to_contain_text("48時間")
        expect(page.locator("#main")).not_to_contain_text("返金先")
        page.reload()
        expect(toggle).to_be_visible()
        click("nav:sql")
        page.fill("#editor","SELECT 'old draft'")
        pause_next_inspection()
        click("reload-sql")
        expect(page.locator("html")).to_have_attribute("data-inspection","waiting")
        expect(page.locator(".loading")).to_be_visible()
        expect(page.locator("#editor")).to_have_count(0)
        expect(page.locator('[data-act="exec"]')).to_have_count(0)
        page.evaluate("window.resumeCheck()")
        expect(page.locator("#editor")).to_have_value(
            (ROOT/"ruletrace/samples/orders.sql").read_text("utf-8"))
        expect(page.locator('[data-act="exec"]')).to_be_enabled()
        assert not errors, errors


def verify_concurrent_drafts(browser, url):
    with browser.new_context() as ctx:
        errors=[]
        def open_tab():
            page=ctx.new_page()
            page.set_default_timeout(6000)
            page.on("pageerror",lambda exc:errors.append(str(exc)))
            page.goto(url)
            expect(page.locator(".canvas")).to_be_visible()
            return page

        def go(page,act):
            page.locator('button[data-act="'+act+'"]:visible').first.click()

        def save(page,name):
            go(page,"save")
            page.fill("#testName",name)
            page.uncheck("#toFile")
            go(page,"persist")
            expect(page.locator("#dialog")).not_to_be_visible()

        first,second=open_tab(),open_tab()
        save(first,"Draft A")
        save(second,"Draft B")
        for page in (first,second):
            go(page,"nav:tests")
            expect(page.locator(".item")).to_have_count(2)
            expect(page.locator("#main")).to_contain_text("Draft A")
            expect(page.locator("#main")).to_contain_text("Draft B")
        second.once("dialog",lambda dlg:dlg.accept())
        go(second,"delete:1")
        expect(first.locator(".item")).to_have_count(1)
        expect(first.locator("#main")).not_to_contain_text("Draft A")
        go(first,"nav:board")
        save(first,"Draft C")
        expect(second.locator(".item")).to_have_count(2)
        expect(second.locator("#main")).not_to_contain_text("Draft A")
        go(first,"nav:sql")
        go(first,"use")
        correct=first.input_value("#editor")
        go(first,"exec")
        expect(first.locator(".overall.matched")).to_be_visible()
        go(first,"nav:sql")
        draft=correct.strip().rstrip(";")+" WHERE p.amount NOT IN (1739, 2199)"
        first.fill("#editor",draft)
        go(first,"nav:board")
        expect(first.locator(".overall.matched")).to_have_count(0)
        go(first,"nav:sql")
        expect(first.locator("#editor")).to_have_value(draft)
        go(first,"lang")
        expect(first.locator("#editor")).to_have_value(draft)
        go(first,"exec")
        expect(first.locator(".trials .miss")).to_have_count(2)
        go(first,"nav:sql")
        go(first,"use")
        go(first,"nav:board")
        expect(first.locator(".overall.matched")).to_have_count(0)
        go(first,"nav:sql")
        expect(first.locator("#editor")).to_have_value(correct)
        # Keep an edit made while an older response is still outstanding.
        first.evaluate("""() => {
            const nativeFetch=window.fetch
            window.fetch=async (...args)=>{
              const response=await nativeFetch(...args)
              if(args[0]==='/api/inspect')await new Promise(done=>{
                window.unblock=done
                document.documentElement.dataset.inspection='paused'
              })
              return response
            }
        }""")
        go(first,"exec")
        # A DOM assertion is compatible with the application's strict script policy.
        expect(first.locator("html")).to_have_attribute("data-inspection","paused")
        first.fill("#editor",draft)
        first.evaluate("window.unblock()")
        expect(first.locator('[data-act="exec"]')).to_be_enabled()
        expect(first.locator("#editor")).to_have_value(draft)
        go(first,"nav:lab")
        go(first,"lab:run")
        expect(first.locator(".labCard.fail")).to_have_count(1)
        go(first,"lab:generate")
        go(first,"lab:run")
        expect(first.locator(".labCard.pass")).to_have_count(3)
        go(first,"lab:cases")
        go(first,"lab:run")
        expect(first.locator(".labCard.fail")).to_have_count(1)
        assert not errors,errors


if __name__=="__main__":
    with build(ROOT) as app, sync_playwright() as pw:
        threading.Thread(target=app.serve_forever,daemon=True).start()
        b=pw.chromium.launch()
        try:
            verify_ui(b,"http://"+app.address)
            verify_pending_example(b,"http://"+app.address)
            verify_concurrent_drafts(b,"http://"+app.address)
            print("Chromium UI checks passed")
        finally:
            b.close()
            app.shutdown()

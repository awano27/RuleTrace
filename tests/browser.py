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

if __name__=="__main__":
    with build(ROOT) as app, sync_playwright() as pw:
        threading.Thread(target=app.serve_forever,daemon=True).start()
        b=pw.chromium.launch()
        try:
            verify_ui(b,"http://"+app.address)
            print("Chromium UI checks passed")
        finally:
            b.close()
            app.shutdown()

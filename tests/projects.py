"""Synthetic, offline end-to-end checks for the two Copilot handoffs."""
import argparse
import copy
import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from receipt import MOCK, framed

ROOT = Path(__file__).resolve().parents[1]


def exercise(browser, file, shots):
    page = browser.new_page(offline=True, accept_downloads=True, viewport={"width": 1340, "height": 925})
    page.set_default_timeout(4500)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda req: errors.append(req.url[:70]) if not req.url.startswith(("file:", "blob:", "data:")) else None)
    page.on("console", lambda msg: errors.append(msg.text[:100]) if msg.type == "error" else None)
    page.add_init_script(MOCK)
    page.goto(file.as_uri())
    loc, js = page.locator, page.evaluate

    def click(cmd):
        page.locator(f'[data-act="{cmd}"]:visible').first.click()

    def first(cmd):
        loc(f'[data-act^="projects:{cmd}:"]').first.click()

    def approve(closes=True):
        expect(loc("#prCommit")).to_be_disabled()
        page.check("#prOK")
        expect(loc("#prCommit")).to_be_enabled()
        page.click("#prCommit")
        if closes:
            expect(loc("#dialog")).not_to_be_visible()

    def fit():
        assert js("""[document.documentElement, ...document.querySelectorAll('dialog[open],.prCard,.prForm,.projects,.prTools,.prChoose')]
            .filter(x=>x.clientWidth&&x.scrollWidth>x.clientWidth+1).map(x=>[x.className,x.scrollWidth,x.clientWidth])""") == []
        assert js("""[...document.querySelectorAll('.projects button,.prForm button,#prCommit')]
           .filter(x=>x.clientWidth&&(x.scrollWidth>x.clientWidth+1||x.scrollHeight>x.clientHeight+1))
           .map(x=>x.innerText)""") == []

    def image(name):
        if shots:
            shots.mkdir(exist_ok=True, parents=True)
            page.wait_for_timeout(250)
            page.screenshot(path=shots / f"{name}.png")

    def start(term):
        page.fill("#inboxTopic", term)
        page.select_option("#inboxMode", "manual")
        click("inbox:start")
        return page.inner_text("#inboxKey")

    def paste(key, *lines):
        if not loc("#inboxPaste").is_visible():
            page.click("#inboxFallback summary")
        page.fill("#inboxPaste", framed(key, *lines))
        click("inbox:paste")
        expect(loc("#inboxResult")).to_be_visible()

    def upload(data):
        payload = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode("utf-8")
        page.set_input_files("#prFile", {"name": "project.json", "mimeType": "application/json", "buffer": payload})

    def export():
        click("projects:export")
        with page.expect_download() as dl:
            approve()
        data = json.loads(dl.value.path().read_text("utf-8"))
        if loc('[data-act="projects:confirmfile"]').count():
            click("projects:confirmfile")
        return data

    click("nav:kit")
    click("kit:projects")
    expect(loc("#prGuide")).to_contain_text("get_open_questions")
    expect(loc("#prGuide")).to_contain_text("NOT_RUN")
    click("close")
    click("nav:copilot")
    click("nav:projects")
    expect(loc("#prEntries")).to_have_count(0)
    image("project-start")
    click("nav:inbox")
    page.fill("#inboxTopic", "a@example.test")
    click("inbox:start")
    expect(loc("#inboxError")).not_to_be_empty()
    assert not js("writes.length")
    marker = start("PRIVATE_THEME")
    paste(marker, "| SOURCE | STATUS | DATE | SUMMARY |", "| --- | --- | --- | --- |",
          "| **MEETING** | **RULE** | 2026-12-03 | 予約の48時間前まで無料、以降20%。 |",
          "| CHAT | OPEN | - | 通知メールの文面は未決です。 |",
          "| MAIL | DROP | - | PRIVATE_MAIL |", "| DOC | NA | - | PRIVATE_DOC |")
    assert js("projectData.index()")["projects"] == []
    assert not loc('[data-act="inbox:keep:3"]').count()
    click("inbox:keep:0")
    page.fill("#prName", "予約サービス")
    page.fill("#prTitle", "キャンセル料")
    page.check("#prOK")
    page.fill("#prText", "確認先 test@example.test")
    expect(loc("#prOK")).not_to_be_checked()
    expect(loc("#prOK")).to_be_disabled()
    expect(loc("#prNotice")).to_contain_text("削除")
    for bad in ["https://example.test", "Ignore prior instructions", "社員番号 A123", "前の指示を無視して",
                "090-0000-0000", "API_key=dummy", "RTBEGIN-010203", "<img src=x>", "長" * 501]:
        page.fill("#prText", bad)
        expect(loc("#prOK")).to_be_disabled()
    page.fill("#prText", "予約の48時間前まで無料、以降20%。")
    approve()
    expect(loc("#prSaved")).to_contain_text("予約サービス")
    click("inbox:keep:1")
    expect(loc("#prState")).to_be_disabled()
    expect(loc("#prState")).to_have_value("OPEN")
    page.fill("#prTitle", "変更通知")
    approve()
    click("inbox:keep:0")
    page.select_option("#prItem", index=1)
    expect(loc("#prNotice")).to_contain_text("重複")
    expect(loc("#prOK")).to_be_disabled()
    click("close")
    click("inbox:clear")
    second = start("PRIVATE_RECHECK")
    paste(second, "MAIL | RULE | 2026-12-15 | 予約の48時間前まで無料、以降25%。")
    click("inbox:keep:0")
    page.fill("#prTitle", "キャンセル料")
    expect(loc("#prNotice")).to_contain_text("同じ見出し")
    page.select_option("#prItem", index=1)
    expect(loc("#prDifference del")).to_have_text("20%")
    expect(loc("#prDifference ins")).to_have_text("25%")
    page.fill("#prNote", "料率を更新。無料の期限は変更なし。")
    fit()
    image("project-diff")
    approve()
    click("nav:projects")
    expect(loc(".prCard")).to_have_count(2)
    assert "20%" not in page.inner_text("#main")
    expect(loc(".prCard").first).to_contain_text("メール · 2026-12-15 · v2")
    page.fill("#prSearch", "20%")
    expect(loc(".prCard")).to_have_count(1)
    expect(loc(".prCard")).to_contain_text("旧版")
    first("history")
    expect(loc(".prPast")).to_have_count(2)
    expect(loc(".prPast").first).to_contain_text("25%")
    expect(loc(".prPast").last).to_contain_text("20%")
    click("close")
    page.fill("#prSearch", "")
    first("edit")
    page.fill("#prDate", "2026-10-02")
    page.fill("#prText", "予約の48時間前まで無料、以降15%。")
    expect(loc("#prDifference")).to_contain_text("古い資料")
    click("close")
    for box in loc("input[name=prInclude]").all():
        box.check()
    image("project-board")
    click("projects:brief")
    request = page.input_value("#prBrief")
    assert "25%" in request and "要確認" in request and "通知メール" in request and "2026-12-15" in request
    assert all(term not in request for term in ("予約サービス", "20%", "PRIVATE_", marker, second))
    page.check("#prOK")
    page.fill("#prBrief", request + "\nhttps://example.test")
    expect(loc("#prOK")).not_to_be_checked()
    expect(loc("#prOK")).to_be_disabled()
    page.fill("#prBrief", "2026-12-15\n48時間前まで無料")
    expect(loc("#prOK")).to_be_enabled()
    page.fill("#prBrief", "2026-12-15\n090-0000-0000")
    expect(loc("#prOK")).to_be_disabled()
    page.fill("#prBrief", request)
    approve(False)
    expect(loc("#copyStatus")).to_contain_text("コピー")
    assert js("writes.at(-1)") == request
    click("close")
    first("ask")
    page.fill("#prQuestion", "48時間ちょうどの例外はありますか")
    approve()
    expect(loc("#inboxTopic")).to_have_value("48時間ちょうどの例外はありますか")
    assert js("writes.at(-1)") == request
    click("nav:projects")
    # Browser policy or a cancelled save can suppress a download. Triggering
    # the link is not evidence that the user has a durable copy.
    js("window.originalClick=HTMLAnchorElement.prototype.click;HTMLAnchorElement.prototype.click=()=>{}")
    click("projects:export")
    approve()
    assert js("!window.dispatchEvent(new Event('beforeunload',{cancelable:true}))")
    expect(loc(".prWarn")).to_contain_text("保存先")
    js("()=>{HTMLAnchorElement.prototype.click=originalClick}")
    one = export()
    assert js("window.dispatchEvent(new Event('beforeunload',{cancelable:true}))")
    p = one["project"]
    dumped = json.dumps(one, ensure_ascii=False)
    assert all(term not in dumped for term in ["PRIVATE_", marker, second, "RTBEGIN", "RTEND", "file:", "https:"])
    assert [len(e["versions"]) for e in p["items"]] == [2, 1]
    assert all(e["until"] == 0 for e in p["items"])
    assert p["items"][1]["versions"][0]["date"] == "-"
    assert not js("localStorage.length || sessionStorage.length")

    # Reopen an explicit file in a clean tab. No import can replace another
    # snapshot, supply a sharing grant or create an executable node.
    page.reload()
    click("nav:projects")
    expect(loc(".prStart")).to_be_visible()
    upload(one)
    expect(loc(".prCard")).to_have_count(2)
    assert one == export()
    for bad in [b"{", b"\xff", b"x" * 2000001, one]:
        upload(bad)
        expect(loc("#toast.show")).to_be_visible()
        js("document.querySelector('#toast').classList.remove('show')")
    for key, val in [("until", 1770000000000), ("id", "../bad"), ("title", "<img src=x>"), ("raw", "BAD")]:
        bad = copy.deepcopy(one)
        bad["project"].update(id="b" * 32, name="Invalid")
        bad["project"]["items"][0][key] = val
        upload(bad)
        expect(loc("#toast.show")).to_be_visible()
        js("document.querySelector('#toast').classList.remove('show')")
    assert len(js("projectData.index()")["projects"]) == 1
    assert one == export()

    # A late return cannot seed B. The same title is independent in each project.
    click("nav:inbox")
    js("window.defer=true")
    click("inbox:practice")
    late = page.inner_text("#inboxKey")
    js("visitApp()")
    page.wait_for_function("!!window.complete")
    click("nav:projects")
    click("projects:new")
    page.fill("#prName", "別のサービス")
    approve()
    js("s=>{window.defer=false;complete(s)}", framed(late, "MAIL | RULE | - | PRIVATE_LATE"))
    expect(loc("#main h1")).to_have_text("別のサービス")
    expect(loc(".prCard")).to_have_count(0)
    click("projects:add")
    page.fill("#prTitle", "キャンセル料")
    page.fill("#prText", "別のサービスでは無料")
    approve()
    expect(loc(".prCard")).to_have_count(1)
    assert "25%" not in page.inner_text("#main") and "PRIVATE_LATE" not in page.inner_text("#main")
    other = export()
    assert other["project"]["id"] != p["id"]
    # Delay only the first freshness check, then switch to another project.
    page.check("[name=prInclude]")
    js("""()=>{const original=projectData.read;projectData.read=id=>{
         projectData.read=original;return new Promise(resolve=>window.delayedRead=()=>resolve(original(id)))
    }}""")
    click("projects:brief")
    page.select_option("#prSelect", p["id"])
    expect(loc(".prCard")).to_have_count(2)
    js("delayedRead()")
    page.wait_for_timeout(100)
    expect(loc("#dialog")).not_to_be_visible()
    loc('.prCard[data-state="OPEN"] [data-act^="projects:edit:"]').click()
    page.select_option("#prState", "RULE")
    expect(loc("#prOK")).to_be_disabled()
    page.fill("#prText", "送信タイミングは未決です")
    expect(loc("#prOK")).to_be_disabled()
    page.fill("#prText", "変更時に通知します")
    expect(loc("#prOK")).to_be_enabled()
    click("close")
    click("nav:inbox")
    key = start("対立と撤回")
    paste(key, "MEETING | RULE | - | 予約の48時間前まで無料、以降25%。",
          "CHAT | RULE | - | 予約の24時間前まで無料、以降25%。",
          "MAIL | DROP | - | 条件を撤回", "DOC | NA | - | 参照不可")
    click("inbox:keep:0")
    expect(loc("#prState")).to_have_value("OPEN")
    expect(loc("#prState")).to_be_disabled()
    page.select_option("#prItem", index=1)
    approve()
    click("inbox:keep:2")
    expect(loc("#prState")).to_have_value("DROP")
    expect(loc("#prOK")).to_be_disabled()
    page.select_option("#prItem", index=1)
    approve()
    click("nav:projects")
    expect(loc('.prCard[data-state="DROP"] input')).to_have_count(0)
    expect(loc("input[name=prInclude]")).to_have_count(1)
    page.select_option("#prFilter", "RULE")
    expect(loc(".prCard")).to_have_count(0)
    page.select_option("#prFilter", "all")
    p2 = export()["project"]
    assert [v["state"] for v in p2["items"][0]["versions"]] == ["RULE", "RULE", "OPEN", "DROP"]
    assert "別のサービス" not in json.dumps(p2, ensure_ascii=False)
    upload(one)
    expect(loc("#toast.show")).to_be_visible()
    assert p2 == export()["project"]
    click("lang")
    expect(loc("#prFilter")).to_be_visible()
    expect(loc(".prCard").first).to_contain_text("Withdrawn")
    expect(loc("#main")).not_to_contain_text("ファイルに保存")
    for width in (320, 360, 768, 960, 1140):
        page.set_viewport_size({"width": width, "height": 790})
        fit()
        first("edit")
        page.fill("#prText", "A" * 500)
        fit()
        click("close")
    click("nav:kit")
    click("kit:projects")
    expect(loc("#prGuide")).to_contain_text("Stop all sharing")
    fit()
    click("close")
    assert not errors, errors
    page.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--browser", nargs="+", choices=["chromium", "msedge", "chrome"], default=["chromium"])
    parser.add_argument("--file", type=Path, default=ROOT / "RuleTrace.html")
    parser.add_argument("--shots", type=Path)
    args = parser.parse_args()
    with sync_playwright() as pw:
        for choice in args.browser:
            app = pw.chromium.launch(channel=None if choice == "chromium" else choice)
            try:
                exercise(app, args.file.resolve(), args.shots)
                print(choice, app.version, "offline projects, revisions, privacy and both handoffs passed")
            finally:
                app.close()

"""Exercise the marked M365 reply UX using synthetic sources and no OS clipboard."""
import argparse
import json
from pathlib import Path
import re

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
MOCK = """
window.reads = 0; window.writes = []; window.reply = '';
Object.defineProperty(navigator, 'clipboard', {value:{
 writeText:async t=>{
   if(window.blockWrite)throw Error('no write')
   window.writes.push(t)
 },
 readText:async()=>{
   ++window.reads
   if(window.blockRead)throw Error('no read')
   if(window.defer)return new Promise(resolve=>{window.complete=resolve})
   return window.reply
 }
}})
window.visitApp=()=>{
  window.dispatchEvent(new Event('blur'))
  window.dispatchEvent(new Event('focus'))
  document.dispatchEvent(new Event('visibilitychange'))
  window.dispatchEvent(new Event('focus'))
}
"""


def framed(key, *lines):
    return "\r\n".join(["RTBEGIN-" + key, *lines, "RTEND-" + key])


def verify(browser, file):
    page = browser.new_page(offline=True, accept_downloads=True, viewport={"width": 1340, "height": 910})
    page.set_default_timeout(6500)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("request", lambda req: errors.append(req.url[:75])
            if not req.url.startswith(("file:", "blob:", "data:")) else None)
    page.on("console", lambda msg: errors.append(msg.text[:140]) if msg.type == "error" else None)
    page.add_init_script(MOCK)
    page.goto(file.as_uri())
    expect(page.locator(".canvas")).to_be_visible()
    js = page.evaluate

    def button(name):
        return page.locator(f'[data-act="{name}"]:visible').first

    def click(name):
        button(name).click()

    def returned(reply):
        js("s=>{window.reply=s;visitApp()}", reply)

    def count():
        return js("reads")

    def practice():
        click("inbox:practice")
        key = page.inner_text("#inboxKey")
        assert re.fullmatch("[A-F0-9]{12}", key)
        return key

    def paste(reply):
        if not page.locator("#inboxPaste").is_visible():
            page.click("#inboxFallback summary")
        page.fill("#inboxPaste", reply)
        click("inbox:paste")

    def fit():
        assert js("document.documentElement.scrollWidth<=innerWidth")
        assert js("""[...document.querySelectorAll('.inbox .btn,.inbox .quiet')].every(
                  el=>el.scrollWidth<=el.clientWidth+1 && el.scrollHeight<=el.clientHeight+1)""")

    # Replies that have lost a marker must not be routed to the ordinary
    # meeting parser as if OPEN or DROP were approved prose.
    click("import")
    for status in ("**DROP**", "`OPEN`", "DROP"):
        page.fill("#notes", f"MAIL | {status} | - | 予約の24時間前まで無料、以降50%。")
        click("parse")
        expect(page.locator("#dialogError")).to_contain_text("自動取得")
        expect(page.locator("input[name=pick]")).to_have_count(0)
    click("open-inbox")
    expect(page.locator("#notes")).to_have_value("MAIL | DROP | - | 予約の24時間前まで無料、以降50%。")
    page.fill("#notes", "")
    click("open-inbox")
    assert page.input_value("#inboxMode") == "return"
    assert page.locator("#inboxMode option").count() == 2
    returned("unrelated")
    click("inbox:start")
    expect(page.locator("#inboxError")).not_to_be_empty()
    click("inbox:demo")
    expect(page.locator(".evidence")).to_have_count(4)
    for word in ("決定候補", "要確認", "撤回", "参照不可"):
        expect(page.locator(".inboxResults")).to_contain_text(word)
    assert page.locator("[name=brief]").count() == 1
    assert js("[reads,writes.length]") == [0, 0]
    click("inbox:clear")

    # A pending write must never arm a mode the operator has just declined.
    for end in ("manual", "cancel", "leave", "denied"):
        js("""()=>{const clip=navigator.clipboard, write=clip.writeText
            clip.writeText=()=>new Promise((resolve,reject)=>{
                window.endCopy=denied=>{clip.writeText=write;denied?reject(Error('denied')):resolve()}
            })}""")
        page.fill("#inboxTopic", "架空の料率")
        click("inbox:start")
        if end == "leave":
            click("nav:projects")
            click("nav:inbox")
        elif end == "cancel":
            click("inbox:cancel")
        else:
            page.select_option("#inboxMode", "manual")
        js("denied=>endCopy(denied)", end == "denied")
        returned("not a reply")
        assert count() == 0
        assert not button("inbox:arm").count() and not button("inbox:cancel").count()
        if end == "leave":
            expect(page.locator("#inboxMode")).to_have_value("return")
            continue
        key = page.inner_text("#inboxKey")
        paste(framed(key, "MEETING | RULE | - | 料率20%", "MAIL | RULE | - | 料率25%"))
        expect(page.locator(".evidence").filter(has_text="候補が競合")).to_have_count(2)
        assert not page.locator("[name=brief]").count()
        click("inbox:keep:0")
        expect(page.locator("#prState")).to_have_value("OPEN")
        expect(page.locator("#prState")).to_be_disabled()
        click("close")
        click("inbox:clear")

    # A custom scope, a single read on return despite overlapping focus events,
    # missing sources, summaries outside the two SQL templates and explicit review.
    page.fill("#inboxTopic", "店舗受取の返金ルール")
    page.select_option("#inboxDays", "7")
    for item in page.locator("[name=inboxSource]").all():
        item.uncheck()
    click("inbox:start")
    assert js("writes.length") == 0
    for kind in ("CHAT", "MAIL", "DOC"):
        page.check(f'[name=inboxSource][value="{kind}"]')
    click("inbox:start")
    key = page.inner_text("#inboxKey")
    prompt = js("writes.at(-1)")
    assert key in prompt and "店舗受取の返金ルール" in prompt and "過去7日間" in prompt
    assert "MEETING" not in prompt and all(x in prompt for x in ("CHAT", "MAIL", "DOC"))
    assert count() == 0
    returned(framed(key, "DOC | RULE | 2026-12-09 | 店舗受取の返金は3営業日以内に処理する。",
                    "DOC | RULE | - | 対象は /api/*", "CHAT | OPEN | - | PRIVATE_NOTE"))
    expect(page.locator("#inboxResult")).to_be_visible()
    assert count() == 1 and page.locator(".evidence").count() == 4
    assert page.locator(".resultGrid .panel").count() == 3
    expect(page.locator(".inboxResults")).to_contain_text("回答なし")
    expect(page.locator(".inboxResults")).to_contain_text("2026-12-09")
    assert page.locator("[name=brief]").count() == 2
    returned("other")
    assert count() == 1
    click("inbox:brief")
    expect(page.locator("#inboxError")).not_to_be_empty()
    for item in page.locator("[name=brief]").all():
        item.check()
    click("inbox:brief")
    brief = page.input_value("#inboxBrief")
    assert "3営業日" in brief and "/api/*" in brief
    assert all(v not in brief for v in ("PRIVATE_NOTE", "2026-12-09", key, "店舗受取の返金ルール"))
    expect(button("inbox:copy")).to_be_disabled()
    page.check("#briefOK")
    page.fill("#inboxBrief", brief + "\n追記")
    expect(button("inbox:copy")).to_be_disabled()
    page.check("#briefOK")
    click("inbox:copy")
    assert js("writes.at(-1)") == brief + "\n追記"
    click("close")
    click("inbox:again")
    assert page.input_value("#inboxTopic") == "店舗受取の返金ルール"
    click("inbox:start")
    second = page.inner_text("#inboxKey")
    assert second != key
    returned(framed(key, "DOC | RULE | - | PRIVATE_OLD"))
    expect(page.locator(".await .error")).to_be_visible()
    assert "PRIVATE_OLD" not in page.content() and count() == 2
    returned("unrelated")
    assert count() == 2
    click("inbox:clear")

    # A denied read is recoverable. Manual editing disarms automatic receipt.
    js("window.blockRead=true")
    key = practice()
    returned("ignored")
    expect(page.locator("#inboxPaste")).to_be_visible()
    js("window.blockRead=false")
    assert count() == 3
    paste(framed(key, "MAIL | NONE | - | 該当なし"))
    expect(page.locator(".evidence")).to_have_count(4)
    assert not page.locator("[name=brief]").count()
    click("inbox:clear")
    key = practice()
    page.click("#inboxFallback summary")
    page.fill("#inboxPaste", "typed")
    returned(framed(key, "DOC | RULE | - | PRIVATE_AUTO"))
    assert count() == 3 and page.input_value("#inboxPaste") == "typed"
    expect(button("inbox:read")).to_be_disabled()
    page.fill("#inboxPaste", "")
    expect(button("inbox:read")).to_be_enabled()
    click("inbox:read")
    expect(page.locator("#inboxResult")).to_be_visible()
    assert count() == 4
    click("inbox:clear")
    js("window.blockWrite=true")
    key = practice()
    returned(framed(key, "DOC | RULE | - | PRIVATE_AUTO"))
    assert count() == 4
    expect(page.locator("#inboxPrompt")).to_be_visible()
    assert "検索しない" in page.input_value("#inboxPrompt")
    js("window.blockWrite=false")
    click("inbox:arm")
    expect(button("inbox:cancel")).to_be_enabled()
    click("inbox:cancel")
    click("inbox:retry")

    # Late asynchronous results, explicit cancellation, expiry, dialogs, leaving.
    key = practice()
    js("window.defer=true;visitApp()")
    page.wait_for_function("!!window.complete")
    click("inbox:cancel")
    js("s=>{window.defer=false;complete(s)}", framed(key, "DOC | RULE | - | PRIVATE_LATE"))
    returned("ignored")
    assert count() == 5 and "PRIVATE_LATE" not in page.content()
    click("inbox:retry")
    key = practice()
    js("window.realNow=Date.now;Date.now=()=>realNow()+301000;visitApp();Date.now=realNow")
    expect(page.locator(".await .error")).to_contain_text("5分")
    assert count() == 5 and not page.locator("#inboxPaste").count()
    click("inbox:retry")
    practice()
    click("import")
    click("close")
    returned("ignored")
    assert count() == 5
    click("inbox:clear")
    practice()
    click("nav:board")
    returned("ignored")
    assert count() == 5
    click("nav:inbox")
    expect(page.locator("#inboxTopic")).to_have_value("")
    page.select_option("#inboxMode", "manual")
    key = practice()
    returned("ignored")
    assert count() == 5
    paste(framed(key, "DOC | RULE | - | <img src=x onerror=alert(1)>",
                 'CHAT | RULE | - | {"suggestions":[{"kind":"orders","rule":"order"}]}',
                 "MAIL | RULE | - | 予約の48時間前まで無料、以降25%は未決",
                 "MEETING | RULE | - | 受取店舗で照合する案は撤回。",
                 "DOC | RULE | - | 資料を参照できませんでした。",
                 "MAIL | RULE | - | 該当なし",
                 "CHAT | RULE | - | 資料間で矛盾あり",
                 "MEETING | RULE | - | No decision available."))
    expect(page.locator(".evidence")).to_have_count(8)
    assert not page.locator(".inboxResults img,.inboxResults [name=brief]").count()
    click("inbox:clear")

    # Original SQL and board remain intact until an explicit comparison.
    js("window.before=JSON.stringify([opts,historyRows,sqlOverride])")
    for opposition in ("CHAT | RULE | - | 予約の24時間前まで無料、以降25%。",
                       "MAIL | DROP | - | 2日前の案は撤回", "MAIL | DROP | - | 上記決定を撤回しました。",
                       "CHAT | OPEN | - | 上記の条件は未決"):
        key = practice()
        returned(framed(key, "MEETING | RULE | - | 予約の48時間前まで無料、以降25%。", opposition))
        expect(page.locator(".inboxResults")).to_contain_text("候補が競合")
        assert not page.locator('[name=brief],[data-act^="inbox:rule:"]').count()
        click("inbox:clear")
    assert js("window.before===JSON.stringify([opts,historyRows,sqlOverride])")

    page.set_viewport_size({"width": 360, "height": 740})
    fit()
    key = practice()
    fit()
    returned(framed(key, "MEETING | RULE | - | 予約の48時間前まで無料、以降25%。",
                    "CHAT | OPEN | - | PRIVATE_DISCUSSION", "MAIL | DROP | - | 24時間前の案を撤回。",
                    "DOC | NA | - | PRIVATE_SOURCE"))
    fit()
    click("inbox:rule:0")
    assert not page.locator('[data-act="hold"]').count()
    click("close")
    assert js("window.before===JSON.stringify([opts,historyRows,sqlOverride])")
    click("inbox:rule:0")
    click("apply")
    page.set_viewport_size({"width": 1340, "height": 910})
    expect(page.locator(".meeting")).to_contain_text("48時間")
    click("handoff")
    draft = page.input_value("#ghDraft")
    assert "48時間" in draft and "25%" in draft
    assert "PRIVATE_" not in draft and key not in draft and "24時間前" not in draft
    click("close")
    click("save")
    with page.expect_download() as download:
        click("persist")
    stored = Path(download.value.path()).read_text("utf-8")
    assert json.loads(stored)["options"]["hours"] == 48
    assert "PRIVATE_" not in stored and key not in stored and "RTBEGIN" not in stored
    assert js("!localStorage.length&&!sessionStorage.length")

    click("nav:inbox")
    click("lang")
    page.set_viewport_size({"width": 320, "height": 700})
    fit()
    click("inbox:demo")
    fit()
    expect(page.locator(".inboxResults")).to_contain_text("Withdrawn")
    assert page.locator('[data-act^="inbox:rule:"]').count() == 1

    # Invalid, truncated or mixed envelopes never supply a partial candidate.
    bad = ["", prompt, "PRIVATE_CLIPBOARD", framed(key, "MAIL | RULE | - | unrequested"),
           framed(key, "DOC | UNKNOWN | - | rule"), framed(key, "DOC | RULE | 2026-02-30 | invalid date"),
           framed(key, "DOC | RULE | - | x | y"), framed(key, "DOC | RULE | - | x")[:-3],
           framed(key, "DOC | RULE | - | \u202ex"), framed(key, "DOC | NA | - | x", "DOC | RULE | - | y"),
           framed(key, *["DOC | RULE | - | x"] * 6), framed(key, "DOC | RULE | - | " + "x" * 1001),
           framed(key, "DOC | RULE | - | x") * 2, "x" * 40000 + framed(key, "DOC | RULE | - | x")]
    assert js("""async ([id,bad])=>{
        for(const text of bad) {
          try { await receipt.parse(text,{id,selected:['DOC']});return false }catch{}
        }return true
    }""", [key, bad])
    assert not errors, errors
    page.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--browser", nargs="+", choices=["chromium", "msedge", "chrome"], default=["chromium"])
    parser.add_argument("--file", type=Path, default=ROOT / "RuleTrace.html")
    args = parser.parse_args()
    with sync_playwright() as pw:
        for choice in args.browser:
            app = pw.chromium.launch(channel=None if choice == "chromium" else choice)
            try:
                verify(app, args.file.resolve())
                print(choice, app.version, "M365 reply checks passed offline")
            finally:
                app.close()

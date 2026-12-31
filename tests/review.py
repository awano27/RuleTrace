"""The opening review must exercise the real SQL engine in both UIs."""
import json
from pathlib import Path

from playwright.sync_api import expect


ROOT = Path(__file__).resolve().parents[1]


def review_example(page, *, portable):
    def click(name):
        page.locator(f'button[data-act="{name}"]:visible').first.click()

    def verify(revised):
        expect(page.locator(".review")).to_have_attribute("data-example", "revised" if revised else "original")
        expect(page.locator(".reviewTitle h1")).to_contain_text("8,000")
        expect(page.locator(".pairMap .summary")).to_contain_text("8,000")
        expect(page.locator(".xpoint")).to_have_count(0 if revised else 1)
        expect(page.locator(".overall")).to_contain_text("全7例で一致" if revised else "全7例中6例に差異")
        expect(page.locator("td .chip.green" if revised else "td .chip.red")).to_have_count(2)
        for i, payment in enumerate(["P1", "P2"]):
            cells = page.locator("tbody tr").nth(i).locator("td")
            expect(cells.nth(1)).to_contain_text(payment)
            expect(cells.nth(2)).to_contain_text(payment if revised else ["P2", "P1"][i])
        expect(page.locator(".finding h3")).to_contain_text("P1")
        if not revised:
            expect(page.locator(".finding h3")).to_contain_text("P2")

    toggle = page.locator('[data-act="switch-example"]')
    verify(False)
    click("help")
    destinations = ["board", "sql", "lab", "tests", "copilot"]
    if portable:
        destinations = ["inbox", "projects", *destinations]
    buttons = page.locator(".goals button")
    expect(buttons).to_have_count(len(destinations))
    assert buttons.evaluate_all("links => links.map(el => el.dataset.act)") == [
        "guide:" + destination for destination in destinations
    ]
    click("guide:lab")
    expect(page.locator("#lab-limit")).to_have_value("5000")
    click("help")
    click("guide:board")
    verify(False)
    expect(toggle).to_have_accessible_name("修正案を試す")
    toggle.focus()
    page.keyboard.press("Enter")
    verify(True)
    expect(toggle).to_be_focused()
    expect(toggle).to_have_accessible_name("修正前に戻す")
    click("probes")
    expect(page.locator("#dialog .probe")).to_have_count(6)
    expect(page.locator("#dialog .probe .red")).to_have_count(0)
    click("close")
    click("lang")
    expect(toggle).to_have_accessible_name("Show original")
    expect(page.locator(".overall")).to_contain_text("All 7 matched")
    click("help")
    expect(page.locator(".goals")).to_contain_text("Check for a regression")
    click("close")
    click("lang")
    if portable:
        click("handoff")
        prompt = page.input_value("#ghDraft")
        assert "見本SQLの修正案" in prompt and "実際のコードは未検証" in prompt
        click("close")
    page.locator('.reviewTitle [data-act="nav:sql"]').click()
    fixed = (ROOT / "examples/fixed.sql").read_text("utf-8").strip()
    assert page.input_value("#editor").strip() == fixed
    click("nav:board")
    click("switch-example")
    verify(False)
    click("nav:history")
    expect(page.locator(".item")).to_have_count(3)
    expect(page.locator(".item").nth(1)).to_contain_text("見本の修正案")
    click("nav:sql")
    original = (ROOT / "ruletrace/samples/orders.sql").read_text("utf-8").strip()
    assert page.input_value("#editor").strip() == original
    # A draft and even pasted text identical to the original must stay user-owned.
    page.fill("#editor", original + "\n\n")
    click("nav:board")
    expect(toggle).to_have_count(0)
    expect(page.locator(".overall")).to_have_count(0)
    click("nav:sql")
    assert page.input_value("#editor") == original + "\n\n"
    click("exec")
    expect(page.locator(".overall")).to_contain_text("全7例中6例に差異")
    expect(toggle).to_have_count(0)
    page.reload()
    verify(False)
    click("switch-example")
    verify(True)
    click("nav:sql")
    click("exec")
    expect(page.locator(".hgroup .meta")).to_contain_text("見本の修正案")
    click("rules")
    click("apply")
    expect(page.locator(".meeting .kicker")).to_contain_text("選択した条件")
    expect(page.locator(".hgroup .meta")).to_contain_text("見本の修正案")
    if portable:
        click("handoff")
        prompt = page.input_value("#ghDraft")
        assert "現行の挙動" in prompt and "実際のコードは未検証" in prompt
        assert "貼り付けたSQL" not in prompt and "回帰テスト案" not in prompt
        click("close")
        click("save")
        expect(page.locator("#storeSql")).not_to_be_checked()
        with page.expect_download() as omitted:
            click("persist")
        record = json.loads(omitted.value.path().read_text("utf-8"))
        assert "sql" not in record and "generated" not in record
        click("save")
        page.check("#storeSql")
        with page.expect_download() as exported:
            click("persist")
        record = json.loads(exported.value.path().read_text("utf-8"))
        assert record["sql"] == fixed and record["generated"] == "review"
        click("nav:tests")
        page.locator("#jsonFile").set_input_files({
            "name":"test.json", "mimeType":"application/json", "buffer":json.dumps(record).encode()})
        click("restore-go")
        expect(page.locator("#sqlError")).to_contain_text("未検証")
        click("exec")
        expect(page.locator(".hgroup .meta")).to_contain_text("見本の修正案")
    click("rules")
    click("hold")
    expect(page.locator(".overall.partial")).to_contain_text("条件を保留中")
    expect(page.locator(".overall.matched")).to_have_count(0)
    expect(toggle).to_have_count(0)
    click("nav:history")
    expect(page.locator(".item").first).to_contain_text("見本の修正案")
    expect(page.locator(".item .chip").first).to_have_text("保留")
    click("nav:board")
    click("rules")
    page.select_option("#mode", "any")
    click("apply")
    expect(page.locator(".overall.matched")).to_be_visible()
    click("nav:sql")
    page.fill("#editor", fixed + "\n")
    click("exec")
    expect(page.locator(".hgroup .meta")).to_contain_text("入力SQL")
    if portable:
        click("handoff")
        prompt = page.input_value("#ghDraft")
        assert "貼り付けたSQLは架空例で一致" in prompt and "回帰テスト案" in prompt
        click("close")
        click("nav:sql")
        click("use")
        click("exec")
        expect(page.locator(".hgroup .meta")).to_contain_text("条件から作ったSQL案")
        click("handoff")
        assert "実際のコードは未検証" in page.input_value("#ghDraft")
        click("close")
        click("save")
        page.check("#storeSql")
        with page.expect_download() as generated:
            click("persist")
        record = json.loads(generated.value.path().read_text("utf-8"))
        assert record["generated"] == {"rule":"order"}
        for altered in (False, True):
            if altered:
                record["sql"] = original
            click("nav:tests")
            page.locator("#jsonFile").set_input_files({
                "name":"proposal.json", "mimeType":"application/json", "buffer":json.dumps(record).encode()})
            click("restore-go")
            expect(page.locator("#sqlError")).to_contain_text("未検証")
            click("exec")
            expect(page.locator(".hgroup .meta")).to_contain_text("入力SQL" if altered else "条件から作ったSQL案")
            click("handoff")
            prompt = page.input_value("#ghDraft")
            if altered:
                assert "貼り付けたSQLは架空例と一致しませんでした" in prompt
            else:
                assert "実際のコードは未検証" in prompt and "現行の挙動" in prompt
            click("close")
    page.reload()
    verify(False)

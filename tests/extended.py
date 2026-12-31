"""Cross-runtime contract and new portable flows with synthetic offline inputs."""
import argparse
import json
import re
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from review import review_example

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "tests"


def vectors(page):
    conditions = json.loads((DATA / "conditions.json").read_text("utf-8"))
    decisions = json.loads((DATA / "decisions.json").read_text("utf-8"))
    sample = (ROOT / "examples" / "fixed.sql").read_text("utf-8").strip().rstrip(";")
    checks = page.evaluate("""async ([cases,sql])=>{
      let results=[]
      for(const [expression] of cases){
        const r=await portableEngine.api('inspect',{options:{kind:'orders',rule:'order'},sql:sql+' WHERE '+expression})
        results.push([r.analysis.terms.map(t=>t.limit),r.analysis.partial,r.analysis.truncated])
      }
      return results
    }""", [conditions, sample])
    for (expr, points, partial), result in zip(conditions, checks, strict=True):
        assert result == [points, partial, "1,2,3,4,5" in expr], (expr, result)
    checks = page.evaluate("""async notes=>Promise.all(notes.map(async ([text])=>{
      const {suggestions,pending}=await portableEngine.api('meeting',{source:'manual',text})
      return [suggestions.map(s=>s.kind==='cancel'?[s.rule,s.hours,s.fee].join('/'):s.rule),pending,suggestions.map(s=>s.conflict)]
    }))""", decisions)
    for (text, expected), (actual, pending, conflicts) in zip(decisions, checks, strict=True):
        assert actual == expected, (text, actual)
        assert expected or pending, text
        if set(expected) == {"order", "pickup"}:
            assert all(conflicts), text


def click(p, action):
    p.locator('button[data-act="' + action + '"]:visible').first.click()


def download(p, action):
    with p.expect_download() as result:
        click(p, action)
    return json.loads(Path(result.value.path()).read_text("utf-8"))


def file_json(locator, obj):
    locator.set_input_files({"name":"example.json", "mimeType":"application/json",
                             "buffer":json.dumps(obj, ensure_ascii=False).encode()})


def custom_flow(p):
    go = lambda s: click(p, s)
    go("nav:lab")
    go("lab:run")
    expect(p.locator(".labCard.fail")).to_have_count(1)
    expect(p.locator(".labCard.fail")).to_contain_text("5,000")
    go("lab:inspect:1")
    expect(p.locator(".labDetail table")).to_have_count(3)
    go("close")
    go("lab:generate")
    expect(p.locator(".labCard")).to_have_count(0)
    go("lab:run")
    expect(p.locator(".labCard.pass")).to_have_count(3)
    p.locator(".labConfig summary").click()
    p.fill("#lab-table", "retail_baskets")
    p.fill("#lab-input", "net_amount")
    p.fill("#lab-output", "delivery_fee")
    p.fill("#lab-name", "DO-NOT-SHARE private label")
    go("lab:generate")
    good = p.input_value("#labSql")
    assert "net_amount" in good and "delivery_fee" in good
    p.fill("#labSql", good.rstrip(";") + " WHERE net_amount NOT IN (1739, 2199);")
    go("lab:run")
    expect(p.locator(".labCard.fail")).to_have_count(2)
    expect(p.locator(".labCard")).to_have_count(9)
    go("lab:prompt")
    prompt = p.input_value("#labPrompt")
    for hidden in ("1739","2199","net_amount","delivery_fee","retail_baskets","DO-NOT-SHARE","5000"):
        assert hidden not in prompt
    p.check("#labShare")
    shared = p.input_value("#labPrompt")
    assert "retail_baskets" in shared and "net_amount" in shared and "5000" in shared
    assert "DO-NOT-SHARE" not in shared and "NOT IN" not in shared and "1739" not in shared
    go("lab:copy")
    assert p.evaluate("testCopy") == shared
    go("close")
    go("lab:keep")
    expect(p.locator(".labCard")).to_have_count(9)
    expect(p.locator("#lab-values")).to_have_value("1739, 2199")
    go("lab:save")
    first = download(p, "lab:download")
    assert "sql" not in first and first["spec"]["values"] == [1739,2199]
    go("lab:generate")
    go("lab:run")
    expect(p.locator(".labCard.pass")).to_have_count(5)
    go("lab:save")
    p.check("#labStoreSql")
    second = download(p, "lab:download")
    assert second["sql"] == good
    go("nav:tests")
    file_json(p.locator("#jsonFile"), first)
    go("lab:accept")
    expect(p.locator("#labSql")).to_have_value("")
    expect(p.locator(".labCard")).to_have_count(0)
    file_json(p.locator("#labFile"), second)
    go("lab:accept")
    expect(p.locator("#labSql")).to_have_value(good)
    expect(p.locator(".labCard")).to_have_count(0)
    go("lab:run")
    expect(p.locator(".labCard.pass")).to_have_count(5)
    p.fill("#labSql", "DELETE FROM retail_baskets;")
    go("lab:run")
    expect(p.locator("#labError")).to_contain_text("SELECT")
    expect(p.locator(".labCard")).to_have_count(0)
    p.fill("#labSql", "SYNTHETIC-DO-NOT-SAVE\n" + good)
    go("lab:save")
    p.check("#labStoreSql")
    expect(p.locator("#dialogError")).to_contain_text("SELECT")
    expect(p.locator("#labDownload")).to_be_empty()
    p.uncheck("#labStoreSql")
    assert "DO-NOT-SAVE" not in json.dumps(download(p, "lab:download"))
    p.fill("#labSql", good)
    go("lab:run")
    expect(p.locator(".labCard.pass")).to_have_count(5)
    malformed = {**first, "spec":dict(first["spec"], id="net_amount")}
    file_json(p.locator("#labFile"), malformed)
    expect(p.locator("#toast")).to_contain_text("JSON")
    expect(p.locator("#labSql")).to_have_value(good)
    go("lab:cases")
    go("lab:run")
    expect(p.locator(".labCard.fail")).to_have_count(1)
    go("lang")
    expect(p.locator(".labCard.fail")).to_contain_text("At the threshold")
    go("lang")
    go("lab:edit")
    go("lab:clone")
    expect(p.locator("#labCase option")).to_have_count(4)
    p.fill('#dialog input[data-cell="0/0/2"]', '"not an integer"')
    go("lab:update")
    expect(p.locator("#dialogError")).to_contain_text("型")
    p.fill('#dialog input[data-cell="0/0/2"]', "5200")
    go("lab:update")
    p.fill("#labSql", p.input_value("#labSql").replace("> 5000", ">= 5000"))
    go("lab:run")
    expect(p.locator(".labCard.pass")).to_have_count(4)
    go("lab:ddl")
    for ddl in ["CREATE TABLE t (code TEXT, CODE TEXT)", "DROP TABLE t", "CREATE TABLE t(id BLOB)",
                "CREATE TABLE sales (id INTEGER, match INTEGER)", "CREATE TABLE t (load_extension TEXT)",
                "CREATE TABLE t(id INT); CREATE TABLE T(id INT)"]:
        p.fill("#labDDL", ddl)
        go("lab:ddl-go")
        expect(p.locator("#dialogError")).not_to_be_empty()
        expect(p.locator("#labDDL")).to_be_visible()
    p.fill("#labDDL","CREATE TABLE parcels (key_id VARCHAR(15), weight REAL, units INT);")
    go("lab:ddl-go")
    go("lab:accept")
    expect(p.locator(".labCard")).to_have_count(0)
    go("lab:run")
    expect(p.locator(".labCard.pass")).to_have_count(1)
    go("lab:map")
    p.fill("#map-0-0","sales_hdr")
    p.fill("#map-1-0","settlements")
    p.fill("#map-1-4","paid_total")
    go("lab:map-go")
    go("lab:accept")
    assert "p.paid_total" in p.input_value("#labSql")
    go("lab:run")
    expect(p.locator(".labCard.pass")).to_have_count(7)
    p.fill("#labSql", p.input_value("#labSql").replace("o.order_store", "o.pickup_store"))
    go("lab:run")
    expect(p.locator(".labCard.fail")).to_have_count(6)


def kit_flow(p):
    go = lambda s: click(p, s)
    data = json.loads((ROOT / "portable" / "kit.json").read_text("utf-8"))
    go("nav:kit")
    go("kit:demo")
    expect(p.locator(".kitTable")).to_contain_text("2,880")
    first = download(p, "kit:report")
    assert first["local_rehearsal"] == "PASS" and first["manual_sql_check"] == "NOT_RUN"
    assert first["manual_summary_check"] == "NOT_RUN" and first["company_use_self_reported"] is False
    expect(p.locator("#kitConfirmed")).to_be_disabled()
    go("kit:copy:m365")
    assert p.evaluate("testCopy") == data["ja"]["m365"]
    summary = data["ja"]["summary"]
    for wrong in [summary.replace("25%", "26%"), summary + "\nただし会員は無料。", summary + "\n予約の48時間前より前は無料、以降25%。"]:
        p.fill("#kit-m365", wrong)
        go("kit:check:m365")
        expect(p.locator(".kitWarn")).to_have_count(1)
    p.fill("#kit-m365", summary + "\nSYNTHETIC-NOTE-DO-NOT-COPY")
    go("kit:check:m365")
    expect(p.locator(".kitWarn")).to_have_count(1)
    assert "DO-NOT-COPY" not in json.dumps(download(p, "kit:report"))
    p.fill("#kit-m365", summary)
    go("kit:check:m365")
    expect(p.locator(".kitStep .chip.green")).to_have_count(1)
    go("kit:copy:github")
    assert p.evaluate("testCopy") == data["ja"]["github"]
    for wrong in [data["fixed"].replace("fee_rate","wrong_name"),
                  data["fixed"].replace("CASE WHEN", "CASE WHEN abs(minutes_left) = 3001 THEN 25 WHEN"),
                  data["fixed"] + "\nSELECT 1;",
                  data["fixed"].replace("CASE WHEN", "CASE WHEN minutes_left IN (3001,3002,3003,3004,3005) THEN 0 WHEN"),
                  "```sql\n" + data["fixed"] + "\n```\n```\n" + data["wrong"] + "\n```"]:
        p.fill("#kit-github", wrong)
        go("kit:check:github")
        expect(p.locator(".kitWarn")).to_have_count(1)
        expect(p.locator("#kitConfirmed")).to_be_disabled()
    p.fill("#kit-github", data["wrong"])
    go("kit:check:github")
    expect(p.locator(".kitWarn")).to_have_count(1)
    expect(p.locator("#kitConfirmed")).to_be_disabled()
    p.fill("#kit-github", "SYNTHETIC-SQL-DO-NOT-COPY\n```sql\n" + data["fixed"] + "\n```")
    go("kit:check:github")
    expect(p.locator("#kitConfirmed")).to_be_enabled()
    assert download(p, "kit:report")["company_use_self_reported"] is False
    p.check("#kitConfirmed")
    report = download(p, "kit:report")
    assert set(report) == {"format", "version", "scenario", "local_rehearsal", "manual_summary_check",
                           "manual_sql_check", "company_use_self_reported", "service_connection_verified"}
    assert report["company_use_self_reported"] and not report["service_connection_verified"]
    assert not any(k in json.dumps(report) for k in ("DO-NOT-COPY", "SELECT", "bookings"))
    p.fill("#kit-github", data["wrong"])
    expect(p.locator("#kitConfirmed")).to_be_disabled()
    assert not download(p, "kit:report")["company_use_self_reported"]
    go("kit:reset")
    expect(p.locator("#kit-m365")).to_have_value("")
    expect(p.locator("#kit-github")).to_have_value("")
    assert download(p, "kit:report") == dict(first,local_rehearsal="NOT_RUN")


def english_flow(p):
    p.reload()
    expect(p.locator(".canvas")).to_be_visible()
    go = lambda s: click(p, s)

    def english():
        text = p.locator("#dialog" if p.locator("#dialog").is_visible() else "#main").inner_text()
        assert not re.search(r"[\u3040-\u309f\u30a1-\u30fa\u4e00-\u9fff]", text), text[:280]

    go("lang")
    expect(p.locator("html")).to_have_attribute("lang","en")
    expect(p.locator(".overall")).to_contain_text("6 of 7")
    english()
    go("nav:sql")
    english()
    sql = p.input_value("#editor") + "\n"
    p.fill("#editor", sql)
    go("lang")
    assert p.input_value("#editor") == sql
    go("lang")
    assert p.input_value("#editor") == sql
    p.fill("#editor", "not a query")
    go("exec")
    expect(p.locator("#sqlError")).to_contain_text("SELECT")
    english()
    go("import")
    assert "Extract only confirmed" in p.input_value("#mDraft")
    go("example")
    go("parse")
    english()
    p.locator("input[name=pick]").last.check()
    go("choose")
    english()
    go("apply")
    expect(p.locator("h1")).to_have_text("Cancellation fees")
    english()
    go("lang")
    expect(p.locator("h1")).to_have_text("キャンセル料の判定")
    go("lang")
    go("handoff")
    assert "Cancellations are free at least 24" in p.input_value("#ghDraft")
    assert "read-only SQLite SELECT" in p.input_value("#ghDraft")
    go("close")
    go("nav:sql")
    go("lab:map")
    p.fill("#map-0-0", "stays")
    p.fill("#map-0-2", "minutes_until_start")
    go("lab:map-go")
    go("lab:accept")
    go("lab:run")
    expect(p.locator(".labCard.pass")).to_have_count(2)
    english()
    go("lab:threshold")
    p.fill("#lab-name", "送料 事例")
    p.fill("#lab-limit", "8500")
    go("lab:generate")
    go("lang")
    assert p.input_value("#lab-name") == "送料 事例"
    assert "8500" in p.input_value("#labSql")
    go("lang")
    go("lab:run")
    expect(p.locator(".labCard.pass")).to_have_count(3)
    go("nav:kit")
    go("kit:demo")
    expect(p.locator(".kitTable")).to_be_visible()
    english()
    for name in ["tests", "history", "copilot", "board"]:
        go("nav:" + name)
        english()
    p.set_viewport_size({"width":360, "height":740})
    for name in ["board", "lab", "kit", "sql", "copilot"]:
        go("menu")
        go("nav:" + name)
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth"), name


def run(pw, browser):
    b = pw.chromium.launch(channel=None if browser == "chromium" else browser)
    try:
        p = b.new_page(offline=True, accept_downloads=True, viewport={"width":1440, "height":980})
        p.set_default_timeout(8000)
        errors = []
        p.on("pageerror", lambda exc: errors.append(str(exc)))
        p.on("request", lambda req: errors.append(req.url[:70]) if not req.url.startswith(("file:", "blob:", "data:")) else None)
        p.on("console", lambda msg: errors.append(msg.text[:120]) if msg.type == "error" else None)
        p.add_init_script("""
        Object.defineProperty(navigator,'clipboard',{value:{writeText:async text=>{
          if(window.denyCopy)throw Error('clipboard unavailable')
          window.testCopy=text
        }}})
        """)
        p.goto((ROOT / "RuleTrace.html").as_uri())
        expect(p.locator(".canvas")).to_be_visible()
        review_example(p, portable=True)
        vectors(p)
        custom_flow(p)
        kit_flow(p)
        english_flow(p)
        assert not errors, errors
        print(browser, b.version, "extended offline checks passed")
    finally:
        b.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--browser", choices=["chromium","msedge","chrome"], default="chromium")
    with sync_playwright() as pw:
        run(pw, parser.parse_args().browser)

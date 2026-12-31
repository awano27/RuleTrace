"""Check local documentation and executable examples without contacting external services."""
import json
from pathlib import Path
import re
import unittest

from ruletrace.cases import make, assess
from ruletrace.custom import report
from ruletrace.meeting import parse

ROOT = Path(__file__).resolve().parents[1]


class DistributionTests(unittest.TestCase):
    def test_refund_story_is_reproducible(self):
        original = (ROOT / "ruletrace/samples/orders.sql").read_text("utf-8")
        fixed = (ROOT / "examples/fixed.sql").read_text("utf-8")
        self.assertEqual(original.replace("o.pickup_store", "o.order_store"), fixed)
        changed = [(a, b) for a, b in zip(original.splitlines(), fixed.splitlines(), strict=True) if a != b]
        self.assertEqual(len(changed), 1)
        for guide in ("README.md", "README.en.md"):
            source = (ROOT / guide).read_text("utf-8")
            self.assertIn("```diff\n-" + changed[0][0] + "\n+" + changed[0][1] + "\n```", source)
        case = make({}, "q.sql")
        results = [assess(case, sql) for sql in (original, fixed)]
        self.assertEqual(results[0]["actual"], [["O1","P2",4000], ["O2","P1",4000]])
        self.assertEqual(results[1]["actual"], [["O1","P1",4000], ["O2","P2",4000]])
        for result, differences in zip(results, (6, 0)):
            trials = [result, *result["probes"]]
            self.assertEqual(len(trials), 7)
            self.assertEqual(sum(not t["diff"]["ok"] for t in trials), differences)
            self.assertEqual(sum(row[2] for row in result["actual"]), 8000)

    def test_guide_links_and_examples(self):
        build = (ROOT / "portable" / "build.py").read_text("utf-8")
        version = re.search(r'^VERSION="([0-9.]+)"$', build, re.M)[1]
        html = (ROOT / "RuleTrace.html").read_text("utf-8")
        packaged = json.loads(re.search(r'<script type="application/json" id="sample">(.+?)</script>', html)[1])
        examples = []
        for name in ["README.md", "README.en.md", "docs/python.md", "portable/README.md",
                     "docs/project-context.md", "docs/lessons.md", "docs/copilot-app-integration.md",
                     "docs/copilot-app-acceptance.md", "docs/copilot-app-acceptance.en.md"]:
            path = ROOT / name
            source = path.read_text("utf-8")
            links = re.findall(r"\]\(([^)]+)\)", source)
            links += re.findall(r'(?:src|srcset)="([^"]+)"', source)
            for link in links:
                if link.startswith("http://"):
                    self.assertEqual(link, "http://127.0.0.1:8765/")
                    continue
                if link.startswith(("#", "https://")):
                    continue
                destination = (path.parent / link.split("#")[0]).resolve()
                self.assertTrue(destination.is_relative_to(ROOT) and destination.exists(), link)
            if name.startswith("README"):
                self.assertIn("v" + packaged["version"], source)
                for asset in ("RuleTrace.html", f"RuleTrace-Portable-v{version}.zip",
                              f"RuleTrace-Company-Check-v{version}.zip"):
                    self.assertIn(f"/releases/download/v{version}/{asset}", source)
                examples.append(re.findall(r"\x60\x60\x60sql\n([\s\S]+?)\n\x60\x60\x60", source))
        self.assertEqual(examples[0], examples[1])
        self.assertEqual(len(examples[0]), 1)
        result = assess(make({}, "q.sql"), examples[0][0])
        self.assertTrue(result["diff"]["ok"])
        self.assertEqual(len(result["probes"]), 9)
        self.assertEqual([p["point"]["value"] for p in result["probes"] if not p["diff"]["ok"]], [1739])

    def test_project_guides_match_build(self):
        html = (ROOT / "RuleTrace.html").read_text("utf-8")
        packaged = json.loads(re.search(r'<script type="application/json" id="sample">(.+?)</script>', html)[1])
        for lang in ["ja", "en"]:
            guide = (ROOT / "portable" / f"project-check.{lang}.txt").read_text("utf-8")
            self.assertEqual(guide, packaged["projectCheck"][lang])
            self.assertIn("v" + packaged["version"], guide)
            for tool in ("get_decisions", "get_open_questions", "search_context", "get_changes"):
                self.assertIn(tool, guide)
        self.assertEqual(packaged["privacy"], json.loads((ROOT / "portable/privacy.json").read_text("utf-8")))

    def test_app_checklist_matches_both_printable_sheets(self):
        html = (ROOT / "RuleTrace.html").read_text("utf-8")
        packaged = json.loads(re.search(r'<script type="application/json" id="sample">(.+?)</script>', html)[1])
        expected = {f"{k}{i}" for k,n in dict(S=4,I=6,V=4,H=2,G=8,D=2).items()
                    for i in range(0 if k=="H" else 1,n+1)}
        for language, suffix in [("ja",""),("en",".en")]:
            sheet = (ROOT / f"docs/copilot-app-acceptance{suffix}.md").read_text("utf-8")
            rows = re.findall(r"^\| ([SIHVGD]\d+) \| ([^|\n]+) \| ([^|\n]+) \| NOT_RUN \|$",sheet,re.M)
            self.assertEqual(len(rows),27)
            self.assertEqual(set(k for k,*_ in rows),expected)
            self.assertEqual(packaged["acceptance"][language],
                             {k:[s.replace("`","") for s in body] for k,*body in rows})
            guide = packaged["acceptanceGuide"][language]
            self.assertTrue(all(guide.count(code + "　") >= 1 for code in expected))
            self.assertNotIn("](../", guide)
            self.assertNotIn("| ---", guide)
        for name in ["cancellation.js","cancellation.test.js"]:
            sample = (ROOT / "portable/practice" / name).read_text("utf-8")
            self.assertNotRegex(sample, r"(?<!\d)25(?!\d)|\.mcp\.json|RTBEGIN|https?://")
        self.assertEqual({f.name for f in (ROOT / "portable/practice").iterdir()},
                         {"cancellation.js","cancellation.test.js"})

    def test_workplace_examples(self):
        kit = json.loads((ROOT / "portable" / "kit.json").read_text("utf-8"))
        for language in ["ja","en"]:
            record = parse(kit[language]["summary"])
            self.assertEqual(len(record["suggestions"]), 1)
            candidate = record["suggestions"][0]
            self.assertEqual((candidate["rule"], candidate["hours"], candidate["fee"]), ("inclusive", 48, 25))
            self.assertIn(kit["wrong"], kit[language]["github"])
        case = make(dict(kind="cancel",rule="inclusive",hours=48,fee=25), "q.sql")
        self.assertFalse(assess(case,kit["wrong"])["allMatch"])
        self.assertTrue(assess(case,kit["fixed"])["allMatch"])

    def test_cli_examples_hide_details(self):
        for name in ["member", "shipping"]:
            doc = json.loads((ROOT / "examples" / (name + ".json")).read_text("utf-8"))
            sql = (ROOT / "examples" / (name + ".sql")).read_text("utf-8")
            good = report(doc, sql)
            self.assertEqual(good,dict(state="pass",cases=3,failed=[],partial=False))
            bad = report(doc, sql.replace(">=",">"))
            self.assertEqual(bad,dict(state="fail",cases=3,failed=[2],partial=False))

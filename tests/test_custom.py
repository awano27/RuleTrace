from copy import deepcopy
import json
from pathlib import Path
import unittest

from ruletrace import Problem, custom

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "examples"


def sample(name):
    return (json.loads((SAMPLES / (name + ".json")).read_text("utf-8")),
            (SAMPLES / (name + ".sql")).read_text("utf-8"))


class RuleTests(unittest.TestCase):
    def test_shipping_equal_and_sql_independence(self):
        doc, sql = sample("shipping")
        result = custom.inspect(doc, sql.replace(">=", ">"))
        self.assertEqual([r["value"] for r in result["checks"] if not r["ok"]], [5000])
        self.assertEqual(result["state"], "fail")
        self.assertEqual(result["checks"][1]["expected"], [["R2", 0]])
        self.assertEqual(result["checks"][1]["actual"], [["R2", 500]])
        self.assertEqual(custom.inspect(doc, sql)["state"], "pass")
        broken = sql.strip().removesuffix(";") + " WHERE subtotal <> 1739"
        more = custom.inspect(doc, broken)
        simple_case = sql.strip().removesuffix(";") + " WHERE CASE subtotal WHEN 1739 THEN 0 ELSE 1 END"
        result_case = custom.inspect(doc, simple_case)
        self.assertEqual([r["value"] for r in result_case["checks"] if not r["ok"]], [1739])
        self.assertEqual([r["value"] for r in more["checks"] if not r["ok"]], [1739])
        doc["spec"]["values"] = [1739]
        checked = custom.inspect(doc, sql)["checks"]
        self.assertEqual([c["value"] for c in checked], [4999, 5000, 5001, 1739])
        self.assertTrue(all(c["ok"] for c in checked))

    def test_member_exception_and_result_columns(self):
        doc, sql = sample("member")
        self.assertEqual(custom.inspect(doc, sql)["state"], "pass")
        self.assertEqual(custom.inspect(doc, sql.replace("gold", "silver"))["state"], "fail")
        self.assertEqual(custom.inspect(doc, sql.replace("JOIN", "LEFT JOIN"))["state"], "fail")
        with self.assertRaises(Problem):
            custom.inspect(doc, sql.replace("AS shipping_fee", "AS amount"))

    def test_duplicate_null_and_empty_rows(self):
        doc, _ = sample("member")
        spec = doc["spec"]
        row = [None, "A1", 25]
        example = spec["cases"][0]
        example["rows"]["sales"] = [row, row]
        example["expected"] = [[None, 25], [None, 25]]
        spec["cases"] = [example]
        query = "SELECT sale_id, subtotal AS shipping_fee FROM sales"
        self.assertEqual(custom.inspect(doc, query)["state"], "pass")
        self.assertEqual(custom.inspect(doc, query.replace("SELECT", "SELECT DISTINCT"))["state"], "fail")
        spec["output"] = ["n"]
        example["expected"] = [[2]]
        self.assertEqual(custom.inspect(doc, "SELECT COUNT(*) AS n FROM sales")["state"], "pass")

    def test_invalid_names_and_types(self):
        base, sql = sample("member")
        for change in [
            lambda s: s["tables"][0].update(name="Accounts"),
            lambda s: s["tables"][0].update(name="sqlite_temp"),
            lambda s: s["tables"][0]["columns"][0].update(name="SUBTOTAL"),
            lambda s: s["tables"][0]["columns"][0].update(name="from"),
            lambda s: s["tables"][0]["columns"][0].update(type="BLOB"),
            lambda s: s["tables"][0]["columns"][0].update(name="悪い名前"),
            lambda s: s["cases"][0]["rows"]["sales"][0].__setitem__(2, "4999"),
            lambda s: s["cases"][0].update(expected=[[True, 15]]),
            lambda s: s["cases"][0].update(extra="something"),
            lambda s: s.update(cases=[]),
            lambda s: s.update(output=["k", "K"]),
            lambda s: s["cases"][0].update(rows={}),
        ]:
            doc = deepcopy(base)
            change(doc["spec"])
            with self.assertRaises(Problem):
                custom.inspect(doc, sql)

    def test_read_only_and_bounded(self):
        doc, sql = sample("shipping")
        for bad in ["", "SELECT 1", sql + " SELECT 1", "DELETE FROM purchases",
                    "SELECT random() AS n FROM purchases", sql + " -- second",
                    "SELECT * FROM (SELECT * FROM purchases)", "SELECT * FROM sqlite_master",
                    "SELECT printf('X') FROM purchases", "SELECT * FROM purchases LIMIT 1"]:
            with self.subTest(bad=bad):
                with self.assertRaises(Problem):
                    custom.inspect(doc, bad)
        for k, v in [("values", [1,1]), ("limit", True), ("op", "=>"),
                     ("id", "SUBTOTAL"), ("output", "purchase_id"), ("table", "order items")]:
            case = deepcopy(doc)
            case["spec"][k] = v
            with self.assertRaises(Problem):
                custom.inspect(case, sql)

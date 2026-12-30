import json
from pathlib import Path
import unittest

from ruletrace.cases import make, assess
from ruletrace.meeting import parse

HERE = Path(__file__).resolve().parent
RIGHT = (HERE.parent / "examples" / "fixed.sql").read_text("utf-8").strip().rstrip(";")


class BoundaryTests(unittest.TestCase):
    def test_numeric_predicates(self):
        case = make({}, "q.sql")
        for expression, limits, partial in json.loads((HERE / "conditions.json").read_text("utf-8")):
            with self.subTest(expression=expression):
                result = assess(case, RIGHT + " WHERE " + expression)
                analysis = result["analysis"]
                self.assertEqual([t["limit"] for t in analysis["terms"]], limits)
                self.assertEqual(analysis["partial"], partial)
                self.assertEqual(analysis["truncated"], "1,2,3,4,5" in expression)
                self.assertEqual({p["point"]["value"] for p in result["probes"] if "point" in p},
                                 {n + d for n in limits for d in (-1, 0, 1) if n + d >= 0})

    def test_ranges_and_multiple_columns(self):
        query = RIGHT + " WHERE p.amount NOT BETWEEN 1739 AND 2199"
        result = assess(make({}, "q.sql"), query)
        self.assertEqual([p["point"]["value"] for p in result["probes"] if "point" in p and not p["diff"]["ok"]],
                         [1739, 1740, 2198, 2199])
        result = assess(make({}, "q.sql"), RIGHT + " WHERE p.amount != 1739 OR o.order_amount != 1739")
        self.assertEqual([t["field"] for t in result["analysis"]["terms"]], ["payment", "order"])
        cancel = make({"kind": "cancel", "rule": "inclusive"}, "q.sql")
        q = "SELECT booking_id, CASE WHEN minutes_left IN (1440, 1500) THEN 0 ELSE 50 END FROM bookings"
        self.assertEqual([t["limit"] for t in assess(cancel, q)["analysis"]["terms"]], [1440, 1500])


class MeetingTests(unittest.TestCase):
    def test_meeting_language_and_ambiguity(self):
        for text, expected in json.loads((HERE / "decisions.json").read_text("utf-8")):
            with self.subTest(text=text):
                result = parse(text)
                actual = result["suggestions"]
                self.assertEqual([item["rule"] if item["kind"] == "orders" else
                                  "{rule}/{hours}/{fee}".format(**item) for item in actual], expected)
                if not expected:
                    self.assertGreater(result["pending"], 0)
                if len(actual) == 2 and actual[0]["kind"] == actual[1]["kind"]:
                    self.assertTrue(all(item["conflict"] for item in actual))
                self.assertNotIn("鈴木", json.dumps(result, ensure_ascii=False))

    def test_wrapped_timestamp_source(self):
        result = parse("WEBVTT\n\n00:00:01.000 --> 00:00:02.000\n予約の48時間前まで無料。\nそれ以降25%。")
        item = result["suggestions"][0]
        self.assertEqual((item["line"], item["endLine"]), (4, 5))

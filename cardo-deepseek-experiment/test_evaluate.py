import json
import unittest

from evaluate import score, report, DECISION, REQUEST, P
from run_experiment import decode, make_payload


def call(name, args):
    return {
        "status": "tool_call",
        "tool_calls": [{"name": name, "arguments": args}],
    }


class Test(unittest.TestCase):
    def setUp(self):
        self.expected = [
            call(
                "get_category_attributes",
                {
                    "marketplace": "ozon",
                    "category_id": "ozon:mock:1",
                    "required_only": False,
                },
            )
        ]

    def test_default(self):
        s = score(
            self.expected,
            call(
                "get_category_attributes",
                {"marketplace": "ozon", "category_id": "ozon:mock:1"},
            ),
        )
        self.assertTrue(s["fmr"])
        self.assertTrue(s["apa"])

    def test_id(self):
        s = score(
            self.expected,
            call(
                "get_category_attributes",
                {"marketplace": "ozon", "category_id": "wrong"},
            ),
        )
        self.assertTrue(s["tsa"])
        self.assertFalse(s["fmr"])

    def test_invalid_args(self):
        s = score(
            self.expected,
            call(
                "get_category_attributes",
                {
                    "marketplace": "ozon",
                    "category_id": "ozon:mock:1",
                    "required_only": "false",
                },
            ),
        )
        self.assertTrue(s["tsa"])
        self.assertFalse(s["apa"])

    def test_wrong_name(self):
        s = score(
            self.expected,
            call("search_categories", {"marketplace": "ozon", "query": "x"}),
        )
        self.assertFalse(s["tsa"])
        self.assertFalse(s["apa_eligible"])

    def test_query_alternatives(self):
        e = [
            call("search_categories", {"marketplace": "ozon", "query": "Кофе зерновой"}),
            call("search_categories", {"marketplace": "ozon", "query": "кофе"}),
        ]
        self.assertTrue(
            score(
                e,
                call("search_categories", {"marketplace": "ozon", "query": " КОФЕ  "}),
            )["fmr"]
        )

    def test_control(self):
        e = [
            {
                "status": "clarification_required",
                "missing_fields": ["marketplace", "product_name"],
            }
        ]
        self.assertTrue(
            score(
                e,
                {
                    "status": "clarification_required",
                    "missing_fields": ["product_name", "marketplace"],
                },
            )["fmr"]
        )
        self.assertFalse(
            score(
                e,
                {
                    "status": "clarification_required",
                    "missing_fields": ["intent"],
                },
            )["fmr"]
        )

    def test_native(self):
        d, err = decode(
            {
                "tool_calls": [
                    {
                        "function": {
                            "name": "get_category_attributes",
                            "arguments": '{"marketplace":"ozon","category_id":"ozon:mock:1"}',
                        }
                    }
                ]
            }
        )
        self.assertTrue(score(self.expected, d, err)["fmr"])

        d, err = decode({"content": json.dumps(self.expected[0])})
        self.assertFalse(score(self.expected, d, err)["tsa"])

    def test_multiple(self):
        d = {
            "status": "tool_call",
            "tool_calls": self.expected[0]["tool_calls"] * 2,
        }
        self.assertFalse(score(self.expected, d)["tsa"])

    def test_deepseek_payload(self):
        p = make_payload("deepseek-flash", "system", {"user_query": "test"}, 0, 1024)
        self.assertEqual(p["thinking"], {"type": "disabled"})
        self.assertEqual(p["tool_choice"], "auto")
        self.assertEqual(len(p["tools"]), 6)
        self.assertEqual(
            json.loads(p["messages"][1]["content"]), {"user_query": "test"}
        )
        self.assertFalse(p["stream"])

    def test_fixtures(self):
        for split, n in [("dev", 100), ("test", 300), ("stress", 29)]:
            records = []
            for line in (P / "data" / f"{split}.jsonl").read_text(
                encoding="utf-8"
            ).splitlines():
                e = json.loads(line)
                REQUEST.validate(e["input"])
                s = score(e["expected"], e["expected"][0])
                self.assertTrue(s["fmr"])
                records.append({**e, "scores": s})
            self.assertEqual(len(records), n)
            self.assertEqual(report(records)["overall"]["FMR"]["value"], 1)


if __name__ == "__main__":
    unittest.main()
"""Metrics per Cardo evaluation spec. Scores decisions, not execution results."""

import collections as C
import json
import pathlib
import unicodedata

from jsonschema import Draft202012Validator

P = pathlib.Path(__file__).parent
TOOL_SPEC = json.loads((P / "schemas/tools.json").read_text(encoding="utf-8"))
DECISION = Draft202012Validator(
    json.loads((P / "schemas/decision.schema.json").read_text(encoding="utf-8"))
)
REQUEST = Draft202012Validator(
    json.loads((P / "schemas/request.schema.json").read_text(encoding="utf-8"))
)
DEFAULTS = {
    t["name"]: {
        k: p["default"]
        for k, p in t["parameters"]["properties"].items()
        if "default" in p
    }
    for t in TOOL_SPEC
}


def strict_loads(s):
    def pairs(xs):
        d = {}
        for k, v in xs:
            if k in d:
                raise ValueError(f"duplicate JSON key {k}")
            d[k] = v
        return d

    def bad(x):
        raise ValueError(f"invalid JSON constant {x}")

    return json.loads(s, object_pairs_hook=pairs, parse_constant=bad)


def norm(s):
    return " ".join(unicodedata.normalize("NFC", s).casefold().split())


def route(d):
    if not isinstance(d, dict):
        return None
    status = d.get("status")
    if status == "tool_call":
        cs = d.get("tool_calls")
        if (
            not isinstance(cs, list)
            or len(cs) != 1
            or not isinstance(cs[0], dict)
        ):
            return None
        name = cs[0].get("name")
        return (status, name) if isinstance(name, str) else None
    if status in ("clarification_required", "no_tool_required") and not d.get(
        "tool_calls"
    ):
        return (status, None)
    return None


def canonical(d):
    if d["status"] == "tool_call":
        c = d["tool_calls"][0]
        name = c["name"]
        args = {**DEFAULTS[name], **c["arguments"]}
        if isinstance(args.get("query"), str):
            args["query"] = norm(args["query"])
        return {"status": "tool_call", "tool_calls": [{"name": name, "arguments": args}]}
    if d["status"] == "clarification_required":
        return {
            "status": d["status"],
            "missing_fields": sorted(d["missing_fields"]),
        }
    return d


def score(expected, actual, error=None):
    if not expected or any(not DECISION.is_valid(e) for e in expected):
        raise ValueError("Invalid expected")

    tool_required = any(e["status"] == "tool_call" for e in expected)
    if any((e["status"] == "tool_call") != tool_required for e in expected):
        raise ValueError(
            "Mixed tool/non-tool alternatives require a denominator policy"
        )

    ar = route(actual) if error is None else None
    selected = ar is not None and any(ar == route(e) for e in expected)
    valid = error is None and DECISION.is_valid(actual)
    full = bool(
        selected
        and valid
        and any(canonical(actual) == canonical(e) for e in expected)
    )

    if error:
        reason = error
    elif ar is None:
        reason = "invalid_or_multiple_calls"
    elif not selected:
        reason = "wrong_route"
    elif not valid:
        reason = "invalid_decision_schema"
    elif not full:
        reason = "wrong_arguments_or_control_fields"
    else:
        reason = "ok"

    return {
        "tool_required": tool_required,
        "tsa": bool(selected),
        "apa_eligible": bool(tool_required and selected),
        "apa": bool(tool_required and selected and full),
        "fmr": full,
        "error": reason,
    }


def summarize(records):
    n = len(records)
    t = sum(r["scores"]["tool_required"] for r in records)
    c = sum(r["scores"]["apa_eligible"] for r in records)
    a = sum(r["scores"]["apa"] for r in records)
    tsa = sum(r["scores"]["tsa"] for r in records)
    fmr = sum(r["scores"]["fmr"] for r in records)

    def m(x, y):
        return {"correct": x, "total": y, "value": x / y if y else None}

    return {
        "N": n,
        "T": t,
        "C": c,
        "A": a,
        "TSA": m(tsa, n),
        "APA": m(a, c),
        "FMR": m(fmr, n),
        "tool_selection_only": m(c, t),
        "full_calls_only": m(a, t),
        "errors": dict(C.Counter(r["scores"]["error"] for r in records)),
    }


def report(records):
    by_tool = C.defaultdict(list)
    by_scenario = C.defaultdict(list)
    for r in records:
        status, name = route(r["expected"][0])
        by_tool[name or status].append(r)
        by_scenario[r["tags"][0]].append(r)
    return {
        "overall": summarize(records),
        "by_tool": {k: summarize(v) for k, v in sorted(by_tool.items())},
        "by_scenario": {k: summarize(v) for k, v in sorted(by_scenario.items())},
    }
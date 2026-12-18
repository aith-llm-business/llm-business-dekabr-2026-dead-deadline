"""Align draft evaluation data with the filtered offline attribute registry."""

import argparse
import ast
import collections as C
import csv
import hashlib
import json
import pathlib

P = pathlib.Path(__file__).parent


def read(p):
    return json.loads(p.read_text(encoding="utf-8"))


def dump(p, x):
    p.write_text(json.dumps(x, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv", type=pathlib.Path)
    ap.add_argument("benchmark", type=pathlib.Path)
    ap.add_argument("profile_dir", type=pathlib.Path)
    ap.add_argument("--out", type=pathlib.Path, default=P / "data")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)

    rows = {
        r["id"]: r
        for r in csv.DictReader(a.csv.open(encoding="utf-8-sig", newline=""))
    }
    for r in rows.values():
        r["attributes"] = ast.literal_eval(r["attributes"])

    mapping = read(a.profile_dir / "attribute_alias_map.json")
    core = {p["key"] for p in read(a.profile_dir / "attribute_profile.json")}
    canonical_ids = {
        k: f"mock:CANONICAL-{i:04d}"
        for i, k in enumerate(sorted(set(mapping.values())), 1)
    }
    refs = read(a.benchmark / "mock_references.json")

    groups = C.defaultdict(list)
    for r in rows.values():
        groups[r["category"], r["attributes"].get("тип")].append(r)

    for ref, p in refs["categories"].items():
        counts = C.Counter()
        values = C.defaultdict(C.Counter)
        aliases = C.defaultdict(set)

        for r in groups[p["category"], p["observed_type"]]:
            by = C.defaultdict(set)
            for raw, v in r["attributes"].items():
                k = mapping[raw]
                by[k].add(v)
                aliases[k].add(raw)
            for k, vs in by.items():
                counts[k] += 1
                values[k].update(vs)

        p["attributes"] = [
            {
                "id": canonical_ids[k],
                "name": k,
                "observed_count": n,
                "observed_value_examples": [v for v, _ in values[k].most_common(8)],
                "raw_aliases": sorted(aliases[k]),
                "tier": "core" if k in core else "rare",
            }
            for k, n in counts.most_common()
        ]

    changes = []
    for split in ("dev", "test", "stress"):
        es = [
            json.loads(l)
            for l in (a.benchmark / f"{split}.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
        ]

        for e in es:
            s = e["source"]
            raw = s.get("attribute")
            if raw is None:
                continue

            row = rows[s["product_id"]]
            assert row["attributes"][raw] == s["observed_value"]

            if split != "stress" and mapping[raw] not in core:
                candidates = [
                    k
                    for k, v in row["attributes"].items()
                    if k not in ("тип", "#хештеги")
                    and mapping[k] in core
                    and v.strip()
                    and len(v) <= 100
                ]
                if not candidates:
                    raise ValueError(f"No replacement for {e['id']}")

                new = min(candidates, key=lambda k: (len(k), k))
                v = row["attributes"][new]

                e["input"]["user_query"] = (
                    e["input"]["user_query"]
                    .replace(f"«{raw}»", f"«{new}»")
                    .replace(f"«{s['observed_value']}»", f"«{v}»")
                )

                for d in e["expected"]:
                    args = d["tool_calls"][0]["arguments"]
                    if args.get("query") is not None:
                        args["query"] = v

                changes.append(
                    {"id": e["id"], "old_attribute": raw, "replacement": new}
                )
                s.update(attribute=new, observed_value=v)
                raw = new

            key = mapping[raw]
            s["canonical_attribute"] = key
            s["registry_tier"] = "core" if key in core else "rare"

            ctx = e["input"]["context"]
            if "attribute_id" in ctx:
                ctx["attribute_id"] = canonical_ids[key]
                for d in e["expected"]:
                    if (
                        d["status"] == "tool_call"
                        and "attribute_id" in d["tool_calls"][0]["arguments"]
                    ):
                        d["tool_calls"][0]["arguments"]["attribute_id"] = ctx[
                            "attribute_id"
                        ]
                assert any(
                    p["id"] == ctx["attribute_id"]
                    for p in refs["categories"][ctx["category_id"]]["attributes"]
                )

        assert len(es) == len({json.dumps(x["input"], sort_keys=True) for x in es})
        (a.out / f"{split}.jsonl").write_text(
            "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in es),
            encoding="utf-8",
        )

    dump(a.out / "mock_references.json", refs)
    dump(
        a.out / "preparation.json",
        {
            "source_sha256": hashlib.sha256(a.csv.read_bytes()).hexdigest(),
            "profile_sha256": hashlib.sha256(
                (a.profile_dir / "attribute_profile.json").read_bytes()
            ).hexdigest(),
            "replaced_primary_cases": changes,
            "registry": "core for dev/test, rare fallback retained for stress",
            "status": "draft_pending_independent_review",
        },
    )
    print(json.dumps(changes, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
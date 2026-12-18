"""Run Cardo native single-step tool calling using the official DeepSeek Chat API."""

import argparse
import datetime
import hashlib
import json
import os
import pathlib
import time
import urllib.request
import urllib.error

from evaluate import P, TOOL_SPEC, REQUEST, DECISION, strict_loads, score, report


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def decode(msg):
    if not isinstance(msg, dict):
        return None, "unparseable_response"

    calls = msg.get("tool_calls")
    if calls:
        if not isinstance(calls, list):
            return None, "unparseable_response"
        converted = []
        for c in calls:
            try:
                f = c["function"]
                name = f["name"]
                args = f["arguments"]
                if not isinstance(args, str):
                    return None, "unparseable_response"
                converted.append({"name": name, "arguments": strict_loads(args)})
            except (KeyError, TypeError, ValueError):
                return None, "unparseable_response"
        return {"status": "tool_call", "tool_calls": converted}, None

    content = msg.get("content")
    if not isinstance(content, str):
        return None, "unparseable_response"
    try:
        d = strict_loads(content)
    except (ValueError, TypeError):
        return None, "unparseable_response"
    if not isinstance(d, dict):
        return None, "unparseable_response"
    if d.get("status") == "tool_call":
        return d, "text_instead_of_native_tool_call"
    return d, None


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(endpoint, key, payload, timeout):
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = "Bearer " + key
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload, ensure_ascii=False).encode(),
        headers=headers,
        method="POST",
    )
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=timeout) as f:
        return strict_loads(f.read().decode("utf-8"))


BASE_URL = "https://api.deepseek.com"


def make_payload(model, prompt, user_input, temperature, max_tokens):
    return {
        "model": model,
        "messages": [
            {"role": "system", "content": prompt},
            {"role": "user", "content": json.dumps(user_input, ensure_ascii=False)},
        ],
        "tools": [{"type": "function", "function": t} for t in TOOL_SPEC],
        "tool_choice": "auto",
        "thinking": {"type": "disabled"},
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--model", default="deepseek-flash")
    a.add_argument("--split", choices=["dev", "test", "stress"], default="dev")
    a.add_argument("--out", type=pathlib.Path, required=True)
    a.add_argument("--limit", type=int)
    a.add_argument("--timeout", type=float, default=90)
    a.add_argument("--temperature", type=float, default=0)
    a.add_argument("--max-tokens", type=int, default=1024)
    a.add_argument("--confirm-test", action="store_true")
    x = a.parse_args()

    if x.split == "test" and not x.confirm_test:
        a.error("Freeze prompt, model and labels; pass --confirm-test when ready")
    if x.limit is not None and x.limit < 1:
        a.error("--limit must be positive")

    DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
    key = DEEPSEEK_API_KEY
    if not key:
        a.error("Set DEEPSEEK_API_KEY in your environment")
    if x.max_tokens < 1:
        a.error("--max-tokens must be positive")

    path = P / "data" / f"{x.split}.jsonl"
    prompt = P / "system_prompt.en.txt"
    rows = [
        strict_loads(l)
        for l in path.read_text(encoding="utf-8").splitlines()
        if l.strip()
    ]
    if x.limit:
        rows = rows[: x.limit]

    for e in rows:
        REQUEST.validate(e["input"])
        for d in e["expected"]:
            DECISION.validate(d)

    x.out.mkdir(parents=True, exist_ok=False)
    endpoint = BASE_URL + "/chat/completions"

    # Secrets are not written: only model, inputs and provider response bodies (successful).
    config = {
        "model": x.model,
        "split": x.split,
        "requested_count": len(rows),
        "dataset_sha256": digest(path),
        "prompt_sha256": digest(prompt),
        "schemas_sha256": {p.name: digest(p) for p in (P / "schemas").glob("*.json")},
        "temperature": x.temperature,
        "thinking": "disabled",
        "max_tokens": x.max_tokens,
        "tool_choice": "auto",
        "timeout": x.timeout,
        "retries": 0,
        "started_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "endpoint": endpoint,
    }
    (x.out / "config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")

    records = []
    halted = False
    with (x.out / "predictions.jsonl").open("w", encoding="utf-8") as f:
        for i, e in enumerate(rows, 1):
            payload = make_payload(
                x.model,
                prompt.read_text(encoding="utf-8"),
                e["input"],
                x.temperature,
                x.max_tokens,
            )
            t = time.perf_counter()
            raw = None
            actual = None
            error = None
            try:
                raw = request(endpoint, key, payload, x.timeout)
                actual, error = decode(raw["choices"][0]["message"])
            except urllib.error.HTTPError as ex:
                error = f"http_{ex.code}"
                halted = ex.code in (400, 401, 402, 403, 404, 422, 429)
            except (OSError, ValueError, KeyError, IndexError, TypeError) as ex:
                error = "transport_or_response_error"
                halted = isinstance(ex, OSError)

            result = {
                "id": e["id"],
                "input": e["input"],
                "expected": e["expected"],
                "tags": e["tags"],
                "actual": actual,
                "provider_response": raw,
                "elapsed_seconds": round(time.perf_counter() - t, 4),
                "scores": score(e["expected"], actual, error),
            }

            # Defensive redaction if provider unexpectedly echoes the secret.
            line = json.dumps(result, ensure_ascii=False)
            if key:
                line = line.replace(key, "[REDACTED]")
            f.write(line + "\n")
            f.flush()
            records.append(result)
            print(f"{i}/{len(rows)} {e['id']} {result['scores']['error']}", flush=True)
            if halted:
                break

    r = report(records)
    usage_fields = (
        "prompt_tokens",
        "completion_tokens",
        "total_tokens",
        "prompt_cache_hit_tokens",
        "prompt_cache_miss_tokens",
    )
    usage = [
        p["provider_response"].get("usage")
        for p in records
        if isinstance(p["provider_response"], dict)
        and isinstance(p["provider_response"].get("usage"), dict)
    ]
    r["usage"] = {
        "reported_responses": len(usage),
        **{
            k: sum(u[k] for u in usage if isinstance(u.get(k), int))
            if any(isinstance(u.get(k), int) for u in usage)
            else None
            for k in usage_fields
        },
    }
    r["returned_models"] = sorted(
        {
            p["provider_response"]["model"]
            for p in records
            if isinstance(p["provider_response"], dict)
            and isinstance(p["provider_response"].get("model"), str)
        }
    )
    r["complete"] = len(records) == len(rows)
    r["requested_count"] = len(rows)
    r["halted"] = halted

    (x.out / "metrics.json").write_text(
        json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(r["overall"], ensure_ascii=False, indent=2))

    if not r["complete"]:
        raise SystemExit(
            "INCOMPLETE: statistical results are partial; resolve provider error before formal run"
        )


if __name__ == "__main__":
    main()
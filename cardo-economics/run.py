"""Cardo checkpoint 3. No credentials or raw gateway messages in artifacts."""
import math, argparse, datetime as dt, hashlib, json, os, platform, re, sys, time
from pathlib import Path
from urllib import request, error, parse

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parent / "cardo-deepseek-experiment" / "data"
TAGS = {"attribute_values", "attributes_all", "attributes_required", "resolve_attribute", "clarification"}
SET = json.loads((ROOT/"settings.json").read_text(encoding="utf8"))
PROMPT = (ROOT/"prompt.txt").read_text(encoding="utf8")
REF = DATA/"mock_references.json"
CATS = json.loads(REF.read_text(encoding="utf8"))["categories"]
QUESTIONS = {"marketplace":"Для какой площадки готовим карточку?",
             "intent":"Какую из задач выполнить первой?",
             "product_name":"Укажите название товара для поиска категории."}


def dumps(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, allow_nan=False)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def examples(split):
    rows = (json.loads(l) for l in (DATA/f"{split}.jsonl").read_text(encoding="utf8").splitlines() if l.strip())
    return [e for e in rows if e["tags"][0] in TAGS]


def context(inp):
    c = inp.get("context") or {}
    fields = CATS.get(c.get("category_id"), {}).get("attributes", [])
    return {"request":inp,"fields":[f["name"] for f in fields]}, fields


def render(inp, fields, plan):
    a, i = plan["action"], plan["field"]
    if set(plan) != {"action","field"} or (a != "resolve" and i is not None):
        raise ValueError()
    if a in QUESTIONS:
        return QUESTIONS[a]
    if not fields:
        raise ValueError()
    note = "По локальной выборке, без подтверждения требований Ozon. "
    template = "Пришлите актуальный шаблон категории Ozon для проверки "
    if a == "required":
        return template + "обязательных полей."
    if a == "all":
        return note + "Проверьте поля «" + "», «".join(f["name"] for f in fields) + "»."
    if a == "resolve" and type(i) is int and 0 <= i < len(fields):
        f = fields[i]
    elif a == "values":
        f = next(f for f in fields if f["id"] == inp["context"]["attribute_id"])
    else:
        raise ValueError()
    values = ", ".join(map(str,f["observed_value_examples"][:4])) or "нет примеров"
    return (note + f'Поле «{f["name"]}», учебный ID {f["id"]}. Примеры: {values}. '
            + template + "допустимых значений.")


def target(e, fields):
    # Used only after inference. Checkpoint 2 labels specify the next operation.
    d = e["expected"][0]
    if d["status"] == "clarification_required":
        return {"action":d["missing_fields"][0],"field":None}
    call = d["tool_calls"][0]
    i = None
    if call["name"] == "get_attribute_values":
        a = "values"
    elif e["tags"][0] == "resolve_attribute":
        a = "resolve"
        label = re.search("«([^»]+)»", e["input"]["user_query"])[1].casefold()
        i = next(j for j,f in enumerate(fields) if label in {v.casefold() for v in [f["name"], *f["raw_aliases"]]})
    else:
        a = "required" if call["arguments"].get("required_only") else "all"
    return {"action":a,"field":i}


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None


def credentials(name):
    if name in ("qwen","gemma"):
        url, env = "https://openrouter.ai/api/v1","OPENROUTER_API_KEY"
    elif name == "deepseek":
        url, env = "https://api.deepseek.com","DEEPSEEK_API_KEY"
    else:
        raise ValueError("Unknown model")
    key = os.getenv(env)
    if not key:
        raise SystemExit(f"Missing environment variable: {env}")
    p = parse.urlsplit(url)
    if p.scheme != "https" or not p.hostname or p.username or p.query or p.fragment or not key:
        raise SystemExit("Check HTTPS endpoint and credentials")
    return url.rstrip("/")+"/chat/completions", key


def explain_http(ex, auth):
    """Show only a sanitized API message locally. Never log the body or headers."""
    try:
        raw = ex.read(32768)
    except OSError:
        return "Response body unavailable"
    finally:
        ex.close()
    try:
        obj = json.loads(raw)
    except (ValueError, UnicodeError):
        return "Non-JSON response. Check network, proxy or gateway restrictions."
    def message(value):
        if isinstance(value, str):
            return value
        if isinstance(value, list):
            return message(value[0]) if value else ""
        if isinstance(value, dict):
            for k in ("error","message","detail","error_description","reason","description","errors","title","code"):
                text = message(value.get(k))
                if text:
                    return text
        return ""
    msg = message(obj) or "No recognizable error message (JSON type: "+type(obj).__name__+")"
    if auth and auth[1]:
        msg = msg.replace(auth[1], "[redacted]")
    msg = re.sub(r"(?i)(?:bearer\s+|sk-|user_|org_|https?://)\S+|\S+@\S+|[\w-]{30,}", "[redacted]", msg)
    return " ".join("".join(ch if ch.isprintable() else " " for ch in msg).split())[:350]


def check_router():
    auth = credentials("qwen")
    for route in ("models","key"):
        headers = {"Accept":"application/json"}
        if route == "key":
            headers["Authorization"] = "Bearer " + auth[1]
        req = request.Request("https://openrouter.ai/api/v1/"+route, headers=headers)
        try:
            with request.build_opener(NoRedirect()).open(req, timeout=20) as res:
                data = json.load(res)["data"]
            if route=="models":
                ids = {x["id"] for x in data}
                print("catalog HTTP 200", {m:SET["models"][m]["model"] in ids for m in ("qwen","gemma")})
            else:
                print("key HTTP 200")
                for label, budget in (("key",data),("effective",data.get("effective_budget"))):
                    if isinstance(budget,dict):
                        remaining=budget.get("limit_remaining",budget.get("remaining"))
                        print(label, "limit exhausted:", remaining<=0 if isinstance(remaining,(int,float)) else "unknown or uncapped")
        except error.HTTPError as ex:
            print(route,"HTTP",ex.code,explain_http(ex,auth))
        except (OSError,ValueError,TypeError,KeyError,AttributeError) as ex:
            print(route,type(ex).__name__)


def post(auth, body):
    url,key = auth
    req = request.Request(url, body, {"Authorization":"Bearer "+key,"Content-Type":"application/json"})
    with request.build_opener(NoRedirect()).open(req,timeout=SET["timeout"]) as r:
        return json.load(r)


def payload(name, model, ctx):
    p = dict(model=model, messages=[dict(role="system",content=PROMPT),
            dict(role="user",content=dumps(ctx))], max_tokens=SET["max_tokens"],stream=False)
    if name in ("qwen","gemma"):
        slug = SET["models"][name]["provider"].split("/")[-1].lower()
        p["provider"] = {"order":[slug],"allow_fallbacks":False}
    if name == "qwen":
        p["reasoning"] = {"effort":"none"}
    if name in ("gemma", "qwen"):
        p["temperature"] = 0
    if name == "deepseek":
        p.update(temperature=0,thinking={"type":"disabled"})
    return dumps(p).encode()


def usage(raw):
    u = raw.get("usage") or {}
    hit = u.get("prompt_cache_hit_tokens",(u.get("prompt_tokens_details") or {}).get("cached_tokens"))
    return dict(input=u.get("prompt_tokens"),output=u.get("completion_tokens"),cached=hit,
                billed=u.get("cost"),returned=raw.get("model"),provider=raw.get("provider"),
                fingerprint=raw.get("system_fingerprint"))


def parse_plan(msg):
    if not isinstance(msg,str) or not msg.strip():
        raise ValueError("empty")
    # Accept a single fenced JSON block, never arbitrary surrounding prose.
    block=re.fullmatch(r"```(?:json)?\s*(.*?)\s*```",msg.strip(),re.S|re.I)
    plan=json.loads(block.group(1) if block else msg)
    if not isinstance(plan,dict) or set(plan)!={"action","field"}:
        raise ValueError("plan_shape")
    return plan


def retry_delay(headers):
    from email.utils import parsedate_to_datetime
    value=(headers or {}).get("Retry-After","").strip()
    if value.isdigit() and len(value)<=9:
        return max(1,int(value))
    try:
        until=parsedate_to_datetime(value)
        return max(1,math.ceil(until.timestamp()-time.time()))
    except (ValueError,TypeError,OverflowError,OSError):
        return 10


def perform(e, name, model, auth, send=post):
    started = time.perf_counter()
    ctx,fields = context(e["input"])
    body = payload(name,model,ctx)
    calls,answer,plan = [],None,None
    for attempt in range(SET["retries"]+1):
        t = time.perf_counter()
        c = dict(attempt=attempt+1,utc=dt.datetime.now(dt.timezone.utc).isoformat())
        calls.append(c)
        retry = False
        delay = 1
        stage = "api_envelope"
        try:
            raw = send(auth,body)
            c.update(usage(raw))
            msg = raw["choices"][0]["message"]["content"]
            stage="empty_content" if not msg else "json_syntax"
            if raw["choices"][0].get("finish_reason")=="length":
                stage="token_limit"
                raise ValueError()
            try:
                plan = parse_plan(msg)
            except json.JSONDecodeError:
                raise
            except ValueError:
                stage="plan_shape" if msg else "empty_content"
                raise
            stage="action_or_field"
            if plan.get("action") in {*QUESTIONS,"values","resolve","required","all"} and type(plan.get("field")) in (type(None),int):
                c["decision"] = plan
            answer = render(e["input"],fields,plan)
            c["status"] = "ok"
        except error.HTTPError as ex:
            c["status"] = "http_"+str(ex.code)
            if ex.code == 429:
                delay = retry_delay(ex.headers)
                c["wait_s"] = delay
            detail = explain_http(ex,auth)
            if not os.getenv("CI"):
                print(f"{model} HTTP {ex.code}: {detail}",file=sys.stderr,flush=True)
            retry = ex.code in (429,500,502,503,504) and delay<=120
        except OSError:
            c["status"],retry = "network",True
        except (ValueError,TypeError,KeyError,IndexError,AttributeError,StopIteration):
            c["reason"] = stage
            c["status"],retry = "invalid_response",True
        c["seconds"] = time.perf_counter()-t
        if not retry or attempt==SET["retries"]:
            break
        time.sleep(delay)
    elapsed = time.perf_counter()-started
    ok = answer is not None and plan == target(e,fields)
    return dict(plan=plan if answer else None,id=e["id"],model=name,scenario=e["tags"][0],payload_sha256=sha(body),
                seconds=elapsed,calls=calls,solved=ok,answer=answer,
                status="solved" if ok else ("wrong_plan" if answer else c["status"]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out",type=Path,nargs="?")
    parser.add_argument("--check-router",action="store_true",help="Check catalog and key without inference")
    parser.add_argument("--probe",choices=list(SET["models"]),help="One paid API attempt, no files or retries")
    parser.add_argument("--models",nargs="+",choices=list(SET["models"]),default=list(SET["models"]))
    parser.add_argument("--split",choices=["smoke","dev","test"],default="smoke")
    parser.add_argument("--confirm-test",action="store_true")
    x = parser.parse_args()
    if x.check_router:
        check_router()
        return
    if x.probe:
        if x.out or x.split!="smoke":
            parser.error("Use --probe MODEL alone")
        name=x.probe
        SET["retries"]=0
        e=next(row for row in examples("dev") if row["tags"][0]==sorted(TAGS)[0])
        r=perform(e,name,SET["models"][name]["model"],credentials(name))
        print(name,r["status"],SET["models"][name]["provider"])
        attempt=r["calls"][0]
        if "reason" in attempt:
            print("reason:",attempt["reason"])
        if "wait_s" in attempt:
            print("Wait at least",attempt["wait_s"],"seconds before retrying.")
        if "decision" in attempt:
            print(e["id"],"expected",target(e,context(e["input"])[1]),"actual",attempt["decision"])
        raise SystemExit(0 if r["calls"][0]["status"]=="ok" else 1)
    if not x.out:
        parser.error("Specify a new output directory or --probe MODEL")
    if x.out.exists():
        parser.error("Output already exists. Choose a new directory, e.g. smoke_2.")
    if x.split=="test" and not x.confirm_test:
        parser.error("Freeze configuration and pass --confirm-test")
    if len(set(x.models))!=len(x.models) or "qwen" not in x.models:
        parser.error("Include qwen and use unique names")
    cfg = SET["models"]
    for m in x.models:
        rates = cfg[m]["rates"]
        if rates is not None and (not isinstance(rates,list) or len(rates)!=3 or
            not all(type(v) in (float,int) and math.isfinite(v) and v>=0 for v in rates)):
            parser.error("Expected three nonnegative USD rates per million tokens")
    auth = {m:credentials(m) for m in x.models}
    split = "dev" if x.split=="smoke" else x.split
    rows = examples(split)
    if x.split=="smoke":
        rows = [e for tag in sorted(TAGS) for e in [r for r in rows if r["tags"][0]==tag][:2]]
    for e in rows:
        ctx,fields=context(e["input"])
        render(e["input"],fields,target(e,fields))
    x.out.mkdir(parents=True,exist_ok=False)
    files=[REF,DATA/f"{split}.jsonl",ROOT/"prompt.txt",ROOT/"run.py",ROOT/"report.py"]
    meta=dict(split=x.split,models=x.models,ids=[e["id"] for e in rows],settings=SET,
              python=platform.python_version(),hashes={p.name:sha(p.read_bytes()) for p in files})
    (x.out/"config.json").write_text(dumps(meta),encoding="utf8")
    with (x.out/"journal.jsonl").open("w",encoding="utf8") as log:
        for i,e in enumerate(rows):
            j=i%len(x.models)
            for m in x.models[j:]+x.models[:j]:
                r=perform(e,m,cfg[m]["model"],auth[m])
                print(i+1,m,r["status"],flush=True)
                line = dumps(r)
                for url,key in auth.values():
                    for private in (url.removesuffix("/chat/completions"),key):
                        if len(private)>5:
                            line=line.replace(private,"[redacted]")
                print(line,file=log,flush=True)
                if r["status"] in ("http_400","http_401","http_402","http_403","http_404","http_422","http_429"):
                    raise SystemExit("Provider stopped run. Partial journal retained.")


if __name__=="__main__":
    main()

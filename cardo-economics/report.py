"""Offline replay of captured usage, outcomes and wall times."""
import json, sys, csv, math, collections, datetime
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def quantile(xs,p):
    x=sorted(xs)
    if not x:
        return None
    h=(len(x)-1)*p
    return x[int(h)]+(h-int(h))*(x[math.ceil(h)]-x[int(h)])


def price(c,model):
    if isinstance(c.get("billed"),(float,int)) and c["billed"]>=0 and math.isfinite(c["billed"]):
        return c["billed"],"provider"
    rates=model["rates"]
    if "peak" in model:
        t=datetime.datetime.fromisoformat(c["utc"])
        if t.weekday()<5 and t.hour in (1,2,3,6,7,8,9):
            rates=model["peak"]
    i,h,o=c.get("input"),c.get("cached"),c.get("output")
    if None in (rates,i,o):
        return None,"missing"
    if h is None:
        if rates[0]!=rates[1]:
            return None,"missing_cache"
        h=0
    if not 0<=h<=i or o<0:
        raise ValueError("Invalid usage")
    return ((i-h)*rates[0]+h*rates[1]+o*rates[2])/1e6,str(rates)


def total(xs):
    return None if None in xs else sum(xs)


def aggregate(r,m,ext):
    calls=r["calls"]
    cost=total([price(c,m)[0] for c in calls]+[ext])
    i,o=[total([c.get(k) for c in calls]) for k in ("input","output")]
    return dict(model=r["model"],id=r["id"],status=r["status"],solved=r["solved"],
                seconds=r["seconds"],calls=len(calls),input=i,output=o,total=total([i,o]),usd=cost)


def server(rows,cfg):
    h=cfg["server"]
    solved=sum(r["solved"] for r in rows)
    if not solved or any(r["total"] is None for r in rows):
        return None
    seconds=sum(r["input"]/h["prefill"]+r["output"]/h["decode"]+r["calls"]*h["overhead_s"] for r in rows)/solved
    fixed=(h["purchase"]/h["months"]+h["hosting"]+h["maintenance"]+
           h["idle_kw"]*h["hours"]*h["usd_kwh"])
    unit=((h["busy_kw"]-h["idle_kw"])*h["usd_kwh"]*seconds/3600+
          cfg["external_per_run"]*len(rows)/solved)
    capacity=int(h["hours"]*3600*h["availability"]/h["peak_factor"]/seconds)
    return fixed,unit,capacity,seconds


def plot(out,lines,s,pilot,notes):
    fig,ax=plt.subplots(figsize=(11,6),layout="constrained")
    F,v,cap,seconds=s
    end=max(cap,pilot)*1.05
    ax.plot([0,cap],[F,F+v*cap],label="Qwen3.6-27B Q4_K_M · RTX 4090",color="black",lw=2)
    ax.axvline(pilot,color="teal",ls=":",label=f"Пилот {pilot:,}")
    ax.axvline(cap,color="gray",ls="--",label=f"Предел {cap:,}")
    notes.append(f"Сервер: {F:.2f} USD/мес + {v:.9f} USD × N. {seconds:.3f} с на решение. Предел {cap:,}.")
    for j,(name,(f,c)) in enumerate(lines.items()):
        line,=ax.plot([0,end],[f,f+c*end],label=name+" API")
        x=(F-f)/(c-v) if c!=v else None
        if x is not None and 0<=x<=cap:
            ax.scatter(x,F+v*x,color=line.get_color(),zorder=4)
            ax.annotate(f"{name} {x:,.0f}",(x,F+v*x),xytext=(0,12+j*14),textcoords="offset points",ha="right")
        a,b=1,cap
        if x is not None and c>v:
            a=max(a,math.floor(x)+1)
        elif x is not None:
            b=min(b,math.ceil(x)-1)
        elif f<=F:
            b=0
        win=f"{a:,}–{b:,}" if a<=b else "нет экономии в пределах мощности"
        notes.append(f"Против {name} сервер дешевле: {win}. Пересечение: "+(f"{x:,.1f}" if x is not None and x>=0 else "нет положительного")+".")
    ax.set(xlabel="Решённых задач за месяц",ylabel="Полные расходы, USD / месяц",xlim=(0,end),ylim=(0,None),title="Cardo · Стоимость обработки запросов")
    ax.grid(alpha=.22)
    ax.legend()
    fig.savefig(out/"cost.png",dpi=170)
    plt.close(fig)


def table(out,file,rows):
    with (out/file).open("w",encoding="utf8",newline="") as fp:
        w=csv.DictWriter(fp,fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)


def report(out):
    meta=json.loads((out/"config.json").read_text(encoding="utf8"))
    cfg=meta["settings"]
    raw=list(map(json.loads,(out/"journal.jsonl").read_text(encoding="utf8").splitlines()))
    if "qwen" not in meta["models"] or cfg["models"]["qwen"]["model"]!="qwen/qwen3.6-27b":
        raise ValueError("This report requires a Qwen3.6-27B run. Use the original report.py for older experiments.")
    expected={(m,i) for i in meta["ids"] for m in meta["models"]}
    if {(r["model"],r["id"]) for r in raw}!=expected or len(raw)!=len(expected):
        raise ValueError("Incomplete or duplicated cohort")
    pilot=cfg["pilot"]
    notes=[f'# Cardo · {meta["split"]} · {pilot} решений/мес','',
           'Все суммы в USD. Пустое значение означает, что данных недостаточно.',
           '', '| API | Запуски | Решено | Расходы | На решение | Месяц | Полная цена за решение | p95, с |',
           '|---|---:|---:|---:|---:|---:|---:|---:|']
    details,qs,allrows,ledger,lines,eligible=[],[],[],[],{},{}
    s=None
    for m in meta["models"]:
        model=cfg["models"][m]
        batch=[r for r in raw if r["model"]==m]
        rs=[aggregate(r,model,cfg["external_per_run"]) for r in batch]
        allrows.extend(rs)
        n=len(rs)
        k=sum(r["solved"] for r in rs)
        money=total([r["usd"] for r in rs])
        unit=money/k if k and money is not None else None
        budget=None
        p95=quantile([r["seconds"] for r in rs],.95)
        if unit is not None:
            lines[m]=(model["fixed"],unit)
            budget=model["fixed"]+unit*pilot
            if p95<=cfg["wait_s"]:
                eligible[m]=budget
        def fmt(x):
            return "" if x is None else f"{x:.8f}"
        notes.append(f'|{m}|{n}|{k}|{fmt(money)}|{fmt(unit)}|{fmt(budget)}|{fmt(None if budget is None else budget/pilot)}|{p95:.3f}|')
        for metric in ("seconds","input","output","total"):
            xs=[r[metric] for r in rs if r[metric] is not None]
            qs.append(dict(model=m,metric=metric,n=len(xs),missing=n-len(xs),
                           **{f"p{p}":quantile(xs,p/100) for p in (50,90,95)}))
        detail=f'{m} · {model["model"]} · {model["provider"]}. Исходы {dict(collections.Counter(r["status"] for r in rs))}.'
        calls=[c for r in batch for c in r["calls"]]
        details.append(detail+f' Попытки {dict(collections.Counter(c["status"] for c in calls))}. Без цены {sum(r["usd"] is None for r in rs)}.')
        for r in batch:
            for c in r["calls"]:
                usd,basis=price(c,model)
                ledger.append(dict(model=m,id=r["id"],**{key:c.get(key) for key in
                    ("attempt","utc","seconds","status","input","cached","output","returned","provider","fingerprint")},usd=usd,basis=basis))
        example=next((r for r in rs if r["usd"] is not None),None)
        if example:
            parts=[f'{l["usd"]:.10f}' for l in ledger if l["model"]==m and l["id"]==example["id"]]
            details.append(f'{example["id"]} ({m}), строки calls.csv: '+" + ".join(parts)+f' + {cfg["external_per_run"]} = {example["usd"]:.10f} USD.')
        if m=="qwen" and all(c.get("input") is not None and c["input"]+cfg["max_tokens"]<=cfg["server"]["context"] for c in calls):
            s=server(rs,cfg)
    table(out,"runs.csv",allrows)
    table(out,"calls.csv",ledger)
    table(out,"quantiles.csv",qs)
    notes+=["",*details,"","Квантили линейные, позиция (n−1)p. При n=150 выше p95 около 8 точек. Оценка чувствительна к единичным задержкам. На smoke вывод предварительный.",""]
    notes.extend(["","## Квантили","", "| API | Показатель | n | Пропуски | p50 | p90 | p95 |","|---|---|---:|---:|---:|---:|---:|"])
    for q in qs:
        notes.append("|"+"|".join(str(round(v,4)) if isinstance(v,float) else str(v) if v is not None else "" for v in q.values())+"|")
    notes.extend(["","## Экономика",""])
    if s and lines:
        plot(out,lines,s,pilot,notes)
        h=cfg["server"]
        notes.append(f'Сервер RTX 4090 · {h["model"]}. Принято {h["prefill"]} токенов/с на входе и {h["decode"]} на выходе. [Замеры, таблица 6]({h["benchmark"]}).')
        notes.append(f"На пилоте сервер стоит {s[0]+s[1]*pilot:.2f} USD/мес." if pilot<=s[2] else "Одного сервера недостаточно.")
        qwen_calls=[c for r in raw if r["model"]=="qwen" for c in r["calls"]]
        notes.append(f'Максимальная длина входа Qwen3.6-27B {max(c["input"] for c in qwen_calls)}, выхода {max(c["output"] for c in qwen_calls)} токенов. Сравните с лимитом контекста и длинами опубликованного теста.')
        notes.append("![Расходы](cost.png)")
    else:
        notes.append("Нет оценки сервера или цен. Проверьте полноту usage и окно контекста.")
    if len(lines)!=len(meta["models"]):
        notes.append("Сравнение неполное. Проверьте пропуски цен и число решений.")
    if lines:
        notes.append("Минимальный бюджет API среди рассчитанных на пилоте — "+min(lines,key=lambda m:sum([lines[m][0],lines[m][1]*pilot]))+".")
    if eligible:
        best=min(eligible,key=eligible.get)
        notes.append(f'При p95 ≤ {cfg["wait_s"]} с выбираем API {best} среди измеренных вариантов в пределах SLA.')
        if s:
            f,v,cap,_=s
            first=next((i for i in range(1,cap+1) if f+v*i<min(a+b*i for a,b in lines.values())),None)
            notes.append(f"Проверить локальную задержку и качество при {first:,} решениях/мес." if first else "Сервер не обходит самый дешёвый API в пределах мощности. Пересмотреть при изменении тарифов или оборудования.")
    else:
        notes.append("Нет подтверждённого кандидата в пределах бюджета ожидания.")
    notes += ["","## Источники и параметры","",f'Срез тарифов {cfg["as_of"]}. Подробности и допущения в README.md и config.json.']
    for name in meta["models"]:
        model=cfg["models"][name]
        notes.append(f'- {name}: {model["source"] or "тариф не задан"} · {model["rates"]} USD за млн токенов (вход, кэш, выход).')
    (out/"report.md").write_text("\n".join(notes)+"\n",encoding="utf8")


if __name__=="__main__":
    report(Path(sys.argv[1]))

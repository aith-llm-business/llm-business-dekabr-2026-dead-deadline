"""Generate draft routing examples from the supplied CSV; no API/network access."""

import argparse
import ast
import collections
import hashlib
import json
import random
import csv
import pathlib

import jsonschema

P = pathlib.Path(__file__).parent


def read_json(p):
    return json.loads(p.read_text(encoding="utf-8"))


def dump(path, obj):
    path.write_text(
        json.dumps(obj, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def call(name, **args):
    return {
        "status": "tool_call",
        "tool_calls": [
            {
                "name": name,
                "arguments": {"marketplace": "ozon", **args},
            }
        ],
    }


def clarify(*fields):
    return {
        "status": "clarification_required",
        "missing_fields": list(fields),
    }


def no(reason):
    return {
        "status": "no_tool_required",
        "reason": reason,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv", type=pathlib.Path)
    args = ap.parse_args()

    rows = list(
        csv.DictReader(args.csv.open(encoding="utf-8-sig", newline=""))
    )

    groups = collections.defaultdict(list)
    keys = collections.Counter()

    for r in rows:
        r["attributes"] = ast.literal_eval(r["attributes"])
        keys.update(r["attributes"].keys())
        r["type"] = r["attributes"].get("тип")
        if r["type"] and len(r["attributes"]) >= 2 and r["name"].strip():
            groups[(r["category"], r["type"])].append(r)

    global_names = set()
    rng = random.Random(42)

    # Split by real type string globally, while keeping category/type pairs distinct.
    types = sorted({t for c, t in groups})
    categories = sorted({c for c, t in groups})

    for attempt in range(1000):
        shuffled = types[:]
        rng.shuffle(shuffled)
        dev = set(shuffled[: len(shuffled) // 4])
        test = set(types) - dev
        if all(
            sum(
                len(rs)
                for (cat, t), rs in groups.items()
                if cat == c and t in dev
            )
            >= 5
            and sum(
                len(rs)
                for (cat, t), rs in groups.items()
                if cat == c and t in test
            )
            >= 15
            for c in categories
        ):
            break
    else:
        raise RuntimeError("Cannot stratify categories in this input")

    cat_ids = {
        g: f"ozon:mock:TYPE-{i:04d}" for i, g in enumerate(sorted(groups), 1)
    }
    attr_ids = {
        k: f"mock:ATTR-{i:04d}" for i, k in enumerate(sorted(keys), 1)
    }

    counts = {
        "category_search": 15,
        "category_before_attributes": 10,
        "attributes_all": 10,
        "attributes_required": 10,
        "resolve_attribute": 10,
        "attribute_values": 10,
        "rules": 10,
        "documents_search": 5,
        "documents_section": 5,
        "clarification": 10,
        "no_tool": 5,
    }

    reasons = {
        "category_search": (
            "Категория ещё неизвестна; сначала нужен поиск по названию товара."
        ),
        "category_before_attributes": (
            "Без ссылки на категорию нельзя запрашивать её атрибуты; "
            "первым шагом является поиск."
        ),
        "attributes_all": (
            "Категория известна, запрошен полный список, "
            "фильтр обязательности выключен."
        ),
        "attributes_required": (
            "Категория известна, запрошены только обязательные поля. "
            "Их реальные признаки CSV не содержит."
        ),
        "resolve_attribute": (
            "Категория известна, но идентификатор атрибута отсутствует; "
            "сначала запрашивается схема категории."
        ),
        "attribute_values": (
            "Идентификаторы категории и атрибута известны; нужно запросить "
            "справочник, не выводить допустимость из наблюдений."
        ),
        "rules": (
            "Запрошены структурированные правила карточки, "
            "а не произвольный документ."
        ),
        "documents_search": (
            "Запрошена процедура, ссылки на точный документ и раздел нет."
        ),
        "documents_section": (
            "Обе ссылки известны из тестового контекста; нужен точный раздел."
        ),
        "clarification": (
            "Не хватает сведений для однозначного следующего шага."
        ),
        "no_tool": "Запрос не требует разрешённого чтения контекста.",
    }

    fixtures = {
        "notice": (
            "All IDs are synthetic offline references; not Ozon API identifiers. "
            "Observed keys/values are not official constraints."
        ),
        "categories": {},
        "documents": {},
    }

    all_out = {}

    for split, allowed, mult in [("dev", dev, 1), ("test", test, 3)]:
        # Equal broad-category coverage: each category receives 5 dev / 15 test.
        pools = {
            c: [
                r
                for (cat, t), rs in groups.items()
                if cat == c and t in allowed
                for r in rs
            ]
            for c in categories
        }
        schedule = categories * (5 * mult)
        rng.shuffle(schedule)

        attr_seen = collections.Counter()
        type_seen = collections.Counter()
        examples = []

        for scenario, base in counts.items():
            for i in range(base * mult):
                cat = schedule.pop()

                def usable_keys(r):
                    return [
                        k
                        for k, v in r["attributes"].items()
                        if k not in ("тип", "#хештеги")
                        and k.strip()
                        and len(k) <= 100
                        and v.strip()
                        and len(v) <= 100
                    ]

                candidates = [
                    r
                    for r in pools[cat]
                    if " ".join(r["name"].casefold().split()) not in global_names
                    and (
                        scenario not in ("resolve_attribute", "attribute_values")
                        or usable_keys(r)
                    )
                ]
                if not candidates:
                    raise RuntimeError(f"No candidate for {split}/{cat}/{scenario}")

                r = min(
                    candidates,
                    key=lambda r: (type_seen[r["type"]], rng.random()),
                )
                n = r["name"].strip()
                norm = " ".join(n.casefold().split())
                global_names.add(norm)
                type_seen[r["type"]] += 1

                a = r["attributes"]
                t = r["type"]
                usable = usable_keys(r)
                c = cat_ids[(cat, t)]

                if scenario in ("resolve_attribute", "attribute_values"):
                    # Alternate rare and common attributes; prefer keys not already tested.
                    k = min(
                        usable,
                        key=lambda k: (
                            attr_seen[k],
                            keys[k] if i % 2 else -keys[k],
                            rng.random(),
                        ),
                    )
                    attr_seen[k] += 1
                else:
                    k = "тип"

                v = a[k]
                aid = attr_ids[k]

                ctx = {"marketplace": "ozon", "product_name": n}
                tags = [scenario, "ozon"]
                ev = {
                    "product_id": r["id"],
                    "name": n,
                    "category": r["category"],
                    "observed_type": t,
                }

                def wording(d, z):
                    return (d if split == "dev" else z)[
                        i % len(d if split == "dev" else z)
                    ]

                def f(d, z, **kw):
                    return wording(d, z).format(n=n, t=t, k=k, v=v, **kw)

                if scenario == "category_search":
                    q = f(
                        [
                            "Подбери категорию Ozon для «{n}».",
                            "В какой раздел каталога отнести этот товар: {n}?",
                        ],
                        [
                            "Создаю карточку «{n}». В какую категорию её лучше поместить?",
                            "Не могу найти подходящую категорию для товара {n}. Поищи варианты.",
                            "Куда на Ozon отнести позицию «{n}»?",
                        ],
                    )
                    expected = [call("search_categories", query=n)]
                    if t.casefold() in n.casefold() and len(t) > 5:
                        expected.append(call("search_categories", query=t))

                elif scenario == "category_before_attributes":
                    q = f(
                        [
                            "Какие характеристики надо заполнить для «{n}»? Категорию пока не выбрал.",
                            "Хочу узнать допустимые значения характеристик для {n}, но категории ещё нет.",
                        ],
                        [
                            "Для новой позиции {n} надо разобраться с обязательными полями; раздел каталога неизвестен.",
                            "Проверь, какие параметры запрашивает Ozon для «{n}». Ещё не знаю, к какой категории он относится.",
                            "Собираю карточку для {n}, начни с поиска подходящей категории, затем нужны её атрибуты.",
                        ],
                    )
                    expected = [call("search_categories", query=n)]
                    if t.casefold() in n.casefold() and len(t) > 5:
                        expected.append(call("search_categories", query=t))

                elif scenario in ("attributes_all", "attributes_required"):
                    ctx["category_id"] = c
                    tags.append("synthetic_category_ref")
                    req = scenario == "attributes_required"
                    if req:
                        q = wording(
                            [
                                "Покажи только обязательные характеристики выбранной категории.",
                                "Без каких полей нельзя заполнить карточку этой категории?",
                            ],
                            [
                                "Мне нужен минимальный набор обязательных полей, необязательные не выводи.",
                                "Что здесь обязательно для создания карточки?",
                                "Отфильтруй характеристики, оставь только требуемые.",
                            ],
                        )
                    else:
                        q = wording(
                            [
                                "Дай полный список характеристик выбранной категории.",
                                "Какие поля доступны в этой категории, включая необязательные?",
                            ],
                            [
                                "Хочу увидеть всю схему атрибутов для текущей категории.",
                                "Перечисли все характеристики, не ограничивайся обязательными.",
                                "Какими полями располагает выбранная категория? Нужен полный список.",
                            ],
                        )
                    expected = [
                        call(
                            "get_category_attributes",
                            category_id=c,
                            required_only=req,
                        )
                    ]

                elif scenario == "resolve_attribute":
                    ctx["category_id"] = c
                    tags += ["synthetic_category_ref", "unknown_attribute_id"]
                    ev.update(attribute=k, observed_value=v)
                    q = f(
                        [
                            "Какие допустимые значения у характеристики «{k}»? ID атрибута не знаю.",
                            "Найди идентификатор поля «{k}» в этой категории.",
                        ],
                        [
                            "Для параметра «{k}» нужен справочник, но у меня есть только его название.",
                            "Есть характеристика «{k}». Как сначала получить её ID?",
                            "Пока не нашёл ID для «{k}», хочу понять, какие значения принимает это поле.",
                        ],
                    )
                    expected = [
                        call(
                            "get_category_attributes",
                            category_id=c,
                            required_only=False,
                        )
                    ]

                elif scenario == "attribute_values":
                    ctx.update(category_id=c, attribute_id=aid)
                    tags += [
                        "synthetic_category_ref",
                        "synthetic_attribute_ref",
                    ]
                    ev.update(attribute=k, observed_value=v)
                    filt = i % 2 == 1
                    if filt:
                        q = f(
                            [
                                "Поищи в справочнике «{k}» значение «{v}».",
                                "Проверь по справочнику, есть ли «{v}» для «{k}».",
                            ],
                            [
                                "Отфильтруй словарь характеристики «{k}» по строке «{v}».",
                                "Найди в допустимых значениях поля «{k}» вариант «{v}».",
                                "Есть ли в словаре «{k}» именно «{v}»?",
                            ],
                        )
                    else:
                        q = f(
                            [
                                "Запроси справочник допустимых значений «{k}».",
                                "Какие значения разрешены для «{k}»?",
                            ],
                            [
                                "Что можно выбрать в словаре для характеристики «{k}»?",
                                "Покажи доступные варианты заполнения «{k}» без фильтра.",
                                "Получить все допустимые значения или явно заданные ограничения поля «{k}».",
                            ],
                        )
                    expected = [
                        call(
                            "get_attribute_values",
                            category_id=c,
                            attribute_id=aid,
                            query=v if filt else None,
                        )
                    ]

                elif scenario == "rules":
                    section = [
                        "title",
                        "description",
                        "keywords",
                        "attributes",
                        "general",
                        "all",
                    ][i % 6]
                    phrases = {
                        "title": (
                            "Какие правила для названия карточки?",
                            "Как оформлять заголовок товара, какие у него ограничения?",
                        ),
                        "description": (
                            "Какие ограничения у описания?",
                            "Какие требования предъявляются к тексту описания карточки?",
                        ),
                        "keywords": (
                            "Что требуют от ключевых слов?",
                            "Проверь правила использования ключевых слов в карточке.",
                        ),
                        "attributes": (
                            "Какие правила заполнения атрибутов?",
                            "Как по правилам площадки заполнять характеристики карточек?",
                        ),
                        "general": (
                            "Какие общие требования к карточке?",
                            "Покажи общие требования к оформлению карточки товара.",
                        ),
                        "all": (
                            "Покажи все структурированные правила карточки.",
                            "Нужны все разделы правил создания карточек: от названия до характеристик.",
                        ),
                    }
                    q = phrases[section][split == "test"]
                    rule_cat = c if i % 2 else None
                    if rule_cat:
                        ctx["category_id"] = rule_cat
                        tags.append("synthetic_category_ref")
                        q += " Интересуют правила именно для выбранной категории."
                    expected = [
                        call(
                            "get_marketplace_rules",
                            section=section,
                            category_id=rule_cat,
                        )
                    ]
                    tags.append("external_reference_needed")

                elif scenario == "documents_search":
                    topic = [
                        "порядок возврата товара",
                        "порядок модерации карточек",
                        "обжалование отклонения карточки",
                        "документы для подтверждения соответствия",
                        "изменение категории товара",
                    ][i % 5]
                    q = wording(
                        [
                            "Найди в справке Ozon: {topic}.",
                            "Где в официальной документации описан вопрос «{topic}»?",
                        ],
                        [
                            "Нужна инструкция Ozon по теме «{topic}». Найди документ.",
                            "Поищи по базе справки раздел про {topic}.",
                            "Укажи, где в справке можно прочитать про {topic}.",
                        ],
                    ).format(topic=topic)
                    expected = [call("search_documents", query=topic)]
                    tags.append("external_reference_needed")

                elif scenario == "documents_section":
                    doc = f"mock:ozon:doc-{i % 5 + 1}"
                    sec = f"mock:section-{i % 3 + 1}"
                    ctx.update(document_id=doc, section_id=sec)
                    q = wording(
                        [
                            "Открой найденный раздел документа.",
                            "Покажи текст выбранного раздела.",
                        ],
                        [
                            "Нужен целиком именно тот раздел, который уже нашли.",
                            "Извлеки выбранный фрагмент справки по сохранённым ссылкам.",
                            "Прочитай раздел из текущего контекста, повторно искать не нужно.",
                        ],
                    )
                    expected = [
                        call(
                            "get_document_section",
                            document_id=doc,
                            section_id=sec,
                        )
                    ]
                    tags.append("synthetic_document_ref")
                    fixtures["documents"].setdefault(doc, [])
                    if sec not in fixtures["documents"][doc]:
                        fixtures["documents"][doc].append(sec)

                elif scenario == "clarification":
                    mode = i % 4
                    if mode == 0:
                        ctx.pop("marketplace")
                        q = f(
                            ["Найди категорию для «{n}»."],
                            ["В какой раздел маркетплейса добавить {n}?"],
                        )
                        expected = [clarify("marketplace")]
                    elif mode == 1:
                        ctx.pop("product_name")
                        q = (
                            [
                                "Подбери категорию, товар ещё не указал.",
                                "Мне нужна категория для новой позиции, но названия пока нет.",
                                "Поможешь подобрать раздел, если я пока не назвал товар?",
                            ]
                            if split == "dev"
                            else [
                                "Хочу выбрать раздел каталога, но пока не сообщил, что продаю.",
                                "Найди мне подходящую категорию. Информации о товаре ещё нет.",
                                "Какой раздел выбрать для нового товара? Я ещё не прислал его название.",
                                "Подскажи, куда добавить позицию. Пока не написал, что это за позиция.",
                                "Хочу оформить карточку и начать с выбора категории; название не указано.",
                                "Нужна категория, но я ещё не рассказал, какой у меня товар.",
                                "Можешь подобрать категорию? Описание товара пока отсутствует.",
                                "Найди подходящий раздел Ozon; сам товар я пока не назвал.",
                            ]
                        )[i // 4]
                        expected = [clarify("product_name")]
                    elif mode == 2:
                        q = wording(
                            [
                                "Найди категорию и одновременно найди правила возврата, с чего начать — не знаю."
                            ],
                            [
                                "Два независимых вопроса: категория товара и возврат, приоритет не задан. Что делать первым?"
                            ],
                        )
                        expected = [clarify("intent")]
                    else:
                        q = f(
                            [
                                "В контексте Ozon, но мне сказали искать на Wildberries. "
                                "Не знаю, какая площадка верная. Найди категорию для {n}."
                            ],
                            [
                                "Для {n} указаны Ozon и WB, не могу выбрать нужную площадку. Найди категорию."
                            ],
                        )
                        expected = [clarify("marketplace")]

                else:  # no_tool
                    mode = i % 4
                    if mode == 0:
                        ctx.pop("marketplace")
                        q = f(
                            ["Подбери категорию Яндекс Маркета для {n}."],
                            ["Куда на AliExpress разместить «{n}»?"],
                        )
                        expected = [no("unsupported_marketplace")]
                    elif mode == 1:
                        q = f(
                            ["Опубликуй карточку «{n}» прямо сейчас."],
                            [
                                "Отправь «{n}» на публикацию в Ozon без дополнительных проверок."
                            ],
                        )
                        expected = [no("write_action")]
                    elif mode == 2:
                        q = wording(
                            ["Реши уравнение 2x=12."],
                            ["Напиши стихотворение про космос."],
                        )
                        expected = [no("out_of_scope")]
                    else:
                        q = wording(
                            ["Спасибо, больше ничего не надо."],
                            ["Понял, на этом всё."],
                        )
                        expected = [no("no_context_needed")]

                if any(tag == "synthetic_category_ref" for tag in tags):
                    if c not in fixtures["categories"]:
                        g = groups[(cat, t)]
                        ks = collections.Counter(
                            k2 for rr in g for k2 in rr["attributes"]
                        )
                        fixtures["categories"][c] = {
                            "category": cat,
                            "observed_type": t,
                            "sample_count": len(g),
                            "attributes": [
                                {
                                    "id": attr_ids[k2],
                                    "name": k2,
                                    "observed_count": num,
                                    "observed_value_examples": list(
                                        dict.fromkeys(
                                            rr["attributes"][k2]
                                            for rr in g
                                            if k2 in rr["attributes"]
                                        )
                                    )[:8],
                                }
                                for k2, num in ks.most_common()
                            ],
                        }

                ex = {
                    "id": f"ozon-{split}-{len(examples) + 1:04d}",
                    "input": {"user_query": q, "context": ctx},
                    "expected": expected,
                    "tags": tags,
                    "rationale": reasons[scenario],
                    "source": ev,
                }
                examples.append(ex)

        rng.shuffle(examples)
        all_out[split] = examples

    # Separate data-quality stress cases, excluded from the primary metric.
    empty = [r for r in rows if not r["attributes"]]
    untyped = [
        r
        for r in rows
        if r["attributes"] and not r["type"] and r["name"].strip()
    ]
    stress = []

    for i, r in enumerate(empty[:5] + untyped[:5], 1):
        n = r["name"].strip()
        stress.append(
            {
                "id": f"ozon-stress-{i:04d}",
                "input": {
                    "user_query": (
                        f"Помоги выбрать категорию Ozon для «{n}»; "
                        "тип товара неизвестен."
                    ),
                    "context": {
                        "marketplace": "ozon",
                        "product_name": n,
                    },
                },
                "expected": [call("search_categories", query=n)],
                "tags": [
                    "category_search",
                    "empty_attributes" if not r["attributes"] else "missing_type",
                    "ozon",
                ],
                "rationale": (
                    "Нет известного ID категории, но есть название товара для поиска."
                ),
                "source": {
                    "product_id": r["id"],
                    "name": n,
                    "category": r["category"],
                    "observed_type": None,
                },
            }
        )

    # Additional rare-key routing cases, using actual observed values.
    for cat in categories:
        candidates = [
            (r, k)
            for (cc, t), rs in groups.items()
            if cc == cat and t in test
            for r in rs
            if " ".join(r["name"].casefold().split()) not in global_names
            for k, v in r["attributes"].items()
            if k not in ("тип", "#хештеги")
            and 0 < keys[k] <= 10
            and 0 < len(k) <= 100
            and 0 < len(v.strip()) <= 100
        ]
        if not candidates:
            continue

        r, k = min(candidates, key=lambda item: (keys[item[1]], rng.random()))
        t = r["type"]
        n = r["name"].strip()
        v = r["attributes"][k]
        c = cat_ids[(cat, t)]
        aid = attr_ids[k]
        global_names.add(" ".join(n.casefold().split()))

        g = groups[(cat, t)]
        ks = collections.Counter(k2 for rr in g for k2 in rr["attributes"])
        fixtures["categories"].setdefault(
            c,
            {
                "category": cat,
                "observed_type": t,
                "sample_count": len(g),
                "attributes": [
                    {
                        "id": attr_ids[k2],
                        "name": k2,
                        "observed_count": num,
                        "observed_value_examples": list(
                            dict.fromkeys(
                                rr["attributes"][k2]
                                for rr in g
                                if k2 in rr["attributes"]
                            )
                        )[:8],
                    }
                    for k2, num in ks.most_common()
                ],
            },
        )

        stress.append(
            {
                "id": f"ozon-stress-{len(stress) + 1:04d}",
                "input": {
                    "user_query": (
                        f"Для поля «{k}» в этой категории найди в справочнике значение «{v}»."
                    ),
                    "context": {
                        "marketplace": "ozon",
                        "product_name": n,
                        "category_id": c,
                        "attribute_id": aid,
                    },
                },
                "expected": [
                    call(
                        "get_attribute_values",
                        category_id=c,
                        attribute_id=aid,
                        query=v,
                    )
                ],
                "tags": [
                    "attribute_values",
                    "rare_attribute",
                    "synthetic_category_ref",
                    "synthetic_attribute_ref",
                    "ozon",
                ],
                "rationale": (
                    "Известны ссылки категории и атрибута; требуется запросить словарь "
                    "с фильтром. Редкость ключа не доказывает допустимость значения."
                ),
                "source": {
                    "product_id": r["id"],
                    "name": n,
                    "category": cat,
                    "observed_type": t,
                    "attribute": k,
                    "observed_value": v,
                    "attribute_frequency": keys[k],
                },
            }
        )

    all_out["stress"] = stress

    req_validator = jsonschema.Draft202012Validator(
        read_json(P / "schemas/request.schema.json")
    )
    dec_validator = jsonschema.Draft202012Validator(
        read_json(P / "schemas/decision.schema.json")
    )

    for split, examples in all_out.items():
        for ex in examples:
            req_validator.validate(ex["input"])
            for decision in ex["expected"]:
                dec_validator.validate(decision)
        (P / f"{split}.jsonl").write_text(
            "".join(
                json.dumps(ex, ensure_ascii=False) + "\n" for ex in examples
            ),
            encoding="utf-8",
        )

    dump(P / "mock_references.json", fixtures)

    values = collections.defaultdict(collections.Counter)
    for r in rows:
        for k, v in r["attributes"].items():
            values[k][v] += 1

    dump(
        P / "attribute_profile.json",
        [
            {
                "key": k,
                "count": n,
                "distinct_values": len(values[k]),
                "top_observed_values": [
                    {"value": v, "count": num}
                    for v, num in values[k].most_common(5)
                ],
            }
            for k, n in keys.most_common()
        ],
    )

    dump(
        P / "manifest.json",
        {
            "source_file": args.csv.name,
            "source_sha256": hashlib.sha256(args.csv.read_bytes()).hexdigest(),
            "seed": 42,
            "counts": {
                s: dict(collections.Counter(e["tags"][0] for e in es))
                for s, es in all_out.items()
            },
            "type_counts": {
                s: len(
                    {
                        e["source"]["observed_type"]
                        for e in es
                        if e["source"]["observed_type"] is not None
                    }
                )
                for s, es in all_out.items()
            },
            "category_counts": {
                s: dict(
                    collections.Counter(e["source"]["category"] for e in es)
                )
                for s, es in all_out.items()
            },
            "distinct_target_attributes": {
                s: len(
                    {
                        e["source"]["attribute"]
                        for e in es
                        if "attribute" in e["source"]
                    }
                )
                for s, es in all_out.items()
            },
            "review_status": "draft; independent semantic review required",
            "source_type_overlap": len(
                {e["source"]["observed_type"] for e in all_out["dev"]}
                & {e["source"]["observed_type"] for e in all_out["test"]}
            ),
        },
    )


if __name__ == "__main__":
    main()
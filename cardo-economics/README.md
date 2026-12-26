# Cardo · Checkpoint 3 · Cost per resolved seller request

[Russian setup guide](README.ru.md) · [Configuration](settings.json) · [Prompt](prompt.txt)

This archive contains a runnable experiment. No production measurements have been collected for checkpoint 3. The checkpoint 2 results describe a different task.

## Scope and predeclared outcome

One task produces the next useful step in preparing a listing. The program retrieves observed field names from the local checkpoint 2 catalog by category ID, calls one model with the seller request and context, validates its JSON plan and renders a Russian checklist, field lookup, evidence request or clarification. The model selects the action and, for name resolution, the field index. Only the renderer inserts catalog values. Values are examples. Seller approval and an official template are required to establish mandatory fields or permissible values.

Use [checkpoint 2 inputs](../cardo-deepseek-experiment/data/) without changing splits. Include every attributes_all, attributes_required, resolve_attribute, attribute_values and clarification case. This gives 50 dev and 150 test cases, with equal counts per task. Smoke takes two per task from dev. Category discovery, policy lookup and other routes fall outside this scenario. The dataset has no official rule text. The test mix is a pilot assumption. No tuning on test.

Success requires a renderable JSON plan with exactly the reference action and field. For all fields the output lists observed names. For a named field the correct index is matched to its original name or raw alias. For known IDs the output includes observed examples and asks for official confirmation. For mandatory fields the correct step requests a template. Clarifications must ask for the missing marketplace, priority or product name. Invalid plans, wrong decisions and unrecovered API errors fail. Expected labels and annotations stay outside the prompt.

## Run and audit

Use Python 3.12. Set OPENROUTER_API_KEY and DEEPSEEK_API_KEY in the process environment. See the [Russian guide](README.ru.md) for private GitHub Actions configuration.

```bash
cd cardo-economics
python -m pip install -r requirements.txt
python -m unittest -q
python run.py smoke
python report.py smoke
python run.py results --split test --confirm-test
python report.py results
```

Only run.py makes paid calls. All three models run by default. Model order rotates per example. One request at a time, max 1000 completion tokens, non-streaming, 60 s socket timeout and one retry after 1 s for transient or malformed responses. HTTP 429 honors Retry-After (default 10 s, stop above 120 s). Probes use a single attempt. A single Markdown fence around JSON is accepted. All three use temperature zero. DeepSeek thinking is disabled. For Qwen the request sets [reasoning.effort](https://openrouter.ai/docs/guides/best-practices/reasoning-tokens) to none. Confirm provider behavior with python run.py --probe qwen before collecting data. Other sampling settings follow each provider's defaults. Exact payload hashes and returned identifiers are recorded. Provider aliases may change. Replaying a journal requires no credentials and preserves recorded outcomes and timings.

Time spans per-request retrieval, serialization, network waits, retries and rendering via perf_counter. Startup and offline scoring are excluded. The anonymized journal records per-attempt usage and wall time, with no request headers or full gateway responses. runs.csv and calls.csv link by model and example ID. Sum input and output across attempts before linear interpolation at (n−1)p. Missing values are excluded per metric and counted. With n=150 the upper tail above p95 covers about eight observations. Inspect slow cases before extrapolating.

## Prices and decision rule

Snapshot 2026-12-26. Check again at execution. [Qwen3.6-27B](https://openrouter.ai/qwen/qwen3.6-27b) and [Gemma 3 12B IT](https://openrouter.ai/google/gemma-3-12b-it) use DeepInfra by default with fallback disabled. Standard Qwen pricing is USD 0.32 input and USD 3.20 output per million tokens, with no separate cache discount listed. The selected provider and rates are saved in config.json. The standard Gemma tariff has no separate cache discount. [Routing controls](https://openrouter.ai/docs/guides/routing/provider-selection). [DeepSeek Flash](https://api-docs.deepseek.com/quick_start/pricing/) has a weekday UTC peak from 01–04 and 06–10. Check Chinese holiday exemptions for runs in these windows. The implementation uses weekday rates absent a provider cost. Use the actual provider billing for exceptions.

Provider usage.cost in USD takes precedence. Otherwise charge ((input − cached) × input rate + cached × cache rate + output × output rate) / 1,000,000. Output includes billed reasoning within completion_tokens. Unknown charges propagate to the total. Costs include failed attempts and per-request external services. Local lookup has zero marginal service fees. Fixed API fees default to zero under pay-as-you-go. Adjust for subscriptions and any funding fees. The report includes a worked journal row and separate attempt costs. Divide all spend by successful tasks, with no unit cost at zero successes. At N successes monthly spend is fixed fees + N × unit cost. Divide by N for fully loaded unit cost.

[Checkpoint 1](../README.md) targets sellers with 50–500 SKUs. Assume 50 sellers × 20 new or updated SKUs/month × 3 resolved steps = 3,000 monthly. Neither adoption nor turnover has been measured. Choose the lowest complete API budget meeting the assumed p95 limit of 12 s. Check the server against Qwen3.6-27B API and the lower envelope of all API lines. Validate local latency and success before switching. If the threshold exceeds capacity, keep API service and revisit on price or hardware changes.

## Single-server scenario

- [Qwen3.6-27B weights](https://huggingface.co/Qwen/Qwen3.6-27B) and [Apache 2.0 license](https://huggingface.co/Qwen/Qwen3.6-27B/blob/main/LICENSE). Commercial self-hosting is allowed. Retain the license, applicable notices and change disclosures when redistributing. Use the same model locally with [Unsloth Q4_K_M weights](https://huggingface.co/unsloth/Qwen3.6-27B-GGUF/tree/main) for text only. API precision and revision may differ. Verify quality before switching.
- [Newegg price reference](https://www.newegg.com/p/pl?N=100019095&d=rtx+4090+gaming+desktop), 2026-12-26. Refurbished ABS TA13900K4090-2, i9-13900K, 32 GB RAM, 2 TB NVMe, RTX 4090 24 GB. Historical sold price USD 2,999.99, out of stock. This is a replacement-cost proxy.
- The 16.8 GB quantized file occupies approximately 15.65 GiB. For one 8,192-token slot, [Qwen configuration](https://huggingface.co/Qwen/Qwen3.6-27B/blob/main/config.json) implies 16 full-attention layers out of 64. FP16 KV for those layers uses 2 × 16 × 4 KV heads × 256 × 2 bytes × 8192 = 512 MiB. About 7.85 GiB of 24 GiB remains for recurrent state, workspaces, model buffers and runtime. This is a feasibility estimate. The report checks observed inputs plus the generation limit.
- [Blaze, Table 6, p. 16](https://arxiv.org/pdf/2612.13627#page=16) reports 2,312 prefill and 46.2 decode tokens/s for Qwen3.6-27B Q4_K_M on RTX 4090 without speculative decoding. Assume 1,500 and 32 tokens/s for planning to allow for runtime differences and prompt length. These are estimates for one concurrent sequence. Use measured API lengths for each call and check local performance before deployment.
- Assume 36 months, zero residual value, USD 25 placement and 35 maintenance monthly, 720 h, USD 0.15/kWh, 80 W idle and 550 W active at the wall. Fixed cost includes idle energy. Incremental cost uses the 470 W difference. Replace these assumptions with site quotes before purchasing.
- Sum input/1500 + output/32 + 0.15 s overhead across **all** attempts and divide by successful tasks to get server seconds per success. Assume the measured API token mix and success rate transfer. Use 90% availability and 3× peak headroom. Capacity is floor(720 × 3600 × 0.9 / (3 × seconds per success)). External service costs remain per attempted request. Stop the server line at capacity. Monthly intersections solve equality of fixed plus variable costs, with parallel lines handled separately.

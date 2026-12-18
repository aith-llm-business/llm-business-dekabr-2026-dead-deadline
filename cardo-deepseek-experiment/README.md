# Cardo Context Agent — DeepSeek checkpoint 2 experiment

This package tests the native next-tool decision, not a generated answer or tool execution. It does not call real marketplace APIs. The 100 dev / 300 test / 29 stress samples use real product names and observed attributes with synthetic opaque references.

The data were adapted from the previous draft benchmark to the cleaned profile: three primary test samples targeting excluded singleton keys were replaced with fields from the same real products. Canonical synthetic attribute IDs were assigned and local reference entries rebuilt with core/rare tier tags; rare stress targets were intentionally kept. Real Ozon schemas, constraints, required flags and official documents were not inferred. Before the final run independently review expected labels and allowed search alternatives, in particular the three changed samples (data/preparation.json). The benchmark was prepared with LLM-written templates; the course agreement requires independent review and a different model class from the evaluated solution.

Only the input field plus the English system prompt and six function schemas are sent to the model. Expected, source, tags, and the attribute registry remain local. The system prompt is a draft and may be refined on dev. Freeze it before test. A provider must support native function calls and allow ordinary textual JSON for clarification/no-tool cases. Textual JSON pretending to be a tool call is an error.

## Windows PowerShell

Install dependencies and run the offline unit tests (no API calls):

```powershell
python -m pip install -r requirements.txt
python -m unittest -v test_evaluate.py
```

The runner uses the official DeepSeek Chat API at https://api.deepseek.com/chat/completions. Default model: deepseek-flash (non-thinking). Set DEEPSEEK_API_KEY in your PowerShell session, not in source code or a committed file. If you already set this variable, skip the first command:

```powershell
$env:DEEPSEEK_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'DeepSeek API key' -AsSecureString)).Password
python run_experiment.py --model deepseek-flash --split dev --limit 10 --out runs/smoke
python run_experiment.py --model deepseek-flash --split dev --out runs/dev
python run_experiment.py --model deepseek-flash --split test --confirm-test --out runs/test
python run_experiment.py --model deepseek-flash --split stress --out runs/stress
```

All calls use tool_choice=auto, thinking disabled, temperature=0 and max_tokens=1024 by default. These settings are recorded in config.json. The script sends native tool schemas; strict mode is not enabled so schema deviations can be measured. No tool is actually executed. Each API call can incur charges. The output directories must be new. No API credentials are recorded in output. The provider endpoint is fixed and HTTP redirects are disabled.

Each call has 90-second timeout by default and no retries. HTTP 400/401/402/403/404/422/429 or transport failures halt the run with a partial report rather than silently counting unsent requests as failures. Repeat against dev only until the connection works. Provider errors on attempted requests count as errors; formal test must be complete, not only a partial run.

Official documentation: https://api-docs.deepseek.com/ and https://api-docs.deepseek.com/guides/tool_calls/ and https://api-docs.deepseek.com/guides/thinking_mode/.

## Results

Each run saves config.json (model ID, prompt/dataset/schema hashes, decoding parameters and timeout), predictions.jsonl (input, expected decision, native decision, response body, latency, scoring flags), and metrics.json (overall and per-tool/per-scenario TSA, APA, FMR and counts, reported token usage and returned model IDs).

TSA = correct route / N; APA = correct arguments / tool-required cases with correct route; FMR = fully correct decisions / N. A wrong tool is not included in the APA denominator; wrong schema with correctly identified native function is an argument failure. Optional defaults and normalized exact search phrases follow the original evaluation.md; no semantic paraphrase is accepted unless explicitly listed. No actual provider run was performed when preparing the package. Ten offline unit tests passed, including expected-vs-expected checks; these are tests of the evaluator, not measurements of LLM quality.

prepare_data.py is a reproducibility utility only (requires original CSV, original benchmark folder and preprocessing output directory). No need to run it during a normal experiment:
```powershell
python prepare_data.py "C:\path\to\items-for_gpt(1).csv" "C:\path\to\cardo-ozon-benchmark" "C:\path\to\cardo-attribute-preprocessing\output"
```

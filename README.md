# Cardo: Automated Product Listing Creation for Marketplaces

[Русская версия](./README.ru.md)

## Business Problem

Cardo is an LLM-powered service for preparing product listings for online marketplaces. Its target audience is small sellers (sole proprietors and self-employed individuals) with catalogs of 50–500 SKUs who create listings themselves or hire content managers and freelancers.

Currently, sellers manually write product titles and descriptions, select relevant keywords, and fill in product attributes according to the requirements of the selected category. When expanding to another marketplace, they have to repeat part of this work. Errors in attributes and text lead to rework, potential moderation rejections, and reduced search visibility. According to publicly available estimates, creating a listing for a single product can take anywhere from 30 minutes to several hours, resulting in substantial labor costs for catalogs containing dozens or hundreds of products.

Cardo aims to reduce the time and effort required to prepare listings, minimize errors and repeated revisions, and retain sellers' control over data accuracy and publication.

## Current Business Process (AS-IS)

The table below describes each step of product listing creation, from initial research to publication.

| Step | Actor | Action and input data | Output |
| --- | --- | --- | --- |
| 1. Information gathering | Seller | Collects product photos and information from their own materials or supplier documents | Source product data |
| 2. Schema selection | Seller / content manager | Selects the marketplace and category and reviews field and attribute requirements | Listing template |
| 3. Text preparation | Seller / content manager | Writes the product title and description and selects relevant keywords based on product properties | Listing text |
| 4. Attribute completion | Seller / content manager | Transfers product information into the fields of the category template | Draft listing |
| 5. Review and correction | Seller / content manager | Checks the draft against factual product data and marketplace requirements, correcting errors and omissions | Reviewed listing |
| 6. Upload and moderation | Seller, marketplace | The seller uploads the listing manually or using a template; the marketplace reviews it against its rules | Published listing or moderation feedback requiring revisions |

If moderation feedback is received, the seller returns to steps 3–5. When listing the product on a second marketplace, steps 2–6 are repeated according to that marketplace's requirements.

The main bottleneck is that steps 3–5 involve repetitive manual work. Errors and omissions increase preparation time, while differences between marketplaces make listings difficult to reuse.

## Target Business Process with Cardo (TO-BE)

The process starts at the same point: a seller wants to list a new product on a marketplace. Cardo receives a product photo, the selected marketplace and product category, and several basic fields, such as brand, material, dimensions, and price.

| Step | Actor | Action and input data | Output |
| --- | --- | --- | --- |
| 1. Information gathering | Seller | Uploads a photo and enters known factual product information | Source product data |
| 2. Schema selection | Seller + Cardo | The seller selects the marketplace and category; Cardo loads the corresponding supported field schema and rules | Listing template |
| 3. Text preparation | LLM | Uses source information and category constraints to generate a title, description, and relevant keywords | Draft text |
| 4. Attribute completion | LLM + Cardo | Maps verified information and available information from the photo to schema fields; flags unknown or uncertain values for clarification | Structured draft |
| 5. Review and correction | Cardo + seller | Cardo checks required fields, length limits, formats, and known prohibited words; the seller verifies accuracy, clarifies uncertain information, and approves the listing | Reviewed and approved listing |
| 6. Upload and moderation | Cardo + seller + marketplace | Cardo generates an Excel file using a supported template; the seller uploads it to the marketplace, which performs its own moderation | Published listing or moderation feedback requiring revisions |

If feedback is received, Cardo makes corrections and presents the revised listing to the seller. The prepared product information can be reused for other marketplaces.

## MVP Scope

- Generate product titles, descriptions, and keywords from photos and source information.
- Populate product attributes according to the schemas of supported categories on selected marketplaces.
- Validate formal requirements and flag missing or uncertain data.
- Allow sellers to manually edit and approve the results.
- Export approved listings to the selected marketplace's Excel template, including support for bulk uploads.
- Provide a web application and a Telegram bot. Their design and interfaces will be agreed upon at later stages of development.

Outside the initial MVP: promotional image generation, automatic publication of generated listings, and analytics for sales, prices, and inventory.

## Evaluation and Validation

We will compare manual listing preparation with Cardo-assisted preparation using the same set of products, the same category rules, and identical source data.

| Metric | Measurement method |
| --- | --- |
| Listing preparation time | Time from receiving source data to an approved listing, including manual corrections |
| Attribute completeness | Proportion of required fields populated with correct values |
| Rule compliance | Proportion of listings that meet all verifiable requirements before manual corrections |
| Factual accuracy | Proportion of reviewed attributes and claims that match verified product information |
| Manual effort | Number of fields requiring correction or clarification |

Cardo is expected to reduce listing preparation time and the number of errors without compromising the factual accuracy of the information provided. More specific metric requirements will be defined later.

## Checkpoint 2: Context Assembly

For the second checkpoint, we focused on gathering the information needed to prepare a product listing. We implemented Cardo Context Agent, which uses the seller's request and the available session context to select a tool and construct its call arguments. DeepSeek (`deepseek-flash`) is the agent model, while GPT-6.2 acts as the evaluator. GPT-6.2 was used to prepare test scenarios, review results and analyze errors; the metrics themselves are calculated programmatically by comparing the agent's decisions with the reference decisions. The tools and evaluation methodology are described in [Cardo Context Agent](./docs/context-agent.md) and the [evaluation protocol](./docs/evaluation.md).

For this assignment, we used data on 10,000 products from Ozon, which are included in the repository. The dataset covers 20 product categories and contains product names, identifiers, categories and attributes. Wildberries data were not used in the experiment: we were unable to obtain a comparable dataset from an open source or through authorized automated collection, and we chose not to circumvent the marketplace's restrictions. At the same time, we are not ruling out support for Wildberries; we will work on adding it as part of future project enhancements.

During preprocessing, we normalized attribute names, merged some semantically similar fields and moved singleton attributes into a separate fallback dictionary. As a result, the number of keys in the main dictionary decreased from 6,956 to 3,539 while retaining 97.24% of the original observations. Based on real products, we prepared 100 development examples, 300 held-out test examples and 29 edge cases. Category and attribute identifiers in the test scenarios are synthetic: the source dataset does not contain Ozon's official category schema or information about which attributes are mandatory.

At this stage, we wanted to determine how accurately the agent selects a tool and passes its arguments. We used the following metrics:

| Metric | Measurement method |
| --- | --- |
| Tool Selection Accuracy (TSA) | Proportion of requests with the correct tool or decision status |
| Argument Passing Accuracy (APA) | Proportion of tool-required requests with correct arguments among those for which the agent selected the correct tool |
| Full Match Rating (FMR) | Proportion of requests for which the agent's decision fully matches an accepted reference decision |

The initial development run showed that the agent did not always request clarification when the seller omitted the marketplace or expressed multiple independent intents. After refining the system prompt, we repeated the run on the same development set, fixed the agent configuration and evaluated it on the held-out test set.

| Run | Requests | TSA | APA | FMR |
| --- | ---: | ---: | ---: | ---: |
| Smoke test | 10 | 100% (10/10) | 100% (8/8) | 100% (10/10) |
| Development, initial prompt | 100 | 95% (95/100) | 100% (85/85) | 95% (95/100) |
| Development, revised prompt | 100 | 98% (98/100) | 100% (85/85) | 98% (98/100) |
| Held-out test | 300 | 96.67% (290/300) | 99.61% (253/254) | 96.33% (289/300) |

On the held-out test set, the agent handled 289 of 300 requests correctly in full. Of the 11 errors, nine involved a missing or ambiguous marketplace, one involved a missing call to retrieve a document section, and one involved a search phrase that differed from the reference. In future development, we plan to move some checks into deterministic application logic. These results measure the selection of the next tool and the construction of its arguments; they do not yet establish the quality of retrieval from official sources or end-to-end listing generation.

To reproduce the experiment, set the DeepSeek API key in the `DEEPSEEK_API_KEY` environment variable.

Run a smoke test on the first 10 development examples:

```powershell
python run_experiment.py --model deepseek-flash --split dev --limit 10 --out runs/smoke
```

Run the development experiment:

```powershell
python run_experiment.py --model deepseek-flash --split dev --out runs/dev
```

Run the main experiment on the held-out set:

```powershell
python run_experiment.py --model deepseek-flash --split test --confirm-test --out runs/test
```

Run the stress test on the separate edge-case set:

```powershell
python run_experiment.py --model deepseek-flash --split stress --out runs/stress
```

Each run uses non-thinking mode with temperature = 0, and the experiment configuration, model responses and calculated metrics are saved separately.

## Checkpoint 3: LLM Pipeline Economics

For the third checkpoint, we wanted to find out how long sellers wait for a response, how much it costs to resolve a request with each model, and at what volume it makes sense to run a model on our own hardware. We focused on one step in preparing a product listing for Ozon — filling in product attributes. Of the 300 requests in the held-out test set from the second checkpoint, we selected all 150 examples that covered the five scenarios we wanted to study. In each case, we had enough information to give the seller a useful result or ask for the missing details.

We implemented a pipeline that uses the category ID to retrieve a list of attributes and sends it to the model along with the seller’s request and the information already available about the product. The model selects the next action and, when needed, specifies the index of the field in the list. The application then uses that decision to generate a response for the seller. We counted a request as resolved if the action and field index matched the reference decision and the application successfully generated a response. When the request lacked information, a clarifying question could be the correct response.

We ran the same requests through three models. We accessed Qwen3.6-27B (`qwen/qwen3.6-27b`) and Gemma 3 12B IT (`google/gemma-3-12b-it`) through OpenRouter, with DeepInfra serving both models. We used DeepSeek’s own API for DeepSeek Flash. All three models received the same system prompt, with `temperature = 0` and a maximum response length of 1,000 tokens. To disable reasoning, we set `reasoning.effort=none` for Qwen and `thinking.type=disabled` for DeepSeek. The full configuration for the main experiment is available in [config.json](./cardo-economics/test_qwen/config.json).

We first checked the pipeline on 10 examples from the development set, then used all 50 development examples from the selected scenarios for debugging. We then fixed the configuration and ran the main experiment on the held-out test set.

| Run | Requests per model | Resolved by Qwen | Resolved by Gemma | Resolved by DeepSeek |
| --- | ---: | ---: | ---: | ---: |
| [Smoke test](./cardo-economics/smoke_qwen/journal.jsonl) | 10 | 8 | 8 | 9 |
| [Development](./cardo-economics/dev_qwen/journal.jsonl) | 50 | 42 | 38 | 47 |
| [Held-out test](./cardo-economics/test_qwen/journal.jsonl) | 150 | 131 | 117 | 146 |

All three models resolved every one of the 30 requests in each of three scenarios. These involved listing the attributes in a category, requesting a template to check which fields were mandatory, and retrieving example values for a known attribute ID. When the seller’s request required clarification, Qwen resolved 30 of 30 cases, Gemma 24, and DeepSeek 28. The largest difference emerged when the agent had to find an attribute by name. Of the 30 requests in this scenario, Qwen resolved 11, Gemma 3, and DeepSeek 28.

We allowed one retry after a transient error or when the application could not execute the selected action. All 19 of Qwen’s failures occurred when the agent twice attempted to retrieve attribute values without knowing the attribute ID. For Gemma, the application still could not execute the action after a retry in 24 cases. In another 9 cases, the decision differed from the reference. DeepSeek had two failures of each kind. In a future development run, we plan to measure how many repeat calls we can avoid by checking for an attribute ID before requesting values.

One run covered the entire process of handling a single seller request. We measured elapsed time from the start of processing until the application produced a response or returned an error. This included the local catalog lookup, time spent waiting for the API, and any retries. We summed input and output tokens separately across all calls in each run. To calculate percentiles for total tokens, we first added the input and output counts for each run and then computed percentiles across those totals.

| Model | Metric per run | p50 | p90 | p95 |
| --- | --- | ---: | ---: | ---: |
| Qwen | Elapsed time, s | 1.078 | 2.705 | 3.279 |
| | Input tokens | 435 | 854.2 | 952.2 |
| | Output tokens | 10 | 20 | 20 |
| | Total tokens | 445 | 874.2 | 967.7 |
| Gemma | Elapsed time, s | 0.562 | 2.089 | 2.129 |
| | Input tokens | 441.5 | 850.6 | 960.8 |
| | Output tokens | 10 | 20 | 20 |
| | Total tokens | 453 | 870.6 | 976.3 |
| DeepSeek | Elapsed time, s | 0.641 | 0.784 | 0.887 |
| | Input tokens | 429 | 549 | 634.65 |
| | Output tokens | 9 | 10 | 10 |
| | Total tokens | 438 | 558 | 643.65 |

We included all 150 runs per model in the percentile calculations, including unsuccessful runs. No timing or token counts were missing. We used linear interpolation between adjacent observations in the sorted sample at the zero-based position `(n − 1) × p`. With this sample size, only about eight observations fall above p95, so a few slow responses can noticeably affect the estimate. We processed requests sequentially.

The 450 runs in the main experiment involved 497 API calls. For Qwen and Gemma, we used the cost that OpenRouter returned for each call. For DeepSeek, we calculated the cost from token usage, accounting for cache reads. The table shows prices in USD per million tokens as of December 26, 2026.

| Model | Pricing tier | Input tokens | Output tokens | Calls |
| --- | --- | ---: | ---: | ---: |
| Qwen | Flex | 0.256 | 2.56 | 86 |
| | Standard | 0.32 | 3.20 | 57 |
| | Priority | 0.48 | 4.80 | 26 |
| Gemma | Flex | 0.04 | 0.12 | 15 |
| | Standard | 0.05 | 0.15 | 106 |
| | Priority | 0.075 | 0.225 | 53 |
| DeepSeek | Off-peak | 0.15 | 0.60 | 154 |

Request `ozon-test-0138` illustrates how retries affect the cost per resolved request. On each of two attempts, Qwen received 362 input tokens and generated 10 output tokens. The first call cost `(362 × 0.32 + 10 × 3.20) / 1,000,000 = 0.000147840 USD`. The second cost `(362 × 0.256 + 10 × 2.56) / 1,000,000 = 0.000118272 USD`. Both attempts failed. They added 0.000266112 USD to the cost of the test set while the number of resolved requests stayed the same.

All DeepSeek calls took place on a Saturday, when off-peak rates applied. Cache reads cost 0.003 USD per million tokens. For example, 128 of the 364 input tokens in request `ozon-test-0143` came from the cache. With 9 output tokens, the call cost `((364 − 128) × 0.15 + 128 × 0.003 + 9 × 0.60) / 1,000,000 = 0.000041184 USD`.

At the first checkpoint, we identified sellers with catalogs of 50–500 SKUs as Cardo’s target audience. Since we do not yet have usage data, we assumed that 50 sellers would participate in the pilot and that each would create or update 20 listings per month. If preparing a listing takes an average of three resolved requests, the pilot will need to handle 3,000 resolved requests per month.

For each model, we divided the total cost of all runs by the number of resolved requests. We then multiplied that figure by the expected monthly volume. Our scenario has no subscription or paid search fees, and we store the catalog locally. The full cost per resolved request therefore equals the variable cost per resolution.

| Model | Runs | Requests resolved | Total test cost, USD | Cost per resolved request, USD | Monthly budget, USD |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen | 150 | 87.33% (131/150) | 0.028344256 | 0.00021637 | 0.6491 |
| Gemma | 150 | 78.00% (117/150) | 0.004569775 | 0.00003906 | 0.1172 |
| DeepSeek | 150 | 97.33% (146/150) | 0.010264716 | 0.00007031 | 0.2109 |

We also estimated the monthly volume at which running Qwen3.6-27B on our own hardware would become cheaper than using its API. We chose a system with one RTX 4090, an Intel Core i9-13900K processor, 32 GB of RAM, and a 2 TB SSD. For the purchase price, we used the recorded sale price of a refurbished [ABS TA13900K4090-2 on Newegg](https://www.newegg.com/p/pl?N=100019095&d=rtx+4090+gaming+desktop).

The Q4_K_M model weights take up about 15.65 GiB. Processing one request with an 8,192-token context window requires about another 0.5 GiB to store keys and values for the 16 full-attention layers. Of the GPU’s 24 GiB of memory, that leaves about 7.85 GiB for the state of the other layers, intermediate computations, and the runtime. The longest input in our experiment was 928 tokens, and the longest response was 11 tokens.

[Table 6 of the Blaze paper](https://arxiv.org/pdf/2612.13627#page=16) reports a prefill rate of 2,312 tokens per second and a generation rate of 46.2 tokens per second for Qwen3.6-27B Q4_K_M on an RTX 4090. To allow for differences in request lengths and runtime environments, we reduced both rates by about a third for our estimate, to 1,500 and 32 tokens per second, respectively. We also allowed 0.15 seconds per call for preparation and processing overhead.

In the main experiment, Qwen resolved 131 requests using 169 calls, 73,307 input tokens, and 1,715 output tokens. Including retries and failed attempts, we estimated average server time per resolved request at `(73,307 / 1,500 + 1,715 / 32 + 169 × 0.15) / 131 ≈ 0.976 s`.

We assumed the server would run around the clock for 30 days and allowed 10% of that time for maintenance and downtime. Since we do not yet know how demand will vary throughout the day, we assumed peak demand would be three times the average. Under these assumptions, the server can resolve up to 796,976 requests per month. We calculated capacity by dividing `720 × 3,600 × 0.9` by the peak demand factor and the unrounded average server time per resolution.

| Fixed cost | Calculation | USD per month |
| --- | --- | ---: |
| Hardware | Purchase price of 2,999.99 USD spread over three years | 83.33 |
| Hosting | Space for one server | 25.00 |
| Maintenance | Monthly maintenance allowance | 35.00 |
| Electricity at idle | 0.08 kW × 720 h × 0.15 USD/kWh | 8.64 |
| Total | | 151.97 |

We estimated total system power consumption under load at 550 W. The fixed costs already include 80 W of idle power. The additional electricity cost per resolved request is `(0.55 − 0.08) × 0.15 × 0.975688 / 3,600 ≈ 0.000019107 USD`. At the expected pilot volume, the server would cost 152.03 USD per month, or 0.05068 USD per resolved request. Hosting and maintenance costs, electricity rates, and power consumption are assumptions. We would need to verify them for the selected site before purchasing hardware.

![Monthly API and server costs by number of resolved requests](./cardo-economics/test_qwen/comparison.png)

Our estimates show that a single server would be cheaper than the Qwen API at volumes between 770,416 and 796,976 resolved requests per month. At the upper end of this range, the server would cost 167.20 USD per month and the Qwen API would cost 172.44 USD. If peak demand reached four times the average, server capacity would fall to 597,732 resolutions per month. Even at full capacity, the server would then offer no savings over the Qwen API.

The server would cost more than Gemma, the least expensive API option, at every volume within its capacity. At 796,976 resolved requests per month, the Gemma API would cost 31.13 USD and the DeepSeek API would cost 56.03 USD. We assumed that the local version of Qwen would resolve the same share of requests as the API version. We still need to measure the impact of quantization on the results and verify actual server performance.

The automated report selects the least expensive model with a p95 response time of 12 seconds or less. All three models met that requirement. Gemma won on cost and also had the lowest median response time.

For the pilot, we also considered how often sellers could continue working on a listing after their first request. At 3,000 resolved requests per month, DeepSeek would cost about 0.094 USD more than Gemma. On the same 150 examples, DeepSeek resolved 29 more requests and had a p95 response time of 0.887 seconds, compared with 2.129 seconds for Gemma. We therefore chose the DeepSeek Flash API for the pilot. If we need Qwen specifically for product listings, we will revisit self-hosting as we approach 770,000 resolved requests per month.

To reproduce the experiment, start in the repository root, switch to the directory for the third checkpoint, and install the dependencies.

```powershell
cd cardo-economics
python -m pip install -r requirements.txt
```

First, verify the logs and recalculate the main experiment’s metrics without making any API calls.

```powershell
python audit.py
python report.py test_qwen
python chart.py
```

The [audit script](./cardo-economics/audit.py) compares the saved decisions with the references, verifies file and request checksums, and recalculates costs and percentiles from the logs. The `report.py` and `chart.py` scripts regenerate the tables, report, and charts. The original logs remain unchanged.

To run new experiments, set the `OPENROUTER_API_KEY` and `DEEPSEEK_API_KEY` environment variables. Choose a new output directory for each run.

Run a smoke test on 10 requests.

```powershell
python run.py smoke_new
python report.py smoke_new
```

Run the development experiment on 50 requests.

```powershell
python run.py dev_new --split dev
python report.py dev_new
```

Run the main experiment on the 150 held-out requests.

```powershell
python run.py test_new --split test --confirm-test
python report.py test_new
```

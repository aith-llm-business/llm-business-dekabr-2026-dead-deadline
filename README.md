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

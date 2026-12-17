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

See [Cardo Context Agent](./docs/context-agent.md) for the proposed tool-calling component and [evaluation protocol](./docs/evaluation.md) for routing metrics. This checkpoint evaluates context selection independently of the full product metrics above.

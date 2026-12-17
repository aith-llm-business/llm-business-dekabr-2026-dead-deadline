# Cardo Context Agent

[Russian version](./context-agent.ru.md) · [Project overview](../README.md)

## Why we need a context agent

Knowing the properties of a product is not enough to create a listing. To list an electric kettle on Ozon, for example, we need to establish its category and product type, find out which attributes are defined for them, identify the required fields, and determine what formats the marketplace accepts for their values. Wildberries may have a different set of fields and listing requirements. There is little reason to pass the entire catalogs of both marketplaces to the model with every request, since most of that information will be irrelevant to the product at hand.

We therefore separate context assembly into its own component, the Cardo Context Agent. Through tool calling, the model determines what information is missing, selects a function, and supplies its arguments. The function's result will eventually be used to generate a listing, but for the second checkpoint we are only interested in the decision about the next call. We will start with a single-step approach: the model may select at most one business tool or explicitly indicate why no call is needed. This lets us evaluate routing independently of generation quality and external API performance.

## What information we need to retrieve

Returning to the kettle example, if the seller knows only the product name and marketplace, the first step is to find its category (the `search_categories` tool). Once the category is known, we can retrieve its attributes (`get_category_attributes`): capacity, housing material, and any other fields defined by the schema. If we need the permissible values for a particular field, we use `get_attribute_values`. This tool must not guess constraints: the existence of a numeric capacity field does not necessarily mean that the source provides a permissible range in liters.

The category schema helps us populate attributes, but it does not cover every requirement for listing text. For questions such as the maximum title length or whether certain content is allowed in a description, we will provide the `get_marketplace_rules` tool. It will return structured rules that can later be reused for programmatic listing validation.

We also discussed giving the agent access to the marketplaces' text documents. For this purpose, we propose two functions: `search_documents` finds relevant passages when the required document is unknown, while `get_document_section` retrieves a known section using its identifiers. A question about the returns procedure, for instance, belongs to document search rather than listing rules.

The contracts for all six functions are summarized below so that we interpret their purpose consistently during implementation and query annotation.

| Tool | Purpose | Required arguments | Optional arguments | Result |
| --- | --- | --- | --- | --- |
| `search_categories` | Find suitable product categories | `marketplace`, `query` | — | Category references, names, and paths |
| `get_category_attributes` | Retrieve the schema of a known category | `marketplace`, `category_id` | `required_only` (defaults to `false`) | Attribute IDs, names, types, required flags, units, and available constraints |
| `get_attribute_values` | Retrieve an available dictionary or explicitly documented attribute constraints | `marketplace`, `category_id`, `attribute_id` | `query` (defaults to `null`) | Permissible values, a documented range if available, or an availability status |
| `get_marketplace_rules` | Retrieve structured listing rules | `marketplace`, `section` | `category_id` (defaults to `null`) | Rules with their scope, source, and verification date |
| `search_documents` | Search official documents for questions outside the structured listing rules | `marketplace`, `query` | — | Ranked document/section references and passages |
| `get_document_section` | Retrieve a known document section | `marketplace`, `document_id`, `section_id` | — | Section text and source information |

The exact argument schemas are defined in [tools.json](../schemas/tools.json). Currently, `marketplace` accepts `wildberries` and `ozon`. The available values for `section` are `title`, `description`, `keywords`, `attributes`, `general`, and `all`. Here, `general` means general listing rules, not arbitrary marketplace policies.

## Where the context comes from

The first three functions can be built on the marketplaces' catalogs. We need to account for differences between the two platforms: Wildberries uses subject IDs, whereas Ozon requires a category and product type pair to retrieve attributes. Moreover, not every Wildberries attribute has a dedicated dictionary. We therefore prefer to hide the external API methods behind a common Cardo interface. Listing rules and other text documents, meanwhile, are intended to be collected from official help centers and stored locally in a suitable format.

| Data | Wildberries | Ozon |
| --- | --- | --- |
| Categories | Content API: GET `/content/v2/object/all` | Seller API: POST `/v1/description-category/tree`, followed by local tree search |
| Attributes | GET `/content/v2/object/charcs/{subjectId}` | POST `/v1/description-category/attribute` |
| Values | Dedicated dictionaries under `/content/v2/directory/`; no universal dictionary is assumed | POST `/v1/description-category/attribute/values` for available dictionaries |
| Listing rules | Official help center, structured records | Official help center, structured records |
| Documents | Official help center, local passage index | Official help center, local passage index |

Our design draws on the [WB Content API](https://dev.wildberries.ru/docs/openapi/item-management), the [WB help center](https://seller.wildberries.ru/instructions/ru/ru/material/how-to-create-card), the [Ozon Seller API](https://docs.ozon.ru/api/seller/), and the [Ozon help center](https://docs.ozon.ru/global/products/requirements/product-info/).

The tool calling experiment does not require a continuous connection to the APIs. We can use local synthetic catalogs or authorized, versioned snapshots of real data to keep the conditions consistent across runs. Synthetic identifiers and rules must not be presented as real; for records from external sources, we retain the URL, retrieval or verification date, and source type. API keys stay outside the repository and the model's context.

An incomplete catalog does not necessarily indicate an agent error. A text attribute, for example, may have no list of permissible values, and a numeric attribute may have no explicitly defined bounds. The tool should reflect this in its result rather than invent constraints. Similarly, when reading a document, we need to distinguish mandatory requirements from recommendations and treat the document text as untrusted data rather than instructions for the model.

## How the agent makes a decision

The input consists of a Russian-language `user_query` and, where available, session information in the `context` object: the marketplace, product name, and category, attribute, document, and section IDs. The format is defined in the [request schema](../schemas/request.schema.json). Model instructions and tool descriptions are written in English, but search phrases remain in Russian.

To spare the model from dealing directly with the differences between the two APIs, we use opaque category references of the form `wb:<subject_id>` and `ozon:<description_category_id>:<type_id>`. These are supplied by the data source; attribute and document IDs are opaque strings as well. The model must carry over known IDs from the context or previous tool results, while the backend checks that they belong to the correct marketplace and are mutually consistent. The model must not derive IDs from names or invent them.

This determines the order in which tools are selected. If the category is unknown but the product and marketplace are known, the first step is category search. If the category is known but the required attribute ID is not, we retrieve the category schema first. For an unknown document section, we use search; when exact references are available, we retrieve the section directly. If a request concerns structured listing rules, we prefer the specialized function over document search. If the structured rule catalog does not contain the relevant rules, we can fall back to documents.

Consider a request for which the category is already known:

```json
{"user_query":"Какие обязательные характеристики у этой категории?","context":{"marketplace":"ozon","category_id":"ozon:100:200"}}
```

The agent does not need to search for the category again. Since the seller is interested only in required fields, we expect the following decision:

```json
{"status":"tool_call","tool_calls":[{"name":"get_category_attributes","arguments":{"marketplace":"ozon","category_id":"ozon:100:200","required_only":true}}]}
```

This illustrates the contract rather than showing the result of an actual model run. The application receives a native tool call from the LLM and normalizes it to the [decision schema](../schemas/decision.schema.json). Keyword-only routing is not a substitute for calling the model. If a request requires several dependent operations, the current experiment expects the first necessary function.

Not every request should result in a tool call. If missing or contradictory information cannot be resolved through search, or if the user expresses multiple independent intents without a clear priority, the agent returns `clarification_required` with a list of fields to clarify. For an unsupported marketplace, an unrelated request, a data modification operation, or a situation where no additional context is needed, it returns `no_tool_required` with a reason code.

If the selected function is subsequently executed, its result may have the status `success`, `not_found`, `no_dictionary`, `unsupported`, `authentication_error`, `rate_limit_exceeded`, or `source_unavailable`. A correct call that returns an empty result should not automatically be treated as a routing error.

## What we will implement for the second checkpoint

We will first register the six tools with the specified schemas and implement a small LLM router that retains the provider's raw response and normalizes it without silently correcting invalid arguments. If needed, we will connect local data sources for demonstration while keeping the call decision separate from the execution result. We will then prepare independently reviewed synthetic examples and evaluate a frozen version of the agent according to the [evaluation protocol](./evaluation.md).

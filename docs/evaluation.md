# Evaluating Cardo Context Agent

[Russian version](./evaluation.ru.md) · [Agent specification](./context-agent.md)

## What we evaluate

In its current version, Cardo Context Agent is responsible for selecting the next tool. If a seller wants to find permissible attribute values but has not yet selected a product category, for instance, the correct decision is to find the category first. We therefore compare the agent's decision with the expected next call, even if other functions will eventually be needed to complete the task.

This experiment lets us examine how well the LLM understands requests and extracts call parameters in isolation. We will evaluate document retrieval quality, API availability, the factual accuracy of generated listings, and end-to-end service performance separately.

## Preparing the test set

For each example, we need a user request, the information known at the time of the request, and the expected decision. Each record will contain an `id`, `input` (following the request schema), `expected` (one or more acceptable decisions), `tags`, and a brief annotation rationale. The rationale is particularly useful when the correct tool is not immediately obvious, such as when a category must be found before an attribute can be retrieved.

The test set should cover all six tools, but we should not limit it to straightforward requests with a complete set of arguments. We also need cases with missing or contradictory parameters, unknown IDs, unsupported marketplaces, and requests outside the agent's scope. We will specifically test the choice between structured rules and document search, prerequisites for multi-step calls, and situations where no tool should be called.

Our evaluation dataset will consist primarily of realistic synthetic scenarios or manually annotated examples. In line with the team's agreement, we will use a different class of models to generate synthetic data from the one used in the solution under evaluation. Reference decisions must be independently reviewed before the experiment. We will reserve some examples for development and debugging and the rest for held-out testing; near-duplicate paraphrases must not appear in both splits. Before testing, we will freeze the model, prompt, tool schemas, test set, and comparison rules. If we change the solution after examining test errors, a subsequent result on the same set must not be presented as an independent evaluation.

## How we measure quality

Selecting the right tool does not guarantee that the agent will retrieve the right context. The model might select the attribute retrieval function, for example, but pass the ID of a different category. To distinguish these types of errors, we use three metrics. Let:

- `N` be the total number of test cases;
- `T` be the number of cases requiring a business tool call;
- `C` be the number of those cases in which exactly one function is correctly selected;
- `A` be the number of cases within `C` with correct arguments.

| Metric | Calculation | What counts as correct |
| --- | --- | --- |
| Tool Selection Accuracy (TSA) | Number of correct routing decisions / N | For a tool call, both the status and function name match; for a no-call decision, the status matches. |
| Argument Passing Accuracy (APA) | A / C | When the correct function is selected, all arguments match an acceptable reference. |
| Full Match Rating (FMR) | Number of fully correct decisions / N | The status, function name, and arguments match, or the status matches together with the set of fields to clarify or an acceptable reason for not calling a tool. |

We will use FMR as our primary metric because it accounts not only for successful calls, but also for situations where the agent should refrain from calling a tool or request clarification. TSA and APA will help us understand the causes of errors. We will additionally report `C/T` and `A/T` to show routing accuracy and the proportion of fully correct calls specifically among requests that require a tool. When a denominator is zero, we report N/A. Alongside percentages, we will publish numerators, denominators, and breakdowns by tool and scenario type. No target threshold has been defined yet.

If several decisions are acceptable for a request, FMR is credited only when the prediction matches one reference in its entirety, not a combination of parts from different references. For APA, we consider only references for the selected tool. Selecting the wrong tool, omitting a required call, making an extra call, or returning an unparseable response counts as a selection error.

## How we compare decisions

To make metric calculations reproducible, we first validate the response structure and arguments against the schemas. IDs, marketplace identifiers, enums, numeric values, and booleans are compared strictly, without silent conversions. When optional fields are omitted, we apply the declared defaults: `required_only=false`, `query=null`, and `category_id=null`. Lists of fields to clarify are compared as sets.

Search phrases require a slightly different approach: a difference in capitalization or an extra space should not count as an error. We therefore apply Unicode NFC normalization, case folding, and whitespace normalization. Other equivalent formulations are accepted only if they have been included in the reference in advance. This avoids subjective similarity judgments after the experiment has been run.

Extra arguments, invented IDs, invalid JSON, schema violations, or violations of the permitted call count all result in an FMR error. If the correct tool name is selected but the arguments are structurally invalid, this also counts as an APA error. An unparseable response lowers TSA. We log technical failures and count them as errors in the main run, with retry rules defined before the experiment.

## What the report will contain

For each request, we will retain its ID, the reference and actual decisions, the provider's raw response with secrets excluded, match indicators, the error category, and processing time when available. To make the experiment reproducible, we will report the versions of the model, prompt, schemas, and dataset alongside the results, as well as decoding parameters, the date, and retry rules.

After the run, we will analyze errors by cause: incorrect tool selection, missing or extra calls, incorrect marketplace identifiers or IDs, filter and default-value errors, failure to request clarification, incorrect handling of unsupported requests, invalid responses, and provider failures. Rather than simply producing a final percentage, this analysis will help identify where the instructions, function descriptions, or response handling need improvement.

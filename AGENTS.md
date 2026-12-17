# AGENTS.md

## Project context and documentation

- Read [README.md](./README.md) before working on the project. It defines the business problem, workflows, MVP scope, and evaluation metrics.
- English documentation is the source of truth. Russian translations (`*.ru.md`) are for human readers; do not load them unless explicitly requested or needed to update or verify a translation.
- Keep corresponding translations synchronized in the same pull request when canonical documentation changes.

## Project boundaries

- Implement only functionality within the MVP defined in README.md.
- Preserve manual editing and seller approval before export, including after moderation-related revisions. Do not automate publication.
- Do not invent factual product attributes or claims. Flag missing, uncertain, or conflicting information for seller review.
- Use deterministic checks for formal marketplace requirements where possible. Do not claim that validation guarantees marketplace approval.
- Keep customer-facing listing content in Russian unless another language is explicitly required.

## Data and ML evaluation

- Use public data permitted for the intended use, official marketplace documentation, authorized product data, and synthetic data.
- Do not use personal, confidential, or internal corporate data without appropriate authorization. Never commit secrets, API keys, or access tokens.
- Ensure synthetic data reflects realistic business scenarios. Do not use the same class of models for synthetic data generation and the main solution; ask the team to clarify the boundary if needed.
- Prevent data leakage between training, development, and test datasets where applicable.
- Use the evaluation metrics defined in README.md. Record model and prompt versions, evaluation data, and relevant experiment settings. Do not fabricate results.

## Changes requiring team approval

Obtain approval before changing:

- The business problem, MVP scope, or supported marketplaces and categories.
- The technology stack, core architecture, or primary ML approach in a material way.
- External data sources, paid services, or third-party API integrations.
- Core evaluation metrics or methodology.
- Public component interfaces or repository structure in a material way.

Routine implementation, bug fixes, and experiments within the agreed scope do not require separate approval.

## Development workflow

- Keep changes focused on the assigned task and preserve unrelated work.
- Follow existing repository conventions and document significant decisions and assumptions.
- Add or update relevant tests and run available checks. Report checks that could not be run.
- Do not invent unagreed requirements, dependencies, or setup commands. Ask the team when a decision requires approval or requirements are materially ambiguous.

## Checkpoint 2

- For context-agent tasks, follow [the agent specification](./docs/context-agent.md), [tool contracts](./schemas/tools.json), and [evaluation protocol](./docs/evaluation.md).
- Keep routing evaluation separate from final listing generation. Do not fabricate benchmark results or silently repair model calls before scoring.
- Treat proposed document retrieval beyond listing requirements as pending team approval; do not extend the product MVP implicitly.

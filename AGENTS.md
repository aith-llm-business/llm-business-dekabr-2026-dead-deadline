# AGENTS.md

## Project context

- Read README.md before working on the project.
- Follow the agent specification, tool schemas,
  and evaluation protocol in docs/ and schemas/.
- English documentation is the source of truth.

## Development rules

- Stay within the agreed MVP scope.
- Preserve existing public interfaces unless
  changes are approved by the team.
- Do not invent product attributes or marketplace
  requirements.
- Never commit API keys, tokens or secrets.
- Add tests for changed functionality.

## ML and evaluation

- Preserve separation between development,
  test and stress datasets.
- Do not optimize prompts against held-out data.
- Do not fabricate experiment results.
- Record model, prompt and dataset versions.
- Calculate evaluation metrics deterministically.

## Data

- Use only authorized data sources.
- Distinguish observed product attributes
  from official marketplace requirements.
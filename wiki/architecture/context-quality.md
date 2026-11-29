# Context quality

Read the smallest set of sources that can change the task. Use the wiki index to find
the owning contract, then inspect relevant code, tests, ADRs or retained evidence.

## Context ownership

| Question | Owner |
| --- | --- |
| What can the product do? | [Implementation status](../project/implementation-status.md) |
| What product work is pending? | [Product checklist](../project/product-checklist.md) |
| What does the course still require? | [Course acceptance](../project/course/overview.md) |
| What decision needs input? | [Open decisions](../project/open-questions.md) |
| What evidence supports a claim? | The linked domain contract, experiment or retained report |

## Rules

- Keep one live owner per claim or task. Summarize only to help readers act or navigate.
- State whether a claim describes a proposal, implementation, executed result or open gate.
  For measured results, record inputs, execution scope and limitations at the owner.
- Remove superseded instructions and duplicate checklists. Use Git for dated transcripts
  and superseded plans. Preserve accepted ADRs and reproducible evidence.
- Keep private sources, credentials, weights and artifacts outside Git. Use temporary
  directories for disposable builds and isolated checks.
- Verify links and source anchors when editing. See [wiki authoring](../WIKI-CREATOR.md).

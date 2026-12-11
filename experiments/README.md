# Reproduce the HARNS experiments

Run commands from the repository root. The linked guides identify the required runtime, input workspace and expected outputs. Keep data, model weights and run receipts in a private workspace outside Git.

| Directory | What it reproduces | Guide |
| --- | --- | --- |
| [strategy-evaluation](strategy-evaluation/) | Quarter omissions, event sensitivity and regime comparisons | [Statistical evaluation](../wiki/domains/research/evaluation/statistics.md) |
| [dataset-baseline](dataset-baseline/) | Frozen corpus, split checks, controller targets and unchanged-model scores | [Dataset and baseline](../wiki/domains/harness/model-training-and-evaluation.md#reproduce-the-t13-pilot) |
| [model-training](model-training/) | Reference adapter training and offline inference, production routing corpus validation and adapter training | [Training and evaluation](../wiki/domains/harness/model-training-and-evaluation.md) |
| [mcp-clients](mcp-clients/) | Tool discovery, controlled calls, interruption and recovery with external clients | [Client validation](../wiki/domains/harness/mcp-client-validation.md) |
| [acceptance](acceptance/) | Native study forms, report reproduction, harness comparisons and packaging checks | [Desktop verification](acceptance/forms.md) |

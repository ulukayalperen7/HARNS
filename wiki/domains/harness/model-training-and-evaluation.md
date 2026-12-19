# Historical model research

HARNS trained supervised LoRA adapters on Qwen3.5-4B for bilingual tool routing,
scope and refusal decisions, and interpretation of verified financial evidence.
The QLoRA experiments used controlled MCP calls to produce supervision, separated
related examples by evidence family, and compared the base, specialist
continuations and a blended adapter. A later Qwen3.5-9B BF16 track exercised
tokenizer checks, reviewed corpora and checkpoint recovery.

Teacher-forced validation measured the expected decision with the reference
prefix supplied. In the continuation ablation, routing moved from 19/28 to
27/28, weekday decisions from 6/10 to 10/10, and FX decisions from 12/16 to
16/16. Disclosure stayed at 0/4. These results measure decisions under controlled
inputs.

Free-running evaluation scored generated JSON, tool choices and arguments,
refusals, verified answers, and unsafe releases through the real MCP controller.
The routing continuation improved some sample and refusal counts but returned
two verified public and fresh answers compared with four for the reference.
The interpretation continuation returned zero. The later blend scored 17/20
on independent cases and 6/14 on held-out scope checks with the full contract.
A smaller menu and evidence projection lifted those checks to 18/20 and 12/14.
Results varied by task, prompt contract and quantization. The controller's
gates remained essential. The score differences across configurations do not
establish general free-running improvement.

The team retired custom training and serving to focus on financial methods,
source validation, evidence and provider-independent orchestration. The
[annotated research snapshot](https://github.com/ulukayalperen7/HARNS/tree/archive/qwen-research-final)
preserves the tracked methodology, evaluation tables, configs and code. The
[historical methodology and results](https://github.com/ulukayalperen7/HARNS/blob/archive/qwen-research-final/wiki/domains/harness/model-training-and-evaluation.md)
also record model and adapter attribution and licensing sources. Private
datasets, weights, workspaces and untracked run receipts remain outside that
archive.

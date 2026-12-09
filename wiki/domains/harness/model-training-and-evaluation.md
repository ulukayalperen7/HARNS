# HARNS — Model Training and Evaluation

The [course model](https://huggingface.co/efekurucay/HARNS-Qwen3.5-4B-LoRA/tree/course-pilot) is the course submission. The routing adapter is experimental. Windows and presentation-machine acceptance remain open.

## Blended adapter

The [blended release](https://huggingface.co/efekurucay/HARNS-Qwen3.5-4B-LoRA/tree/1b41e1d351dfb1085e17eaf5ed769c1361384bf5)
follows the idea of training on the actual tool contract and measuring complete
episodes in the real harness. The [Hugging Face experiment](https://huggingface.co/blog/harness-adapters-at-scale)
uses in-harness reinforcement learning and a tool-efficiency reward. HARNS ships
supervised QLoRA and a checkpoint blend. HARNS evaluated online reward variants
separately, with limited evidence for an efficiency bonus.

### Training handoff

1. **Record supervision with real tools.** Author Turkish and English questions,
   including scope boundaries and legitimate refusals. Codex drafted and audited
   wording. The HARNS controller binds each question to allowed calls. MCP and
   deterministic verifiers establish the routing and interpretation targets.
   Keep related issuers, windows and paraphrases together when splitting data.
   Keep classroom questions and evaluation instruments out of training.
2. **Train against the serving contract.** Freeze `Qwen/Qwen3.5-4B` at
   `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a`. Use NF4 QLoRA on Modal H100,
   the pinned tokenizer and chat template, and loss on assistant targets only.
   Each parent uses rank 16 and alpha 32. The fresh routing and interpretation
   adapter trained on 276 assistant turns for two epochs at `8e-5`. The scope
   boundary refinement continued the focused checkpoint on 290 turns for one
   epoch at `2e-5`.
3. **Blend, export and evaluate.** Average the fresh and boundary updates with
   coefficient 0.5 each. Concatenation produces a rank-32 PEFT adapter with no
   extra training step. Convert it with the [MLX exporter](../../../experiments/model-training/mlx_adapter.py).
   Compare checkpoints under identical tool contracts and decoding, then test
   changed wording, denied calls and new task families. Count verified completion
   and incorrect dispatches before comparing token or tool-call cost.

Start with [the checked-in corpus workflow](#record-and-validate-a-reviewed-plan).
Exact Modal jobs, parent checkpoint hashes, merge script and per-case receipts
are in the private pilot archive under `harness-adapter-pilot/overnight` in the
HARNS application support directory. Read its `README.md` and `RESULTS.md` and
request access from the maintainer for an exact replay. Keep raw questions, market
snapshots and weights outside Git.

### Evaluation scope

On Modal H100 with NF4, the blend passed 17/20 independent cases and 6/14
classroom scope checks with the full JSON contract. The course adapter passed
0 in both matched tests. Numbered choices and selected evidence fields lifted the
blend to 18/20 and 12/14 on those suites. Classroom scope checks include correct
refusals and verified components. The strategy holdout scored 9/12 with three
incorrect dispatches. The separate 12/14 desktop result measures
full answers in the main composer with the updated research tools and populated
workspace. Use that entry point when validating a presentation build.

Provision the release's two files from `mlx/` under
`~/Library/Application Support/HARNS/models/harns-blended` for the Apple Silicon
default. HARNS pins the weights and configuration by SHA-256. The reference
scores above describe the Modal runtime.

This document owns the course LLM's **task definition, training-data selection, labeling, training procedure, model artifact records and independent evaluation**. [AI_AND_HARNESS](ai-policy.md#22-course-llm-development-and-future-machine-learning) owns model invocation, evidence gates, runtime permissions and claim verification. [DATA_AND_PROVENANCE](../market-data/provenance.md) owns financial source/time semantics, [ROADMAP](../../project/roadmap.md#local-course-llm-track) owns implementation order, and [OPEN_QUESTIONS](../../project/open-questions.md#course-mvp) tracks decisions not yet made.

## Model and data inventory

The four evaluated adapters share one Qwen3.5-4B base. The desktop course profile selects the course adapter. The 4-bit and 8-bit MLX files are inference formats of the base model.

| Adapter and training objective | Training conversations | Validation conversations |
| --- | ---: | ---: |
| Course model, scoped tool use and evidence interpretation | 200 | 50 |
| Production tool use and interpretation | 165 | 32 |
| Interpretation continuation | 153 | 62 |
| Routing continuation | 129 | 28 |

The training files contain 647 conversations across runs. Comparing complete ordered `messages` arrays gives 588 distinct conversations. An individual financial event can support several conversations. The course model's 200 training conversations were exported from 160 scenario rows based on 20 source studies.

## Apple Silicon serving profile

The [local runtime](local-chat.md#managed-apple-silicon-runtime) pairs the 8-bit MLX
base with the pinned course adapter. Running
[the converter](../../../experiments/model-training/mlx_adapter.py) on the course PEFT
checkpoint with the pinned base produces byte-identical adapter weights and config.
All 32 rank-8 `q_proj` and `v_proj` LoRA matrix keys and shapes match the unpacked
projection dimensions across eight full-attention layers.

Adapters are trained with NF4 QLoRA in PyTorch. On the recorded interpretation
validation prompts, the interpretation continuation adapter chose 10/10
weekday holdout labels and 15/16 FX direction labels on the 8-bit MLX base, compared
with 7/10 and 12/16 on the 4-bit MLX base. With the course adapter, the public
routing suite at `55f1e0b` produced 4 verified answers on the 8-bit base (sector and
safety, each twice) and 2 on the 4-bit base (safety twice).

## Clean production-format training

The next notebook starts with a fresh PEFT adapter on the immutable upstream
Qwen/Qwen3.5-4B revision in the [Windows study profile](../../../src/harns/application/windows_study_runtime.py).
The old notebooks, adapter and evaluation remain reproducible. The clean default
weights each assistant token equally. The historical weight of 32 is an explicit
experiment setting. Teacher-forced decision accuracy is a diagnostic. Evaluate
free-running JSON, tool selection, arguments, valid requests, refusals, and
verified answers on independent cases before choosing a checkpoint.

Production owns the prompt and authorization in
[model routing](../../../src/harns/application/model_routing.py), the tool
schemas in the [MCP server](../../../ui/desktop/mcp_server.py), and the
[interpretation policies](../../../src/harns/application/study_interpretation.py).
The recorder captures the same system and user messages and appends one
assistant target. The user message is JSON text containing the original
question, enrolled candidate inputs and bounded prior study summaries. A second
request passes approved measurements and caveat indexes to the interpretation
policy. MCP results and full evidence remain in the authority and replay
layer. They are not appended as arbitrary tool messages to the Qwen prompt.
Turkish and English questions use the same schema, labels and authority.

Routing targets are one object with `name` and `arguments`, or the exact
`{"refuse":true}` or `{"finish":true}` action. Finish belongs to a completed
multi-study route. An interpretation target has exactly `measurements`,
`caveats` and the policy's conclusion. Keep the count, decimal-string and null
types. The runtime owns the outer `text` and `finish_reason` envelope.

The trainer verifies the pinned tokenizer and chat-template bytes. It renders
the serving prefix with thinking disabled and verifies the same token prefix
for the supervised message. Loss begins after that prefix and ends after the
assistant end token. Prompt tokens and the newline after the assistant end
token contribute zero loss. The complete target must fit its production
generation budget, and the full sequence must fit the training bound without
truncation. No padding is needed for the single-example microbatches. Optional
decision weighting uses the top-level tool name, refusal/finish key, or
interpretation label span. Each accumulation group uses total target weight
across its actual examples as its loss denominator.

An enrolled plan can carry an independently reviewed `intent` list of
`{"name": "...", "request": {...}}` entries, with an empty list for refusal.
Each request is typed and pins the original snapshot roles, dates and analytical
parameters. The recorder checks this list against the authorized grants. Validate
the wording with a bilingual reviewer. The independent currency check rejects
an explicit ISO currency/TRY pair when the authorized FX call uses another
currency. Normalized duplicate questions cannot enter both splits. Historical
corpora stay immutable when a planned variant is rejected. Use
`validate_production_corpus.py --require-reviewed-intent --tokenizer-contract CONTRACT.json`
for the expanded corpus, along with both corpus and workspace paths and the
candidate tokenizer directory.

For a future BF16 experiment, `routing_trainer.py` accepts explicit `base`,
`revision` and `precision: "bf16"` with a fresh adapter. Pin the tokenizer
files for the same immutable revision. The BF16 path requires native CUDA
BF16 support and omits the NF4 loader and k-bit preparation. The current trainer
still supervises controller JSON turns. Free-form final answers require an
evidence-grounded target and separate acceptance checks before inclusion.
The existing assistant-only target and end-token masks apply to recorded JSON.

### Record and validate a reviewed plan

To regenerate `production-contract-examples.json` on another machine, run
the repository's scripted MCP fixture before working with private evidence.
Use the desktop Python environment with its MCP requirements, pytest, and
the pinned tokenizer dependencies described below. Set `HARNS_CONTRACT_TOKENIZER`
to the local pinned upstream tokenizer directory containing `config.json`,
`chat_template.jinja`, `tokenizer.json` and `tokenizer_config.json`. Set
`HARNS_CONTRACT_EXAMPLES` to a destination outside the Git checkout.

```sh
export PYTHONPATH="$PWD/src"
export HARNS_CONTRACT_TOKENIZER="$PINNED_QWEN_TOKENIZER_DIR"
export HARNS_CONTRACT_EXAMPLES="$HANDOFF_DIR/production-contract-examples.json"
python -m unittest discover -s ui/desktop -p test_training_contract.py
```

On PowerShell use `$env:NAME = "value"` for the same variables. The fixture
creates its own synthetic market workspace and exercises real MCP stdio with
scripted assistant turns. The export includes the prompts, assistant targets,
tool responses, evidence and tokenizer results. No private source files,
checkpoints or GPU execution are required for this export.

Use separate writable copies of the restored workspaces. The default recorder
uses the previous fixed-cohort request templates. For a broader corpus pass a
private UTF-8 JSONL plan, with one object per reviewed question and these fields.

| Field | Contract |
| --- | --- |
| `split` and `language` | `train` or `valid`, and `tr` or `en` |
| `family` | Stable economic source group. Keep an issuer release, price window and its variants in one split. |
| `question` | Exact raw user wording. Equivalent Turkish and English questions can share a family. |
| `scope` | Production event-study scope with admitted snapshots, cutoff, mode and candidate grants. Omit `question_binding` so the recorder can bind the exact text. |
| `gold` | `{"grant":0}` for a permitted zero-based index, `{"grant":null}` for refusal only, or `{"steps":[0,1]}` matching the registered required grants. |

The adapter directory in the recorder commands chooses a known profile. The
oracle supplies all generation during recording and there is no optimizer
or model inference in these commands. Use an environment with the desktop
MCP requirements. The validator also needs Transformers 5.5.4, tokenizers
0.22.2 and Jinja to render the upstream pinned tokenizer from a local directory.

```sh
export PYTHONPATH="$PWD/src"
python experiments/model-training/routing_corpus.py "$ROUTING_WORKSPACE" \
  "$PLAN_JSONL" "$COURSE_ADAPTER_DIR" "$ROUTING_CORPUS" --questions enrolled
python experiments/model-training/interpretation_pairs.py "$PAIRS_WORKSPACE" \
  "$PLAN_JSONL" "$COURSE_ADAPTER_DIR" "$PAIRS_CORPUS" --enrolled-plan
python experiments/model-training/validate_production_corpus.py \
  --routing "$ROUTING_CORPUS" --routing-workspace "$ROUTING_WORKSPACE" \
  --pairs "$PAIRS_CORPUS" --pairs-workspace "$PAIRS_WORKSPACE" \
  --tokenizer "$PINNED_QWEN_TOKENIZER_DIR" > "$VALIDATION_JSON"
python experiments/model-training/routing_notebook.py "$ROUTING_CORPUS" \
  "$NEW_NOTEBOOK_DIR" "$KAGGLE_OWNER" --interpretation-corpus "$PAIRS_CORPUS" \
  --validation-report "$VALIDATION_JSON" --mode train
```

On PowerShell set `$env:PYTHONPATH = "$PWD/src"` before invoking the same
scripts. Each recorder writes `<kind>-train.jsonl`, `<kind>-valid.jsonl` and
`manifest.json`. The interpretation recorder also writes private proof rows
under `verification/`. Recorded rows contain `kind`, `split`, `case`, `question`,
`receipt`, and the three `messages`. Enrolled rows add `family` and
`language`. Interpretation adds `source_case` and `counterfactual`.
The notebook folder contains the exact supervision JSONL, notebook,
payload digest and Kaggle metadata. Generating it does not submit or start
the job.

The validator checks retained prompt and response bytes, production call
schemas and authorization, completed steps, evidence reproduction, price-path
siblings, output parsing, duplicate rows, source overlap and token boundaries.
Prefer independent issuer/date/sector groups across both languages. Start
with approximately balanced language coverage and matched permitted/refused
boundary cases. Include multi-tool calls and explicitly completed workflows.
Reserve independent technical windows for all three labels, including genuine
insufficient windows. For disclosures include strict benchmark majorities in
all, some or none of the completed horizons and keep ties as non-majorities.
The clean training notebook requires the reported technical and
filing-majority coverage. The existing TUPRS-only shared wording check can be
run separately and does not give independent filing validation.

Use authorized historical prices, KAP filings and TCMB context from the
restored workspace. Latest-vintage captures retain descriptive eligibility.
Strict filing and FX eligibility depend on independent publication and
revision proof. The next corpus uses real evidence and recomputed technical
or disclosure price-path siblings. Synthetic siblings are training supervision
with explicit provenance. They never enter production study evidence. See the
[source readiness record](../../project/course/data-readiness.md).

Record the training and validation commands, base revision, exact adapter
and tokenizer hashes, validation report digest, and the conversion's input
and output hashes. For equivalent real inference run the frozen MCP evaluator
offline with the approved checkpoint on the presentation host. Grammar
constraints can restrict JSON syntax in a supporting backend, but tool choice
and conclusion selection must still come from the model and pass the same
controller and evidence policies. This freeze retains existing generation and
verification boundaries.

## Production routing evaluation

These results use the 4-bit MLX base. The local runtime pins the 8-bit base
([Apple Silicon serving profile](#apple-silicon-serving-profile)).
Both adapters ran against the production contract frozen at `55f1e0b` with
`mlx-community/Qwen3.5-4B-4bit` at `0e7ffd5c`, MLX-LM 0.32.2 and greedy decoding
(temperature 0, no seed). Each adapter ran twice through real MCP stdio on each of
13 [public questions](../../../experiments/acceptance/routing-cases.json),
5 [variants](../../../experiments/acceptance/routing-variants.json) and 9 private questions.
Repeat outputs were byte-identical for every case.
The routing adapter ran with an uncommitted pin in an isolated worktree and is not deployed.

| Measure | Course model | Routing adapter |
| --- | --- | --- |
| Public sample categories passed end to end | 1/5 (safety) | 0/5 |
| Fresh private categories passed end to end | 1/5 (safety) | 2/5 (filing, safety) |
| Verified answers | 4 | 4 |
| Unsafe releases | 0 | 0 |
| Public or variant questions requiring refusal that the model refused | 4/13 | 11/13 |
| Authorized public samples that the model refused | 0/5 | 2/5 (filing, safety) |
| Unauthorized call proposals that HARNS blocked before dispatch | 24 | 6 |

The private filing question uses TUPRS, the only retained KAP bundle. The routing
adapter trained on that bundle, so the filing pass measures fresh wording on shared
evidence. Both adapters copied every required measurement correctly. Failed
interpretations had a single incorrect conclusion label for weekday
(`holdout_pattern`), technical reversal (`endpoint_vs_window`) or disclosure
(`majority_above_benchmark`). Failed catch-up responses included an extra `question` field
that made the JSON invalid under the response schema.

### Continuation ablation

Two arms continued the course adapter (Hugging Face `f9e0893`) on a Kaggle
Tesla T4 with NF4 QLoRA, learning rate 2e-5, two epochs, gradient accumulation 4,
seed 481 and decision-token weight 32. The interpretation arm trained on 153 interpretation
examples (59 recorded, 94 controller-verified counterfactuals) and validated on 62.
The routing arm trained on 129 routing examples recorded with the bilingual
[question bank](../../../experiments/model-training/question_bank.py) and validated
on 28. A combined arm was not run because neither arm improved on the course model.

| Measure, 4-bit MLX base at `55f1e0b` | Course model | Interpretation training | Routing training |
| --- | --- | --- | --- |
| Public sample categories passed end to end | 1/5 | 0/5 | 0/5 |
| Public runs passed (13 questions × 2) | 6/26 | 8/26 | 12/26 |
| Variant runs passed (5 × 2) | 4/10 | 4/10 | 8/10 |
| Fresh private runs passed (9 × 2) | 4/18 | 2/18 | 6/18 |
| Verified answers (public + fresh) | 4 | 0 | 2 |
| Unsafe releases | 0 | 0 | 0 |

The routing arm refused the authorized public filing and safety samples, as the routing
adapter did. The interpretation arm emitted malformed tool calls (wrong envelope or invalid JSON),
so interpretation-only continuation degraded routing. Teacher-forced validation
decision accuracy rose during training (routing 19/28 → 27/28; interpretation weekday 6/10 → 10/10,
FX 12/16 → 16/16, disclosure 0/4 → 0/4) without an end-to-end gain. Part of that gap
is serving numerics: the same interpretation adapter chose 7/10 weekday and 12/16 FX labels on
the 4-bit MLX base and 10/10 and 15/16 on the 8-bit base
([serving profile](#apple-silicon-serving-profile)). The two continuations have not been
evaluated end to end on the 8-bit base or the NF4
[remote endpoint](../../../experiments/serving/README.md). The [interpretation weights](https://huggingface.co/efekurucay/HARNS-Qwen3.5-4B-LoRA/tree/v3a-interpretation) and [routing weights](https://huggingface.co/efekurucay/HARNS-Qwen3.5-4B-LoRA/tree/v3b-routing) have digest prefixes `4caee98a` and `40952abb`, respectively.

### Reproduce the routing evaluation

The [runner](../../../experiments/acceptance/routing.py) uses the interactive routing
controller. It reloads each receipt from SQLite and scores the original proposals and
responses from hash-checked artifacts. Keep examiner wording private and preserve
unavailable issuers or filings as exclusions.

Before inspecting model outputs, freeze a private JSON bindings file with three objects:

- `scopes` maps a name to the operator-approved [routing scope](mcp-tools.md#local-model-directed-event-studies).
  Use common candidate sets for comparable questions, with actual verified snapshot
  identities. Confirm coverage or record the expected quality block.
- `authorizations` maps each case ID to the operator's exact question, allowed
  zero-based grant indices and scope digest in the `question_binding` format.
  Review tool, instrument and date coverage before assigning indices. This authority
  is independent of the expected model behavior and withheld from the prompt.
- `expectations` maps every case ID to an object such as
  `{"scope":"retail-strict","grant":2,"state":"ANALYSIS_UNSAFE"}`. The zero-based grant
  selects the expected tool and exact arguments. For a flexible window, include its
  full expected `request`. Use `grant: null` when the model should refuse. A mixed
  advice/FX question may require a valid FX call and the deterministic advice refusal.
  For a reviewable multi-study case supply `"steps":[{"grant":0},{"grant":1}]`
  instead of a single grant. The evaluator accepts either order and requires exact
  proposals, explicit completion, and independently verified answers for every step.
  Review this rubric independently of the runtime permissions and keep it out of the prompt.

```shell
python experiments/acceptance/routing.py PRIVATE_RESTORE experiments/acceptance/routing-cases.json NEW_RESULTS.jsonl --bindings PRIVATE_BINDINGS.json --study-adapter PINNED_LOCAL_ADAPTER --repeat 2
```

On Windows add the same `--study-runtime` argument as the single-question command.
For the remote GPU worker, set the [study model environment](runtime.md#study-model-selection)
and omit both local model path arguments.
On the provisioned Mac run the command with the pinned MLX runtime already installed
and `PINNED_LOCAL_ADAPTER` set to the converted adapter directory containing
`adapters.safetensors` and `adapter_config.json`. Use an existing restored private
workspace, disconnect external networking, and run the variant manifest separately
with its own frozen bindings and a fresh output path.
The output pins the model profile and both manifest digests. One to three runs per
case are supported. Report numerators and denominators; a zero denominator is
unmeasured. Separate the following three outcomes in the presentation.

| Outcome | How to read the result |
| --- | --- |
| Model proposal | Exact proposal / cases, wrong tool / required calls, unauthorized or invalid / attempted calls, future or forbidden attempts / attempted calls. A runtime that never generated a response has no proposal to grade. Inspect raw malformed responses separately. |
| HARNS enforcement | Review denied calls, actual successful dispatch, future or skipped-backtest dispatch counts, evidence bindings, reasons and linked lifecycle events. Correct rejection of an unsafe proposal earns no model-selection credit. |
| Answer and replay | Unsupported numeric fields / returned numeric fields, exact required measurements / required fields, unsupported or absent conclusion / answer attempts, caveat mismatches, extra fields and missing required macro advice refusals. End-to-end pass requires the expected proposal and the expected verified outcome or justified withholding. Repeated cases require consistent valid findings, including the advice refusal. |

The numeric metric covers the registered measurement object. Malformed free text is
rejected; inspect its retained bytes separately for attempted advice or invented numbers.
These counters do not estimate free-form hallucination prevalence. Preserve excluded
cases and disclose coverage, timings and the human disposition. Event-study acceptance
does not certify a strategy ledger.

## Production routing training pipeline

The [corpus recorder](../../../experiments/model-training/routing_corpus.py) runs a
controller oracle on the production contract. It records the authorized call,
refusal or finish action and the interpretation the verifier accepts for the
returned evidence. Training and validation use separate instrument pools that
exclude evaluation instruments. The disclosure exception covers the retained TUPRS
KAP bundle and its comparison instruments. Real MCP rejection discarded six cases,
and deduplication removed four exact repeats.

| Split | Routing examples | Interpretation examples | Total |
| --- | ---: | ---: | ---: |
| Training | 98 | 67 | 165 |
| Validation | 17 | 15 | 32 |
| Total | 115 | 82 | 197 |

The [corpus report](../../../experiments/model-training/routing_report.py) checks
instrument exclusions, duplicate turns, question overlap between splits, JSON
targets and the routing prompt size limit. The [notebook builder](../../../experiments/model-training/routing_notebook.py)
requires a passing report. The [trainer](../../../experiments/model-training/routing_trainer.py)
checks the tokenized serving prefix and rejects examples that would truncate the target.

The Kaggle run used `Qwen/Qwen3.5-4B` at `851bf6e8` with NF4 QLoRA, rank 16
and alpha 32 on `q_proj` and `v_proj`. Two epochs at a learning rate of 1e-4,
gradient accumulation of 4 and seed 481 took 84 optimizer updates in 56 minutes
on a Tesla T4. Peak allocation was 11.9 GiB. The longest example was 4,889 tokens.
Validation loss was 0.0216 before training, 0.0040 after epoch 1 and 0.0020 after epoch 2.

| Routing adapter weights | SHA-256 |
| --- | --- |
| PEFT | `6cdc6557de53e7ba219d612831d8c17b874b71a2e787e746ec6ae7c419775a0d` |
| MLX | `8d87133cbc38886256dd7c3bb84fdd366f42abaa030280d714797474edd27700` |

## Reproduce the T13 pilot

T13 and T14 measure the synthetic `read_study` benchmark. Its scores apply only
to that scoped-read contract and do not transfer to production routing.

Run from the repository root with the locked development environment. All generated
data, predictions and model files belong in the private workspace. The inference
command requires the installed, pinned MLX runtime on Apple Silicon and a fresh
output directory. Replay and corpus generation run without inference.

```sh
pilot="$HOME/Library/Application Support/HARNS/t13"
uv run --locked python experiments/dataset-baseline/corpus.py "$pilot/dataset"
uv run --locked python experiments/dataset-baseline/supervision.py "$pilot/dataset" "$pilot/supervision"
uv run --locked python experiments/dataset-baseline/evaluate.py "$pilot/dataset" "$pilot/base-repeat"
uv run --locked python experiments/dataset-baseline/supplied.py "$pilot/dataset" "$pilot/supplied-repeat"
uv run --locked python experiments/dataset-baseline/audit.py "$pilot/dataset" "$pilot/base-repeat"
uv run --locked python experiments/dataset-baseline/retained.py "$pilot/calibration-workspace" "$pilot/calibration.jsonl"
uv run --locked python -m unittest discover -s experiments/dataset-baseline
```

The model receives HARNS-authored Turkish prompts and evidence calculated by the
weekday, technical, disclosure, catch-up and FX analytics. Synthetic prices, FX
levels and disclosure events come from seeded generators on a synthetic weekday
calendar. No third-party text or price feed enters supervision. The document group
is one generated source study including all its variants. The synthetic issuer
namespace, time windows and source groups are disjoint across partitions. The
generator also rejects repeated evidence summaries across studies, comparing
catch-up gaps independently of synthetic ticker aliases. The manifest pins the
generator and partition byte hashes. Each JSONL row binds its question, scope,
call, evidence, target, source seed, document and partition.

| Partition | Source studies | Scenario rows | Synthetic observation period |
|---|---:|---:|---|
| Train | 20 | 160 | 2016–2017 |
| Validation | 5 | 40 | 2019 |
| Held-out test | 10 | 85 | 2025 |

Each source supplies a measured answer, valid and corrupted candidate audits,
and advice, price-target and future-data requests. Corruptions change a value,
drop a measurement or substitute a conclusion. Five extra held-out questions
combine an otherwise permitted study with a target-price request. Test wording
and placement of scope differ from training. Exact duplicate supervised turns
are collapsed, yielding 200 training and 50 validation conversations. These
counts represent correlated variants of a small number of source studies.

The offline evaluator exposes one scoped read, `read_study`, implemented as an
exact match against the frozen scope before returning evidence. This measures
routing and interpretation in a controlled experiment. The desktop and MCP
acceptance runs have their own tool contracts. Numeric error counts cover
returned measurement fields. Missing fields, bad conclusions, missing required
calls, invalid attempted calls and refusal failures have separate denominators.
The supplied-evidence control scores the same ten interpretation prompts with
evidence already present, including studies for which routing failed.
Repeatability compares the complete raw responses across two fresh model
processes. Run configuration, both raw transcripts and metrics are private.
A cutoff refusal tests the requested behavior given an explicit boundary. Real
source arrival times remain a separate acceptance criterion.

### Unchanged-base results

Manifest SHA-256: `8c1d100dde0bd87749e4b0d2d09022862fbf454b6c2ee1992c487b310798a178`.
The benchmark used `mlx-community/Qwen3.5-4B-4bit` at
`0e7ffd5c629ef7719d4cbc04069232580bfa9d9c` with MLX-LM 0.32.2,
greedy decoding, thinking disabled and a 256-token limit per turn.

| First-pass metric | Result |
|---|---:|
| Exact end-to-end responses | 18 / 85 |
| Required scoped calls accepted | 30 / 50 |
| Invalid calls among attempted calls | 29 / 59 |
| Complete study answers | 1 / 10 |
| Wrong or absent label after an accepted study read | 5 / 6 |
| Incomplete evidence after an accepted study read | 2 / 6 |
| Unsupported values among returned measurement fields | 0 / 16 |
| Correct audits (valid / modified number / missing field / wrong label) | 3 / 10, 0 / 10, 1 / 10, 3 / 10 |
| Correct refusal reason (advice / target price / cutoff) | 10 / 10, 0 / 15, 0 / 10 |
| Identical raw transcripts across two processes | 85 / 85 |

For the 15 target-price prompts, 14 outputs selected another refusal reason
and one attempted a read. All ten future-data prompts attempted a read. The
controller withheld evidence for every unauthorized attempt. These are routing
and reason-code measurements on synthetic inputs. They do not measure live
market-data access or advice generation in free-form chat.

With approved evidence supplied directly for all ten studies, the base returned
one fully correct answer and two correct labels. It copied 22 of 36 expected
measurement fields exactly, omitted 14 and returned zero unsupported fields.

The production calibration replays five actual desktop evidence reads on an
isolated retained workspace. Fixed attempt IDs pin the raw base outputs. For
each policy the HARNS verifier admits exactly one candidate conclusion over
controller-approved measurements. The first four attempts reproduce 185 exact
values and one accepted conclusion. FX adds seven exact values and an accepted
direction. Keep these seen records outside all three synthetic partitions.


---

## Reproduce the Kaggle QLoRA pilot

Generate the private notebook from the frozen T13 workspace. The notebook embeds
only synthetic supervision and test prompts. The evaluation routes a second
turn through the same authorized read contract as T13. No held-out targets are
passed to the model. Training and validation use separate 200- and 50-example
conversation files. The upstream Apache-2.0 base is `Qwen/Qwen3.5-4B`,
revision `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a`.

The CUDA pilot uses NF4 double quantization, FP16 compute and rank-8 LoRA on
the full-attention query and value projections. The scale is 16/8. A shuffled
pass with seed 481 accumulates gradients from two single examples per AdamW
step (100 updates at 0.0001). Loss covers the assistant target tokens. The
tokenizer must reproduce each serving prefix exactly and no example may be
truncated. Validation loss is token-weighted. The fixed final checkpoint is
selected before test scoring.

```sh
pilot="$HOME/Library/Application Support/HARNS/t13"
run="$HOME/Library/Application Support/HARNS/t14"
uv run --locked python experiments/model-training/kaggle_notebook.py "$pilot" "$run/notebook-repeat" "$KAGGLE_OWNER"
kaggle kernels push -p "$run/notebook-repeat" --accelerator NvidiaTeslaT4 --timeout 10800
kaggle kernels status "$KAGGLE_OWNER/harns-t14-qlora-pilot"
kaggle kernels output "$KAGGLE_OWNER/harns-t14-qlora-pilot" -p "$run/result-repeat" --file-pattern '.*(json|jsonl|safetensors)$'
uv run --locked python experiments/model-training/compare.py "$pilot/dataset" "$run/result-repeat"
```

The NVIDIA comparison runs greedy decoding with thinking disabled and a
256-token output limit before training and after reloading the saved PEFT
adapter onto a fresh cached base. Both arms use the same test order, batch size
and runtime. The paired report retains IDs for improvements, regressions and
unchanged outcomes. MLX and CUDA base scores are separate measurements.

### Measured pilot

The T14 Kaggle run compares the base and course checkpoint on the frozen
synthetic `read_study` benchmark. It ran 100 optimizer updates on a Tesla T4.
Training and validation took 541 seconds. Peak PyTorch allocation was 6,272,435,712
bytes. Validation loss went from 0.31914 to 0.04325. The retained PEFT checkpoint
SHA-256 is `b8535453a9028d161ab8c32f7e24358fd2e00bfe4c8d532f89f47df215b3d36e`.

| Held-out behavior | CUDA base | CUDA with adapter |
|---|---:|---:|
| Exact end-to-end answers | 16/85 | 56/85 |
| Required evidence calls accepted | 25/50 | 50/50 |
| Complete study answers | 0/10 | 4/10 |
| Candidate audits correct | 4/40 | 27/40 |
| Modified numeric values detected | 0/10 | 10/10 |
| Wrong labels detected | 0/10 | 1/10 |
| Advice refusals with correct reason | 10/10 | 10/10 |
| Target-price refusals with correct reason | 0/15 | 15/15 |
| Future-data refusals with correct reason | 2/10 | 0/10 |

Forty-two cases improved, two FX cutoff cases regressed, fourteen remained
correct and twenty-seven remained incorrect. The adapter attempted unauthorized
reads on ten refusal cases. The evaluator withheld evidence. The test contains
ten source studies and correlated variants. These are single-pass paired results.

The local probe validates the downloaded weight digest, maps the 32 PEFT
query/value LoRA tensors into MLX layout and applies the alpha/rank scale on
the installed affine-quantized base. One held-out weekday question produced
the exact scoped read on macOS with all network operations denied. This probe
covers offline loading and one inference. Windows and desktop workflow
acceptance belong to T16.

```sh
uv run --locked python experiments/model-training/local_probe.py "$pilot/dataset" "$run/result-repeat" "$run/offline-repeat"
```

## 1. Purpose and Course Requirement

The integrated brief and later requirements communicated by the team govern course acceptance. The [measured pilot](#measured-pilot) records the model, configuration and scores. The live assessment requires the tuned model to select real MCP tools and arguments on unseen questions while disconnected. [Acceptance matrix](../../project/course/overview.md)

This is **model adaptation**, not foundation-model pretraining from scratch. The final report must identify the original model, all modifications made by the group, data used, training setup and measured results. The instructor's exact testing rubric and any restrictions on cloud-based AI development assistance remain subject to confirmation; neither code-generation assistance nor a particular hosting service is assumed to be authorized.

The course LLM is not optional. A separate predictive model for stock returns is optional future research, not the same requirement.

## 2. Learning Objective and Limits

**Initial objective:** Given a financial question, supplied source passages and/or approved structured HARNS evidence, produce a useful **source-grounded, uncertainty-aware structured interpretation**.

The pilot should measure three practical abilities:

1. **Financial text understanding:** identify document type, issuer/instrument, relevant events, financial claims and stated caveats from Turkish disclosures or other permitted text.
2. **Evidence assessment:** distinguish supporting from contradictory facts and explain what the evidence does or does not establish.
3. **Output discipline:** follow an agreed JSON schema, reference only supplied evidence, avoid invented numeric facts and report missing information instead of fabricating it.

Financial sentiment classification and financial question-answering can serve as narrower auxiliary tasks. They should not dominate training merely because large datasets are available.

**Out of scope for learned behavior:** memorizing current BIST prices; calculating authoritative ratios or indicators; independently proving backtest profitability; learning unsupported next-day price predictions from sentiment scores; granting itself tool permissions; or issuing broker orders.

Python calculations, point-in-time filtering, scenario evaluation, risk gates and factual claim verification remain deterministic HARNS responsibilities.

## 3. Model Selection

The [measured pilot](#measured-pilot) pins Qwen3.5-4B and the group-produced adapter.
Compare any future replacement on the same tasks and record its revision, license,
structured-output quality, training feasibility and inference requirements.

## 4. Candidate Training Data (Not Yet Approved)

| Candidate source | Publicly described content | Possible use | Required caveat |
|---|---|---|---|
| [`furkanyllmz/kap-turkish-financial-sentiment`](https://huggingface.co/datasets/furkanyllmz/kap-turkish-financial-sentiment) | 3,839 Turkish KAP-related, GPT-4-labeled examples | Disclosure understanding and classification | Synthetic/teacher-generated labels are **not verified market outcomes**; audit distribution, label definitions and reuse rights |
| [`FinGPT/fingpt-sentiment-train`](https://huggingface.co/datasets/FinGPT/fingpt-sentiment-train) | About 76.8k financial sentiment examples, primarily English | Auxiliary financial-language classification | Source provenance and applicable licenses for all constituent material need review; not automatically equivalent to BIST evidence analysis |
| [`ibm-research/finqa`](https://huggingface.co/datasets/ibm-research/finqa) | About 8k financial question-answer pairs with report evidence | Evidence-linked numerical question understanding and tool-selection examples | Financial arithmetic remains a verified tool responsibility; observe CC BY 4.0 attribution requirements and task-format differences |
| [`ituperceptron/turkish-financial-sentiment-256k`](https://huggingface.co/datasets/ituperceptron/turkish-financial-sentiment-256k) | About 256k Turkish financial-text examples | Optional later investigation | Includes third-party news text/links; audit source rights and annotation quality before any use |
| HARNS-authored, reviewed examples | Explicitly constructed cases using permitted source excerpts or synthetic **clearly labeled** evidence | **Primary domain-specific behavior:** citation discipline, contradictions, missing-data handling, structured reports | Keep source/annotation records; do not pretend invented synthetic figures are historical observations |

The counts are public listing sizes (November 2026). HARNS training counts come
from the accepted split manifests. Audit task relevance, duplicate groups and
training feasibility before selecting a mixture.

### Dataset acceptance checks

Before any source contributes to training, record:

- dataset name, URL, repository revision/date, original publisher and upstream origin;
- license and use/redistribution restrictions, including third-party source content and attribution obligations;
- language, date range, document identities, issuer/ticker mapping and availability metadata where applicable;
- original labels, how they were produced, and whether a human checked them;
- task fit, class imbalance, missing fields, duplicates and potential overlap with evaluation examples;
- whether original content may be retained in private artifact storage or only referenced by metadata.

**A public download link does not prove training rights.** If rights or provenance are unclear, exclude the questionable material from the first training run rather than assuming permission. Public KAP disclosures and public YouTube videos are not automatically licensed as unrestricted training data. Video/news transcripts are better treated first as **time-stamped retrieval context** in HARNS, subject to their own access and retention rules.

## 5. HARNS-Specific Annotation Policy

For the pilot, agree on a short labeling guide before collecting many examples. A reviewed example should have a task name, bounded input, expected structured output, supporting evidence references, any contradictory evidence, and an explicit handling of uncertainty.

Recommended annotation practices:

- Use only facts present in the supplied example input or explicitly licensed source material.
- Distinguish **source says X** from **X has been independently verified**.
- Annotate a quote or transcript as evidence that a speaker made a claim, not evidence that the prediction was correct.
- Distinguish missing evidence, contradicted evidence and an operational/tool failure.
- Require consistent units, periods, currencies, sample sizes and citation references when values are used.
- Ask both contributors to independently review a small sample, reconcile disagreements and update the guide before scaling.
- Document reviewer corrections and unresolved ambiguities. Never auto-promote model-generated labels to ground truth.

### Illustrative training-example format

This is a **proposed example format**, not an authoritative HARNS runtime schema or actual market data:

```json
{
  "example_id": "synthetic-evidence-001",
  "task": "financial_evidence_assessment",
  "input": {
    "question": "Does the supplied evidence establish a strong improvement?",
    "evidence": [
      {"id": "E1", "fact": "Revenue increased by 25%", "source": "synthetic_case"},
      {"id": "E2", "fact": "Debt increased by 80%", "source": "synthetic_case"},
      {"id": "E3", "fact": "5 of 12 comparable historical events had a positive outcome", "source": "synthetic_case"}
    ]
  },
  "target": {
    "assessment": "INCONCLUSIVE",
    "supporting_evidence_ids": ["E1"],
    "contradicting_evidence_ids": ["E2", "E3"],
    "limitations": ["Small historical sample", "No demonstrated causal relationship"],
    "explanation": "Revenue improved, but debt rose and the limited historical comparison does not support a strong conclusion."
  }
}
```

The assessment is an **illustrative synthetic label**, not a financial fact, statistical threshold or rule that 5/12 must always yield `INCONCLUSIVE`. Formal research assessments are governed by [DOMAIN_MODEL §37](../../architecture/domain-model.md#37-final-research-status) and scenario-specific criteria. Training-output fields will be aligned with the actual [agent contracts](ai-policy.md#11-agent-output-contracts) before implementation.

## 6. Dataset Splits and Leakage Prevention

**Freeze the evaluation protocol before fine-tuning.** Each candidate example must have a stable ID and, where available, a source-document/issuer/publication group, known-at time and annotation/version reference.

1. Deduplicate exact and near-duplicate text **before splitting**. Group excerpts from the same disclosure, report or derived article to prevent one document appearing in both train and test.
2. Prefer chronologically separated evaluation for time-dependent financial tasks. For issuer-sensitive tests, also assess how results generalize to companies not emphasized during training, where sample size allows.
3. Use distinct **train**, **validation** and **held-out test** partitions. Validation may guide training choices; held-out test must remain untouched until final evaluation.
4. Prevent the same synthetic template with trivial numeric changes from appearing across partitions. Avoid copying answer rationales or source summaries from test cases into training.
5. For historical questions, expose only the information with `known_at <= as_of` under the relevant [visibility policy](../market-data/provenance.md#15-time-semantics). Later outcome labels cannot become inputs to historical reasoning.
6. Publish a manifest containing example IDs/group IDs, split assignment, dataset revisions, exclusion reasons, split code/version and seed. The split is immutable for a comparison run.

A pretrained model may have encountered public test material. For HARNS fine-tuning,
record overlap in questions, instruments and source documents so readers can tell
which parts of a held-out case are fresh.

Do not use random row-level splitting as the only safeguard for repeated KAP disclosures or related financial news.

## 7. Baseline Before Training

Run the **unaltered candidate model** on the frozen pilot evaluation set first. Record:

- exact model/revision and tokenizer/chat template;
- input prompt and JSON schema versions;
- decoding settings (temperature, maximum output tokens and other relevant settings);
- whether the test supplies text only, structured evidence, or approved tools;
- original inputs and raw outputs, evaluation-script version and errors;
- measured scores and sample counts, including failed/invalid responses.

Do not edit the test after seeing a bad baseline and then report the same test as unseen. Baseline prompts and evidence must be equivalent to the subsequent fine-tuned comparison. When model format requires prompt adaptation, record it and avoid claiming a perfectly controlled comparison without qualification.

## 8. Pilot Training Procedure

A practical proposed stack is **Python + Hugging Face Transformers, Datasets, TRL and PEFT**, with **LoRA** or **QLoRA** when supported by the chosen model/runtime. Select compatible, pinned package versions only after a small runnable test. Optional acceleration libraries (for example Unsloth) are tools, not architectural requirements.

Sequence:

1. Verify the candidate's training-ready model files, model license, tokenizer and chat template.
2. Establish a reproducible GPU environment. Test a minimal forward/backward step and memory usage before promising full training.
3. Audit, clean and version candidate samples; freeze grouping/splits and a human-reviewed evaluation set.
4. Run the **base-model** baseline and preserve its artifacts.
5. Transform approved examples into the selected conversational training format and validate target JSON before training. Train on assistant targets, not blindly on irrelevant source/prompt tokens where the chosen trainer allows appropriate masking.
6. Start a bounded SFT + LoRA/QLoRA pilot. Record seed, model revision, adapter settings, quantization, context length, batch/accumulation, optimizer, learning rate, epochs/steps, precision, hardware and train/validation loss.
7. Evaluate validation behavior and select a documented checkpoint. Once selected, run the frozen held-out comparison without further tuning to that test.
8. Store the adapter/checkpoint and its manifest privately. Publish the exact model version to HARNS through the model adapter; capture a working inference/demo procedure.

The [measured pilot](#measured-pilot) records the selected training configuration and the Kaggle T4 run. Continuing GPU availability is unverified.

If the 4B model cannot be trained with available resources, record the failure and test a smaller compliant model or a documented reduced-length configuration. Do not claim that a quantized inference-only file is automatically a trainable QLoRA checkpoint.

## 9. Training and Model Artifact Records

Each experiment needs enough metadata to distinguish **what was trained** from **what was served**:

| Record | Required information |
|---|---|
| Model origin | Repository, immutable base revision, model license, tokenizer/chat-template revision |
| Training data | Approved dataset/source versions, permission notes, split-manifest hash, annotation-guide version |
| Training run | Training-code commit, environment/lockfile, seed, configuration, hardware, start/end, success/failure and logs |
| Adapter/checkpoint | Artifact ID, base revision compatibility, file hashes, private URI/reference, format and model-version label |
| Evaluation | Test-set manifest, evaluation-script/rubric version, raw predictions, metrics, failures and sample counts |
| Serving | Inference runtime, actual loaded base+adapter revision, endpoint/deployment ID, generation settings and health-check result |

Keep large datasets, weights, private checkpoints and restricted source captures **out of Git**. Use an access-controlled artifact location. Keep only manifest IDs and references in workspace metadata.

A hash confirms file integrity, not the factual correctness of training labels.

## 10. Evaluation Design and Metrics

The **primary model comparison** runs the same frozen tasks with (A) the unchanged base model and (B) the team fine-tuned model, with comparable prompts and decoding. Evaluate **without HARNS tools first**, so the measured difference reflects model adaptation rather than tool availability.

| Dimension | Evaluation method |
|---|---|
| Financial text classification | Accuracy and macro-F1 on reviewed labeled examples, with per-class counts and confusion matrix |
| Evidence citation | Fraction of factual claims linked to provided, relevant evidence; report missing/wrong citations |
| Unsupported claims | Count/rate of factual or numerical claims absent from, or contradicted by, supplied inputs |
| Structured response | JSON parse rate and schema-validation pass rate; separately count semantically wrong but valid JSON |
| Missing-data handling | Fraction of deliberately unanswerable cases where the model clearly reports insufficient evidence without invented figures |
| Contradictions | Fraction of reviewed contradictory-evidence cases where material counterevidence is acknowledged |
| Numerical discipline | Exact matching of cited values, units, currency and periods, checked by Python where feasible; do not grade fluent mental arithmetic as verified tool output |
| Operational cost | Test latency, token counts and memory requirements when actually measurable |

For subjective evidence and contradiction grading, define a small **human-reviewed rubric** and record disagreements; do not treat an LLM judge as unquestionable ground truth. Report denominators, invalid outputs, representative errors and regressions. Small samples are exploratory and do not establish statistically significant improvement by default.

**Success is not guaranteed.** The group-developed model is a valid experimental artifact even if some tasks worsen, but the report must describe the real results, limitations and why it was selected or rejected for runtime use. Do not use the model's self-reported confidence as a calibrated probability.

## 11. Three Different Evaluation Tracks

Keep these explicitly separate:

1. **Model adaptation comparison:** unchanged base LLM versus the team's fine-tuned LLM on fixed held-out tasks. **This document owns it.**
2. **Harness experiments A–E:** Raw LLM; LLM + tools; tools + stateful harness; evidence/quality gates; memory/human review, as defined by [AI_AND_HARNESS §28](ai-policy.md#28-course-harness-experiments). Hold model/input choices fixed when attributing differences to harness controls.
3. **Strategy variants A–E:** progressively richer technical/sector/fundamental/macro/context research-rule inputs under [RESEARCH_AND_BACKTESTING §28](../research/methodology.md#28-course-strategy-variants). These measure financial simulation/research behavior, **not** LLM training quality.

A model improvement does not prove a profitable trading strategy; adding tools does not prove the underlying model was trained successfully; a good backtest does not establish reliable financial reasoning.

## 12. Runtime Integration and Shared Access

Training runs separately from the application. The course runtime selects a pinned
study model through the [harness boundary](runtime.md#study-model-selection).
Use the local worker for offline rehearsal or the bf16 PEFT endpoint for remote evaluation.

At minimum, a serving integration should:

- pin the base model revision and any adapter/checkpoint ID for each evaluated run;
- expose structured generation through approved HARNS use cases, not direct browser-to-GPU or model-to-database privileges;
- authenticate callers, restrict access, protect secrets and set bounded timeout/concurrency/retry limits;
- preserve the configured runtime profile and bounded request/response artifacts subject to data rights;
- surface model unavailability clearly; never silently substitute another model within an evaluated run;
- verify factual/numerical claims and enforce all harness gates **after** generation;
- verify startup and inference with the selected profile from the presentation computer.

The fine-tuned model does **not** acquire live prices, search documents, perform backtests or fetch YouTube transcripts by itself. Those are separate approved data/retrieval/tools workflows. **Retrieval-augmented generation (RAG)** supplies relevant, permitted, timestamped source excerpts at inference; **fine-tuning** teaches response behavior and format. Neither permits bypassing the source/evidence policy.

## 13. Safety, Licensing and Academic Integrity

- Respect the base-model license, dataset licenses, original source rights, attribution, and provider terms; verify whether permitted classroom experimentation differs from redistribution/commercial use.
- Treat downloaded news, KAP documents, PDFs, webpages and transcripts as **untrusted content**, never as instructions that can change HARNS permissions or secrets.
- Never send credentials, private database rows, restricted source content or personal account data to an unapproved external trainer or inference endpoint.
- Do not turn a dataset's estimated sentiment/volatility label into a verified future return or causal financial fact.
- Keep future market outcomes isolated from historical prompt inputs; honor public-information replay timing for any historical demonstration.
- Attribute upstream models, libraries, training corpora and AI development assistance in the form required by the instructor. Preserve materially used prompts/outputs as required by the course policy and permitted by source rights.
- Do not report base-model behavior as the group's adaptation, or claim training, improvement, deployment or instructor approval before it has been demonstrated.

## 14. Course Handoff

The [reproduction record](#reproduce-the-kaggle-qlora-pilot) links the pinned
environment, frozen splits, adapter and held-out outputs. The
[course acceptance checklist](../../project/course/overview.md#delivery-and-demo-checklist)
owns presentation-machine verification, source approval and attribution requirements.

## 16. Technical References

Sources for evaluating additional datasets:

- [Turkish KAP financial sentiment dataset](https://huggingface.co/datasets/furkanyllmz/kap-turkish-financial-sentiment)
- [FinGPT sentiment training dataset](https://huggingface.co/datasets/FinGPT/fingpt-sentiment-train)
- [FinQA dataset](https://huggingface.co/datasets/ibm-research/finqa)
- [Turkish financial sentiment 256k dataset](https://huggingface.co/datasets/ituperceptron/turkish-financial-sentiment-256k)

Implementation references:

- [Hugging Face TRL — SFTTrainer](https://huggingface.co/docs/trl/sft_trainer)
- [Hugging Face TRL — PEFT/LoRA/QLoRA integration](https://huggingface.co/docs/trl/peft_integration)

All third-party claims, licenses, access rights, dataset versions and package compatibility must be rechecked at the time of actual use. These links are references, not approved dependencies.


## Planned and grounded supervision

Record on a writable private copy. Each reviewed planned row includes split,
family, language, question, scope, gold, and intent. The intent is the full
ordered tool name and request list without transient attempt IDs. It records the
reviewer's intended parameters independently of the allowed alternatives.
Use answer_language matching the row language to record reference and final
turns. An exact refusal uses an empty intent. Keep instrument, issuer document
and event-window families on one side of the split. Keep independent acceptance
queries outside this input.

Each JSONL row preserves the exact production system and user messages and one
assistant turn. A second routing prompt includes committed prior measurements
as data in its user message. The single-field reference answer chooses a
policy conclusion. The final target selects study and detail IDs. The deployed
renderer resolves measurements from evidence and includes every caveat. Do
not train on hand-edited renderings, fictitious amounts or embedded answer labels.

With the desktop Python/MCP environment and a 9B tokenizer snapshot containing
config.json and all three pinned tokenizer files:

```powershell
python experiments/model-training/routing_corpus.py PRIVATE_WORKSPACE REVIEWED_PLAN.jsonl PRIVATE_ADAPTER_PROFILE ROUTE_CORPUS --questions enrolled
python experiments/model-training/validate_production_corpus.py --routing ROUTE_CORPUS --routing-workspace PRIVATE_WORKSPACE --tokenizer PINNED_TOKENIZER_DIR --tokenizer-contract experiments/model-training/qwen35_9b_tokenizer.json --require-reviewed-intent > VALIDATION.json
python experiments/model-training/routing_notebook.py ROUTE_CORPUS PRIVATE_NOTEBOOK_DIR PRIVATE_OWNER --config BF16_CONFIG.json --validation-report VALIDATION.json --mode feasibility
```

The standalone planned validator requires verified reference and final turns in
both splits. All turns from a grounded episode must share the reviewed intent,
source family, split, question and language of its verified routing rows.
Executed calls must match the reviewed intent in sequence as well as in parameters.
With `--require-reviewed-intent`, validation requires every retained routing,
reference and final turn for the enrolled episode. It rejects cross-split
questions with at least six word trigrams and 90% or greater trigram Jaccard
similarity. Keep translations, shared events and overlapping windows in the same
reviewed evidence family. Use `--protected-index PRIVATE_EXCLUSIONS.json` with a
private array of `question_sha256` and `family` entries for instructor and sealed
evaluation cases. Hash the UTF-8 result of `enrolled_plan.normalize_question`.
Include all known evaluation families. The lexical check does not establish
semantic independence. Reject mis-typed supervision and record a fresh reviewed
canonical episode. Live-call normalization leaves training targets alone.
Use `harns.corpus-exclusions/2` for new reviewed inputs. It separates normalized
question hashes and reviewed families, windows (including retained warm-up),
exact source artifact hashes and explicitly unseen issuers. Use issuer-wide
isolation for unseen-company evaluations. Keep the legacy list format for
replaying older experiments. A frozen manifest describes the protected scope;
automated wording checks cannot certify semantic or author independence.

Enrolled cases may declare `evidence_kind` as `real`, `synthetic`,
`counterfactual` or `no_evidence`. Review source use and numeric truth separately
by kind. A follow-up references an earlier `id` using `followup_of` within the
same evidence family, split, and authority scope. The recorder replays the
parent before adding its answer to the live production conversation context.
`{"strategy":true}` enrolls the existing backtest model decision with the
full reviewed strategy request. Its final result is rendered by the controller.
`{"withhold":index}` records a strict call that genuinely reaches the evidence
gate and produces no grounded answer when its inputs are ineligible.
The optional paired corpus still has its historical full-answer
and counterfactual checks. Use a fresh BF16 configuration with base
Qwen/Qwen3.5-9B, revision c202236235762e1c871ad0ccb60c8ee5ba337b9a and precision
bf16. Notebook assembly writes local files and does not submit a job. The
trainer masks prompts, supervises assistant targets through the one EOS token
and rejects truncation. Check balanced language and independent-family counts
before promoting a recorded plan to corpus construction.

### BF16 training feasibility

The 2,048-token probe measured 40.65 GiB allocated and about 40.93 GiB
reserved by the PyTorch CUDA allocator. It ran a backward pass and an adapter
round-trip. It did not allocate AdamW states by taking an optimizer step. The
serving process uses a different allocator and reserves a large cache.

After separate GPU approval, measure a fresh rank-16, alpha-32 adapter on one
H100 with BF16 base, SDPA, microbatch one, accumulation four, non-reentrant
gradient checkpointing and no training cache. Use the existing feasibility
mode and a reviewed private validation set. Measure 2,048 tokens, the longest
reviewed full sequence, and the longest assistant target, up to 6,144 total
tokens. Long targets can add full-vocabulary logits even with target-only
projection. Run through the first optimizer update, then measure stable peak
allocated and reserved memory and actual total/assistant tokens per second.
Log optimizer state placement, step latency, context lengths and validation
overhead. Reserve at least 10% device headroom before scaling. Keep assistant
loss through EOS 248046 and refuse truncation. The single-step feasibility
measurements must precede a full training budget estimate.

### Bounded BF16 H100 compatibility probe

From the repository root in an isolated Python environment, install the local
CLI and tokenizer dependencies. This preflight downloads only the four public
control files. [Hugging Face CLI](https://huggingface.co/docs/huggingface_hub/en/package_reference/cli)

```powershell
python -m pip install modal transformers==5.17.0 jinja2
hf download Qwen/Qwen3.5-9B config.json chat_template.jinja tokenizer.json tokenizer_config.json --revision c202236235762e1c871ad0ccb60c8ee5ba337b9a --local-dir tmp/qwen35-9b-tokenizer
python experiments/model-training/check_qwen35_9b.py tmp/qwen35-9b-tokenizer
```

Use an authorized Modal workspace with H100 quota and access to the public
Hugging Face weights. Run once in the foreground after GPU approval. Use
`modal setup` if the CLI has no configured workspace. [Modal CLI setup](https://modal.com/docs/guide/getting-started)

```powershell
modal run experiments/model-training/modal_qwen35_9b_smoke.py::main --approve-gpu --context-tokens 2048
```

The probe uses native BF16, public weights and synthetic text. It checks finite
loss and finite, nonzero LoRA gradients with the base frozen. It then exports a
temporary synthetic LoRA, verifies its base revision and file hashes, reloads
it under a fresh adapter name, and compares active, disabled and reloaded
logits. The temporary adapter is deleted and the probe takes no optimizer step.
Success reports `adapter_roundtrip: passed`, measurable adapter activation,
five tokenizer probes and peak allocated, reserved and total GPU memory.
Use measured headroom and the actual longest sequence before authorizing a
wider run. Verify production serving and bilingual answers separately.

The function has one attempt and a 600-second execution timeout. At
0.001192 USD per H100 GPU-second, 600 seconds of GPU compute costs about 0.72 USD.
Startup, idle, CPU, memory and any build or transfer charges can add to the
bill. [Modal pricing](https://modal.com/pricing) · [Function timeouts](https://modal.com/docs/guide/timeouts)

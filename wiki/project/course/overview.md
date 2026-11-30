# CSE-481 course acceptance

The integrated brief, lecture material and the later local-model requirements
reported by the team define this profile. See the [source register](../scope.md#course-reference-alignment)
and the [§36 deliverable review](brief-review.md).

## Delivery and demo checklist

The prepared packet contains source, setup instructions, the 30-stock cohort and
sector map, feature dictionary, research reports, backtests, harness comparison,
technical report, slides and a narrated demo.
[Packet reproduction](../../../experiments/acceptance/forms.md#offline-classroom-presentation)

- [ ] Verify the packet and retained evidence on the presentation computer. Confirm
  the accepted submission format, portal receipt and classroom attendance.
- [ ] Run the pinned Qwen adapter locally or through the configured remote GPU from
  the presentation computer. Record the serving profile and adapter identity.
  Use fresh instruments, dates and wording. Capture true MCP calls and
  arguments, evidence and exclusions, checked explanations, repeat-run agreement
  and explicit advice/future-data refusals. [Local setup](desktop-acceptance.md#owner-setup-for-live-routing) ·
  [Remote setup](../../../experiments/serving/README.md) ·
  [Routing evaluation](../../domains/harness/model-training-and-evaluation.md#production-routing-evaluation)
- [ ] Demonstrate stage and risk gates on the same fresh workflow. Include supporting
  and opposing evidence, a verified backtest ledger where data permit, an authenticated
  human disposition and replay from a restored workspace.
  [MCP workflow](../../domains/harness/mcp-tools.md#course-mcp-and-state-machine-coverage) ·
  [Decision review and replay](../../domains/harness/harness-comparison.md)
- [ ] Confirm course-specific source approval and AI-assistance rules, including
  permission to use the Fed commentary, attribution and any retained prompts or individual
  code explanation. [Open decisions](../open-questions.md#course-mvp)

## Research acceptance

The frozen [30-stock cohort](cohort-and-index.md) and [five question contracts](question-contracts.md)
define the September 10, 2026 rehearsal. The first four studies are mandatory. EREGL
exercises macro evidence and safety. The [retained deterministic rehearsal](deterministic-acceptance.md)
and [desktop rehearsal](desktop-acceptance.md) document observed results.

| Study | What to verify on a fresh case |
| --- | --- |
| Sector catch-up | Freeze peers and threshold. Show 5/10/20-session denominators, full closure and relative returns. Require eligible sector, issuer and macro evidence for candidate labels. |
| Weekday | Predeclare the pattern family and costs. Compare research and chronological out-of-sample results against the unconditional comparator. Report small samples and multiple-testing risk. |
| Technical reversal | Report indicator warm-up, confirmation, missing volume, failures and incomplete forward windows. Distinguish within-window and endpoint returns. |
| Quarterly fundamentals | Check standalone-quarter and trailing definitions, publication and revision clocks, benchmark alignment and price basis. Report exclusions for the 1/5/20-session windows. |
| EREGL and USD/TRY | Retrieve dated macro evidence, report aligned pairs and exclusions, and refuse unsupported buy advice or target prices. |

All four retained strict study reports replayed with measurements withheld.

### Model trace and submission manifest

Use a restored private workspace and the [operator question binding](../../domains/harness/mcp-tools.md#local-model-directed-event-studies)
for each fresh scenario with the selected [study model](../../domains/harness/runtime.md#study-model-selection).
Keep the five verified routing receipt IDs and run an additional unseen question.
The exporter reads the retained receipt and checks its prompt, response, MCP output, evidence and
interpretation artifacts. New receipts record UTC phase boundaries and the actual
generation settings. The current greedy workers have no configured inference seed,
so it is recorded as JSON null. Older traces can be exported for inspection, with
`complete: false` when timing or execution fields were never recorded.

From the repository root, using the installed core and a private staging directory:

```sh
python experiments/acceptance/export_trace.py WORKSPACE ROUTING_RUN_UUID STAGE/sector.json
python experiments/acceptance/submission_manifest.py rag-inventory SOURCE_RECORDS.json STAGE/rag.json
python experiments/acceptance/submission_manifest.py build WORKSPACE STAGE/spec.json
```

`SOURCE_RECORDS.json` is a list of objects with `file` (relative to staging), `url`,
`publisher`, `retrieved_at`, `published_at` and `revision`. Use timezone-aware
timestamps. Unknown publication or revision is null. Include the actual knowledge
documents used and approved for the hand-in.

The private `spec.json` contains:

| Key | Required value |
| --- | --- |
| `source` | Relative path to the source ZIP containing the Python core, desktop router and project manifest |
| `training` | Relative paths under `train`, `validation`, `run_config` and `hyperparameters`. Supply retained supervision JSONL, Kaggle `training.json`, and actual recipe JSON with seed, rank, alpha, learning rate, optimizer, epochs and quantization. |
| `base_model` | Training `model_id`, pinned `revision` and revision-specific `source_url` |
| `adapter` | Relative paths under `weights`, `config`, `inference_weights` and `inference_config`. Stage the original PEFT files and the selected inference files. For remote bf16, both pairs identify the served PEFT files. |
| `rag_inventory` | The inventory emitted above |
| `traces` | One exported trace path each under `sector`, `weekday`, `reversal`, `filing` and `safety` |

The builder rechecks each trace against the workspace, requires one pinned model
across all traces and matches it to the staged adapter and the pinned inference
profile for the trace's platform. The
[Apple Silicon serving profile](../../domains/harness/model-training-and-evaluation.md#apple-silicon-serving-profile)
defines the Mac base and adapter pairing. For remote traces, set `HARNS_MODEL_NAME`,
`HARNS_MODEL_ADAPTER_SHA256` and `HARNS_MODEL_ADAPTER_CONFIG_SHA256` to the profile
used for the run; the builder checks both staged PEFT pairs against these pins and
needs only the public identity variables. The builder requires five distinct,
complete, verified scenario traces and writes `submission.json` without overwriting
an existing file. Missing or mismatched inputs stop the build. This tool is separate
from the previous PDF and classroom ZIP builder. Keep any failed traces for the
evaluation report. A valid manifest remains
pending until the trained model produces five qualifying runs.

The five trace categories are the HARNS delivery gate. The main course brief
specifies four mandatory research studies and separately requires macro/context,
backtesting, and harness evidence. A successful manifest records the five
checked model-guided runs. Review the distinct research deliverables against
the brief as well.

For an approved checkpoint update, retain the original training configuration,
validation report and adapter bytes, convert from that exact PEFT artifact,
and record both file/config digest pairs. Review a dedicated pin change in
`windows_study_runtime.py` and `local_runtime.py`, with the previous approved
profiles registered for replay. Run all five traces on the approved runtime and
rebuild the manifest. The training record may carry `steps` or `updates`. If it
has both, they must agree. New records with supervision digests must match the
staged training and validation files byte for byte.
The [source readiness record](data-readiness.md#strict-acceptance-status) owns the
specific gates. Use the [descriptive results](delivery-report.md#four-scenario-reports)
with their documented assumptions and exclusions.

## Experiment evidence

| Comparison | Existing evidence | Acceptance boundary |
| --- | --- | --- |
| Financial Strategy A–E | Frozen TUPRS ledgers share one period, benchmark and cost basis. B–E made identical trades. [Results](delivery-report.md#same-window-ae-backtest) | Exercise parameterized A–D on an unseen eligible window. Generalized E requires verified approved contextual evidence. [Strategy contract](../../domains/research/evaluation/course-strategy-comparison.md#parameterized-price-arms) |
| Harness A–E | One matched EREGL case exercises tools, ordered state, evidence gates and replayed review. [Results](../../domains/harness/harness-comparison.md) | Run matched unseen cases. Record incorrect values and calls, unsupported claims, rule violations, evidence coverage, repeatability, ledger correctness, call counts and latency. |
| Base vs course-pilot | On the synthetic `read_study` benchmark, the CUDA base passed 16/85 cases and course-pilot passed 56/85. [Pilot results](../../domains/harness/model-training-and-evaluation.md#measured-pilot) | These scores apply only to the synthetic contract. |
| Production MCP routing | Course-pilot passed 1/5 public and 1/5 fresh private categories (safety in both). The experimental routing adapter passed 0/5 public and 2/5 private (filing and safety). The private filing used TUPRS evidence shared with training. [Routing results](../../domains/harness/model-training-and-evaluation.md#production-routing-evaluation) | Course-pilot remains the submission checkpoint. Verify the fresh scenarios with the selected runtime from the presentation computer. |

## Supporting material

[Data readiness](data-readiness.md) · [Macro and contextual evidence](macro-context-report.md) ·
[Technical report](delivery-report.md) · [Classroom script](classroom-notes.md)

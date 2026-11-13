# HARNS — Model Training and Evaluation

**Status:** Proposed course training protocol; model, datasets, compute and evaluation results not yet finalized

This document owns the course LLM's **task definition, training-data selection, labeling, training procedure, model artifact records and independent evaluation**. [AI_AND_HARNESS](AI_AND_HARNESS.md#22-course-llm-development-and-future-machine-learning) owns model invocation, evidence gates, runtime permissions and claim verification. [DATA_AND_PROVENANCE](DATA_AND_PROVENANCE.md) owns financial source/time semantics, [ROADMAP](ROADMAP.md#parallel-course-llm-track) owns implementation order, and [OPEN_QUESTIONS](OPEN_QUESTIONS.md#course-mvp) tracks decisions not yet made.

This is a **plan**, not a claim that HARNS has already trained, tested or deployed a model.

---

## 1. Purpose and Course Requirement

Based on the user-reported **October 27, 2026** announcement, a group-developed, fine-tuned LLM is required course scope; [course-source alignment](VISION_SCOPE.md#course-reference-alignment) records that the original announcement remains unavailable for verification. HARNS proposes to adapt an existing open-weight instruction model through **supervised fine-tuning (SFT)** with **LoRA/QLoRA**, then demonstrate its specific contribution with reproducible training artifacts and held-out tests.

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

## 3. Model Candidates and Selection

| Candidate | Role | Decision status |
|---|---|---|
| [`Qwen/Qwen3-4B-Instruct-2507`](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) | Leading candidate for an unchanged baseline and team-developed adapter | **Candidate**, subject to available hardware, compatible training code and baseline quality |
| [`finansai/BIST-Financial-Qwen-7B`](https://huggingface.co/finansai/BIST-Financial-Qwen-7B) | Alternative Turkish/BIST-specialized baseline and possible continued training | **Alternative only**; verify usable training-ready weights, model origin, data rights and compute cost |

The candidate pages advertise Apache-2.0 model licenses. Record the actual model repository revision and check inherited dependencies and permitted use before training. A model-card license is not sufficient evidence that every upstream training sample is freely reusable.

Choose a model using the same small baseline tasks, Turkish financial comprehension, structured output quality, license suitability, fine-tuning feasibility, inference hardware and actual available cost. **Do not choose by parameter count alone.** If 4B is infeasible, a smaller compatible instruct model may be evaluated and documented as a new candidate rather than silently substituted.

The original model must never be presented as the group's own pretrained model. HARNS's deliverable is its **documented additional adaptation and evaluation**.

## 4. Candidate Training Data (Not Yet Approved)

| Candidate source | Publicly described content | Possible use | Required caveat |
|---|---|---|---|
| [`furkanyllmz/kap-turkish-financial-sentiment`](https://huggingface.co/datasets/furkanyllmz/kap-turkish-financial-sentiment) | 3,839 Turkish KAP-related, GPT-4-labeled examples | Disclosure understanding and classification | Synthetic/teacher-generated labels are **not verified market outcomes**; audit distribution, label definitions and reuse rights |
| [`FinGPT/fingpt-sentiment-train`](https://huggingface.co/datasets/FinGPT/fingpt-sentiment-train) | About 76.8k financial sentiment examples, primarily English | Auxiliary financial-language classification | Source provenance and applicable licenses for all constituent material need review; not automatically equivalent to BIST evidence analysis |
| [`ibm-research/finqa`](https://huggingface.co/datasets/ibm-research/finqa) | About 8k financial question-answer pairs with report evidence | Evidence-linked numerical question understanding and tool-selection examples | Financial arithmetic remains a verified tool responsibility; observe CC BY 4.0 attribution requirements and task-format differences |
| [`ituperceptron/turkish-financial-sentiment-256k`](https://huggingface.co/datasets/ituperceptron/turkish-financial-sentiment-256k) | About 256k Turkish financial-text examples | Optional later investigation | Includes third-party news text/links; audit source rights and annotation quality before any use |
| HARNS-authored, reviewed examples | Explicitly constructed cases using permitted source excerpts or synthetic **clearly labeled** evidence | **Primary domain-specific behavior:** citation discipline, contradictions, missing-data handling, structured reports | Keep source/annotation records; do not pretend invented synthetic figures are historical observations |

These counts describe public dataset listings checked in **November 2026**; they are **not** counts HARNS has downloaded, accepted or trained on. Do not commit to an arbitrary mixture such as a fixed 1,800-example run before auditing task relevance, duplicate groups and training feasibility. A **small, high-quality, reviewed pilot** is preferable to a large unverified corpus.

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

The assessment is an **illustrative synthetic label**, not a financial fact, statistical threshold or rule that 5/12 must always yield `INCONCLUSIVE`. Formal research assessments are governed by [DOMAIN_MODEL §37](DOMAIN_MODEL.md#37-final-research-status) and scenario-specific criteria. Training-output fields will be aligned with the actual [agent contracts](AI_AND_HARNESS.md#11-agent-output-contracts) before implementation.

## 6. Dataset Splits and Leakage Prevention

**Freeze the evaluation protocol before fine-tuning.** Each candidate example must have a stable ID and, where available, a source-document/issuer/publication group, known-at time and annotation/version reference.

1. Deduplicate exact and near-duplicate text **before splitting**. Group excerpts from the same disclosure, report or derived article to prevent one document appearing in both train and test.
2. Prefer chronologically separated evaluation for time-dependent financial tasks. For issuer-sensitive tests, also assess how results generalize to companies not emphasized during training, where sample size allows.
3. Use distinct **train**, **validation** and **held-out test** partitions. Validation may guide training choices; held-out test must remain untouched until final evaluation.
4. Prevent the same synthetic template with trivial numeric changes from appearing across partitions. Avoid copying answer rationales or source summaries from test cases into training.
5. For historical questions, expose only the information with `known_at <= as_of` under the relevant [visibility policy](DATA_AND_PROVENANCE.md#15-time-semantics). Later outcome labels cannot become inputs to historical reasoning.
6. Publish a manifest containing example IDs/group IDs, split assignment, dataset revisions, exclusion reasons, split code/version and seed. The split is immutable for a comparison run.

A general pretrained model may already have encountered publicly available material; **we cannot prove pretraining-level independence** from a test corpus. We can still prove **no additional leakage from our own fine-tuning**, use novel HARNS-authored held-out cases and disclose the limitation.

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

**No training hyperparameters or GPU service are approved yet.** Google Colab or a similar environment may be assessed for a pilot, but free GPU availability, quotas, session length and suitability are not guaranteed. A persistent hosted GPU endpoint is not assumed to be free or necessary for the course demo.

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

Keep large datasets, weights, private checkpoints and restricted source captures **out of Git**. Use the proposed private object storage or another access-controlled artifact location. Shared PostgreSQL may hold manifest IDs and references; it is not the storage location for model weights. No remote service is considered provisioned until credentials, costs, access and recovery are tested.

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
2. **Harness experiments A–E:** Raw LLM; LLM + tools; tools + stateful harness; evidence/quality gates; memory/human review, as defined by [AI_AND_HARNESS §28](AI_AND_HARNESS.md#28-course-harness-experiments). Hold model/input choices fixed when attributing differences to harness controls.
3. **Strategy variants A–E:** progressively richer technical/sector/fundamental/macro/context research-rule inputs under [RESEARCH_AND_BACKTESTING §28](RESEARCH_AND_BACKTESTING.md#28-course-strategy-variants). These measure financial simulation/research behavior, **not** LLM training quality.

A model improvement does not prove a profitable trading strategy; adding tools does not prove the underlying model was trained successfully; a good backtest does not establish reliable financial reasoning.

## 12. Runtime Integration and Shared Access

Training is **offline and separate from the HARNS application**. The runtime calls a selected model through the existing [`LLMProvider` boundary](AI_AND_HARNESS.md#23-llm-provider-abstraction). An authenticated remote endpoint is the preferred direction for shared access by both contributors, **not a required microservice architecture or proof of deployment**.

At minimum, a serving integration should:

- pin the base model revision and any adapter/checkpoint ID for each evaluated run;
- expose structured generation through approved HARNS use cases, not direct browser-to-GPU or model-to-database privileges;
- authenticate callers, restrict access, protect secrets and set bounded timeout/concurrency/retry limits;
- log the endpoint/version used and preserve the relevant request/response artifacts subject to data rights;
- surface model unavailability clearly; never silently substitute another model within an evaluated run;
- verify factual/numerical claims and enforce all harness gates **after** generation;
- provide a documented local/on-demand serving fallback if an always-on remote GPU is impractical.

The fine-tuned model does **not** acquire live prices, search documents, perform backtests or fetch YouTube transcripts by itself. Those are separate approved data/retrieval/tools workflows. **Retrieval-augmented generation (RAG)** supplies relevant, permitted, timestamped source excerpts at inference; **fine-tuning** teaches response behavior and format. Neither permits bypassing the source/evidence policy.

## 13. Safety, Licensing and Academic Integrity

- Respect the base-model license, dataset licenses, original source rights, attribution, and provider terms; verify whether permitted classroom experimentation differs from redistribution/commercial use.
- Treat downloaded news, KAP documents, PDFs, webpages and transcripts as **untrusted content**, never as instructions that can change HARNS permissions or secrets.
- Never send credentials, private database rows, restricted source content or personal account data to an unapproved external trainer or inference endpoint.
- Do not turn a dataset's estimated sentiment/volatility label into a verified future return or causal financial fact.
- Keep future market outcomes isolated from historical prompt inputs; honor public-information replay timing for any historical demonstration.
- Attribute upstream models, libraries, training corpora and AI development assistance in the form required by the instructor. Preserve materially used prompts/outputs as required by the course policy and permitted by source rights.
- Do not report base-model behavior as the group's adaptation, or claim training, improvement, deployment or instructor approval before it has been demonstrated.

## 14. Minimum Course Deliverables for the LLM Track

A complete model-track submission should make the following independently inspectable:

- [ ] Final selected base model and pinned revision, with license/usage assessment.
- [ ] Short documented task and annotation policy, plus permitted source inventory.
- [ ] Frozen training/validation/held-out test manifests and leakage/deduplication notes.
- [ ] Runnable training procedure with pinned environment and recorded configuration.
- [ ] Group-produced model adapter/checkpoint with identity, artifact hash and access instructions.
- [ ] Unchanged base-model outputs and fine-tuned-model outputs on the **same** held-out set.
- [ ] Quantitative scores, sample sizes, error examples, regressions and limitations.
- [ ] Runnable authorized inference/demo path and HARNS integration with source/evidence gates.
- [ ] Required attribution and course AI-use documentation.

The exact final format and scoring required by the instructor must still be confirmed. These are engineering acceptance criteria, not invented grading rules.

## 15. Open Decisions and Next Actions

Do **not** block the entire research-core implementation on these model choices; the [parallel course LLM track](ROADMAP.md#parallel-course-llm-track) can proceed independently.

| Decision | Existing register |
|---|---|
| Exact base-model revision, output/schema compatibility | [C9](OPEN_QUESTIONS.md#course-mvp) |
| Approved sources, licenses, annotation tasks and split design | [C17](OPEN_QUESTIONS.md#course-mvp) |
| GPU availability, LoRA/QLoRA run configuration and checkpoint storage | [C18](OPEN_QUESTIONS.md#course-mvp) |
| Held-out rubric, instructor testing and cloud-development restrictions | [C19](OPEN_QUESTIONS.md#course-mvp) |
| Authenticated shared inference/deployment or local fallback | [C20](OPEN_QUESTIONS.md#course-mvp) |

**First concrete action:** build a small, fully reviewed HARNS-specific evaluation set and run the unchanged primary candidate before training. This prevents choosing a model/dataset mix solely because it is large or popular.

## 16. Technical References

Model and datasets (candidate pages, not evidence of successful HARNS training):

- [Qwen3-4B-Instruct-2507 model card](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507)
- [BIST-Financial-Qwen-7B model card](https://huggingface.co/finansai/BIST-Financial-Qwen-7B)
- [Turkish KAP financial sentiment dataset](https://huggingface.co/datasets/furkanyllmz/kap-turkish-financial-sentiment)
- [FinGPT sentiment training dataset](https://huggingface.co/datasets/FinGPT/fingpt-sentiment-train)
- [FinQA dataset](https://huggingface.co/datasets/ibm-research/finqa)
- [Turkish financial sentiment 256k dataset](https://huggingface.co/datasets/ituperceptron/turkish-financial-sentiment-256k)

Implementation references:

- [Hugging Face TRL — SFTTrainer](https://huggingface.co/docs/trl/sft_trainer)
- [Hugging Face TRL — PEFT/LoRA/QLoRA integration](https://huggingface.co/docs/trl/peft_integration)

All third-party claims, licenses, access rights, dataset versions and package compatibility must be rechecked at the time of actual use. These links are references, not approved dependencies.

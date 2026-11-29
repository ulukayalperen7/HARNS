# Controlled tool execution

`application.workflows` enforces a fixed, trusted application plan in one process.
Each uniquely named/versioned step pins a bounded JSON parameter object. Only the next
registered handler can execute; source text and external callers cannot register tools or
change the plan. Matching completed requests return retained receipts without repeating
the handler. A blocked/inconclusive gate stops dependent execution; exceptions produce a
sanitized FAILED receipt and preserve earlier outputs. Cancellation stops new work.

Parameters are limited to 64 KiB, outputs to 256 KiB and plans to 32 steps. Receipts retain tool and
version, parameter digest, output artifact and gate/reason. Artifacts must match their
declared size/digest; reentrant execution is rejected. This is a single-threaded control
primitive with deterministic immutable transcripts, not a concurrent/resumable session.
The handler registry is trusted Python application composition, not a client permission
or arbitrary-code endpoint. Handlers own financial/temporal gate semantics: passing an
integrity check does not certify financial truth.

## Context admission audit

```shell
uv run --locked harns audit-context \
  --selection-ref /private/references/selection.ref.json \
  --artifacts /private/references/context-artifacts
```

The reference file is a JSON object containing only key,digest,size for an existing
[context selection](../market-data/context-ingestion.md#read-only-reproduction-and-observed-selection).
The command performs two fixed tools:

1. `reproduce_context_selection` verifies the exact retained selection/source chain.
2. `check_context_admission` records unfulfilled approval, historical-vintage and
   harness-commitment/corroboration requirements; an empty selection is also blocked.

All supported imported sources retain unverified approval and historical eligibility;
this adapter therefore returns BLOCKED or FAILED, never approved evidence. It archives
counts/refs/diagnostics without copying claim text. Exit1 means blocked,2 means technical
failure or invalid input. An integrity failure skips the admission tool. No source is
automatically approved. No model, network or database call occurs.

`load_context_admission` recomputes the fixed tools against read-only artifacts and
compares the complete transcript reference. A failure transcript certifies no source
contents. Successful reproduction certifies consistency, not truth or source authenticity.

The context audit returns an admission decision. [Study evidence](ai-policy.md#12-evidence-model)
has a separate commitment and verification path.

## Durable lifecycle foundation

`application.lifecycle` journals trusted stage transitions separately from the in-process
tool controller. A run pins configuration, named policy and transition-rules version 1;
unsupported rule versions cannot be silently replayed. [The SQLite lifecycle repository](../../../src/harns/storage/sqlite_lifecycle.py) atomically
appends the event and updates the header with a short SQLite write transaction and revision checks.
Creation/transition attempt IDs share one lifecycle namespace; snapshot/calculation attempts
remain separate. Same-request event retries return their original event after later progress.
A matching creation retry returns the current progressed header without resetting it.

Stage order is fixed. Policy omissions and quality-blocked dependencies use exact explicit
skip reasons. A block skips dependent analysis/history/AI/claims even when normally required.
Risk review can discover a later data block while preserving completed measurements and
events. Recorded assessment cannot be upgraded after a block. A recipe can finish at `HUMAN_REVIEW_PENDING`. The separate
[review service](ai-policy.md#19-human-review) can close an eligible study using
the latest verified review and device-owner authentication. Failed and cancelled
runs retain their artifacts.

```sh
harns harness-history --run-id HARNESS_RUN_UUID --artifacts EXISTING_PRIVATE_DIRECTORY
```

Inspection verifies configuration/stage artifact sizes and hashes and reproduces the
versioned transition chain against a coherent repeatable-read, read-only database snapshot.
Configuration is bounded to 64 KiB of JSON, stage artifacts to 16 MiB. An absent artifact directory is
rejected. No tools, model, recomputation, migration or lifecycle mutation are invoked.

Actor fields are audit attribution from trusted application composition, not authenticated
external permissions. No lifecycle mutation API is exposed through CLI or MCP. Journal
integrity does not establish financial truth, evidence approval or exactly-once tool effects.
[Runtime boundaries](runtime.md) describe the application and its external callers.

## Registered scenario reviews

[Controlled scenario recipes](scenario-recipes.md) bind five retained-study kinds to
fixed source-reproduction, quality, admission and conservative-risk tools. The recipe
owns lifecycle commands and derived operation IDs; callers provide only a source-bound
request. Successful inspection also verifies that the journal matches its tool receipts.
Blocked sources route to diagnostics. Candidate references are not committed evidence;
model execution, human closure and MCP are not exposed by these commands.

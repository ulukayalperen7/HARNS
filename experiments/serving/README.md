# Serve the HARNS study adapter on CUDA

Use a Linux CUDA host with native bf16 support (NVIDIA Ampere or newer) and a
driver compatible with the [vLLM wheel](https://docs.vllm.ai/en/v0.31.0/getting_started/installation/gpu/).
Start with one 24 GB GPU such as an L4 or A10. The pinned checkpoint download is
about 9.3 GB, including the vision weights. GPU memory also covers the attention
cache, recurrent state, LoRA and execution buffers. The recipe runs text-only,
one sequence at a time, with a 24,576-token context and eager execution. 24 GB is
a provisioning estimate. Confirm startup and representative prompt latency on the
chosen GPU. A T4 lacks native bf16 support.

In an isolated Python environment on the GPU host, from the checkout root:

```sh
python -m pip install 'vllm==0.31.0' 'transformers==5.17.0'
export HARNS_MODEL_NAME=harns-course-pilot
export HARNS_MODEL_ADAPTER_SHA256='<sha256 of adapter_model.safetensors>'
export HARNS_MODEL_ADAPTER_CONFIG_SHA256='<sha256 of adapter_config.json>'
export HARNS_ADAPTER_REVISION='<40-character Hugging Face adapter commit SHA>'
# Inject VLLM_API_KEY via the host's secret store. Inject HF_TOKEN if the repo requires it.
python experiments/serving/serve.py --adapter-revision "$HARNS_ADAPTER_REVISION"
```

Obtain the revision and both SHA-256 values from the approved PEFT checkpoint
release. The launcher downloads only the two adapter files from
`efekurucay/HARNS-Qwen3.5-4B-LoRA` at the supplied commit, checks the staged copies,
and derives the smallest supported vLLM rank capacity from the PEFT config.
It serves the adapter as `HARNS_MODEL_NAME` on
`Qwen/Qwen3.5-4B@851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a` in bf16, including
the tokenizer and chat template from that revision. Runtime adapter loading and
request logging are disabled. Select the adapter alias in chat completions.

The pinned vLLM release lists Qwen3.5 text LoRA support and implements the hybrid
Gated DeltaNet and full-attention layers. Its dependency range includes
Transformers 5.17.0, which implements the same Qwen3.5 architecture.
[vLLM model support](https://docs.vllm.ai/en/v0.31.0/models/supported_models/) ·
[vLLM dependencies](https://github.com/vllm-project/vllm/blob/v0.31.0/requirements/common.txt) ·
[Transformers model source](https://github.com/huggingface/transformers/blob/v5.17.0/src/transformers/models/qwen3_5/modeling_qwen3_5.py)

The default listener is `127.0.0.1:8000`. In a notebook use the same shell
command with a TLS tunnel to the listener. On a container host, use
`--host 0.0.0.0` if its private ingress requires it, and publish the API through
authenticated TLS ingress. Keep the backend port private. The HARNS client uses
the same token as `VLLM_API_KEY`. Check that a chat completion served with the
adapter alias reports that alias in its response before running the frozen test cases.

## NF4 on a T4 (training numerics)

The adapters are trained with NF4 QLoRA on a T4. [`modal_nf4.py`](modal_nf4.py)
serves the same pinned base with the same `BitsAndBytesConfig` (NF4, double
quantization, float16 compute) and SDPA attention, and loads the course-pilot,
`v3a` and `v3b` PEFT adapters at pinned Hugging Face commits after checking each
weight file's SHA-256. It exposes `/v1/models` and `/v1/chat/completions` with
greedy decoding, thinking disabled, and a bearer token read from the Modal secret
`harns-serve-key`. The image bakes in the base and adapters, so a cold start only
loads weights onto the GPU.

```sh
modal secret create harns-serve-key HARNS_KEY='<token>'
modal deploy experiments/serving/modal_nf4.py
```

On the HARNS host, set `HARNS_MODEL_RUNTIME=remote_openai_transformers_nf4`, the
deployed URL with `/v1`, the token, the adapter alias and its two PEFT digests.
Stop the app with `modal app stop harns-serve` after the run.

[HARNS client configuration and trace contract](../../wiki/domains/harness/runtime.md#study-model-selection)

## Explicit BF16 candidate profiles

The default launch arguments retain the reference base and revision. A separately
validated candidate can pass its exact `--base` and `--base-revision`, its
own alias, and `--adapter-dir` for a locally staged PEFT checkpoint.
The launcher verifies both adapter files and checks the declared base in its
configuration. Select a context bound with `--max-model-len` after measuring
startup and representative requests. No adapter repository upload is needed
for the local adapter option.

For the matching private HARNS client configuration, set
`HARNS_MODEL_BASE_ID`, `HARNS_MODEL_BASE_REVISION` and
`HARNS_MODEL_ADAPTER_REPO` together. The adapter repository field is a
provenance identifier, including a private namespace/name for a locally
staged adapter. The configured weight and configuration digests identify the
artifact pair. An endpoint alias is a consistency check. Validate actual GPU
memory, generation EOS, tool JSON and end-to-end evidence with a bounded real
run before promoting a candidate.

## Unchanged base research

`serve.py --base-only --base REPO --base-revision SHA` serves the pinned model
and tokenizer in BF16. The request uses the base model ID. Set the remote
client variant to `HARNS_MODEL_VARIANT=base`, set `HARNS_MODEL_NAME` and
`HARNS_MODEL_BASE_ID` to REPO, and set `HARNS_MODEL_BASE_REVISION` to SHA.
Set `HARNS_MODEL_MAX_LEN` to the launcher's context limit if it differs from
24,576. Base-only profiles reject all adapter settings. Saved traces record
the base and tokenizer revisions, precision, context limit, and any reported
prompt and completion tokens. The endpoint model ID is a consistency check.
The trusted launcher supplies revision and precision provenance.

For the pinned 9B baseline, use `modal_base_baseline.py` after offline manifest
validation and GPU approval. It runs one ephemeral H100, downloads public
weights remotely, and opens a temporary TLS tunnel with a per-run bearer
token generated in the container. The local evaluation process keeps workspaces
and receipts on the host and sends only normal production inference requests.
Use frozen working copies and `routing.py --preflight --desktop --repeat 1`
before invoking Modal. Keep the model usage, answer replay, and evidence-block
counters separate from semantic accuracy.

In the pinned vLLM BF16 baseline, one H100 process served one sequence with an
8,192-token context and eager execution. The engine reported 16.8 GiB for weights,
17.08 GiB for weights plus non-PyTorch memory, 0.88 GiB peak profile activations,
zero CUDA graph memory, and 54.9 GiB of KV cache. Its target utilization was 0.92.
Hybrid Qwen3.5 cache sizing includes aligned recurrent-state pages and attention
KV. The log reported 1,268,270 cache tokens despite the one-sequence limit.
Sampled device memory peaked at 74,561 MiB. The KV cache allocation accounts
for most of the difference from the earlier training-path allocator measurement.
The run did not establish that memory was growing between requests.

A separate low-memory serving trial can start at 0.60 GPU memory utilization.
Keep the 8,192-token limit, BF16, eager mode and one sequence. Check that startup
allocates capacity for a full context, then compare peak memory, latency and
exact request/response behavior on the same cases. Leave the existing serving
configuration in place until this is measured. [vLLM cache options](https://docs.vllm.ai/en/v0.31.0/cli/serve/)

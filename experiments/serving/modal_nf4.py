"""Serve the HARNS study adapters on a Modal T4 with the NF4 numerics used in training.

Deploy: `modal secret create harns-serve-key HARNS_KEY=<token>` then
`modal deploy experiments/serving/modal_nf4.py`. Select an adapter by its alias
in the chat completion `model` field. Set HARNS_MODEL_RUNTIME to
`remote_openai_transformers_nf4` on the HARNS host.
"""

import modal

BASE, REVISION = "Qwen/Qwen3.5-4B", "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a"
REPO = "efekurucay/HARNS-Qwen3.5-4B-LoRA"
ADAPTERS = {
    "course-pilot": (
        "f9e08930e45d949da685aa1d0283d23f538b4b1b",
        "b8535453a9028d161ab8c32f7e24358fd2e00bfe4c8d532f89f47df215b3d36e",
    ),
    "v3a": (
        "6deba92c63bfac4752984fdc09ed90bedb72dd48",
        "4caee98a96d9945c905e65428b7ec21d8f4afaee7cfcfacdf143837934f4c897",
    ),
    "v3b": (
        "d2f731068f62825aaed58aa4efd05078fa510acb",
        "40952abb07f3d7d6392f93c0584c9c9d863d3c39c2491b46492420a4ee7bbb9d",
    ),
}


def fetch():
    import hashlib

    from huggingface_hub import hf_hub_download, snapshot_download

    snapshot_download(BASE, revision=REVISION, local_dir="/models/base")
    for name, (rev, digest) in ADAPTERS.items():
        for f in ("adapter_config.json", "adapter_model.safetensors"):
            hf_hub_download(REPO, f, revision=rev, local_dir=f"/models/{name}")
        with open(f"/models/{name}/adapter_model.safetensors", "rb") as stream:
            data = stream.read()
        assert hashlib.sha256(data).hexdigest() == digest, name


image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install(
        "torch==2.11.0",
        "transformers==5.5.4",
        "peft==0.19.1",
        "bitsandbytes==0.49.2",
        "accelerate==1.15.0",
        "fastapi[standard]",
        "huggingface_hub",
    )
    .run_function(fetch)
)
app = modal.App("harns-serve", image=image)


@app.cls(
    gpu="T4",
    secrets=[modal.Secret.from_name("harns-serve-key")],
    scaledown_window=1800,
    timeout=3600,
)
@modal.concurrent(max_inputs=1)
class Server:
    @modal.enter()
    def load(self):
        import torch
        from peft import PeftModel
        from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

        self.tok = AutoTokenizer.from_pretrained("/models/base")
        base = AutoModelForCausalLM.from_pretrained(
            "/models/base",
            device_map={"": 0},
            dtype=torch.float16,
            attn_implementation="sdpa",
            quantization_config=BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_use_double_quant=True,
                bnb_4bit_compute_dtype=torch.float16,
            ),
        )
        model = None
        for name in ADAPTERS:
            if model is None:
                model = PeftModel.from_pretrained(base, f"/models/{name}", adapter_name=name)
            else:
                model.load_adapter(f"/models/{name}", adapter_name=name)
        self.model = model.eval()

    @modal.asgi_app()
    def web(self):
        import os

        import torch
        from fastapi import FastAPI, HTTPException, Request

        api = FastAPI()
        key = os.environ["HARNS_KEY"]

        def auth(request):
            if request.headers.get("authorization") != f"Bearer {key}":
                raise HTTPException(401)

        @api.get("/v1/models")
        def models(request: Request):
            auth(request)
            return {
                "object": "list",
                "data": [
                    {"id": n, "object": "model", "adapter_sha256": d}
                    for n, (_, d) in ADAPTERS.items()
                ],
            }

        @api.post("/v1/chat/completions")
        async def chat(request: Request):
            auth(request)
            body = await request.json()
            name = body.get("model")
            if name not in ADAPTERS:
                raise HTTPException(400, f"unknown model {name}")
            kwargs = {"enable_thinking": False} | (body.get("chat_template_kwargs") or {})
            prompt = self.tok.apply_chat_template(
                body["messages"], add_generation_prompt=True, tokenize=False, **kwargs
            )
            ids = self.tok(prompt, return_tensors="pt", add_special_tokens=False).input_ids.to(0)
            with torch.inference_mode():
                self.model.set_adapter(name)
                limit = int(body.get("max_tokens", 1024))
                out = self.model.generate(
                    ids, max_new_tokens=limit, do_sample=False, pad_token_id=self.tok.eos_token_id
                )
            new = out[0, ids.shape[1] :]
            end = {self.tok.eos_token_id, self.tok.convert_tokens_to_ids("<|im_end|>")}
            return {
                "id": "harns",
                "object": "chat.completion",
                "model": name,
                "choices": [
                    {
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "content": self.tok.decode(new, skip_special_tokens=True),
                        },
                        "finish_reason": "length"
                        if len(new) >= limit and new[-1].item() not in end
                        else "stop",
                    }
                ],
                "usage": {"prompt_tokens": ids.shape[1], "completion_tokens": len(new)},
                "system_fingerprint": f"{BASE}@{REVISION}+{name}:{ADAPTERS[name][1]}",
            }

        return api

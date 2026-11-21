"""One model process per retained study, with matching base and tuned decoding."""

import importlib.metadata
import json
import platform
import sys

from mlx_lm import load, stream_generate
from mlx_lm.sample_utils import make_sampler

request = json.load(sys.stdin)
profile = request["model"]
if (profile["runtime_version"], profile["python"]) != (
    importlib.metadata.version("mlx-lm"),
    platform.python_version(),
):
    raise RuntimeError("Unexpected model runtime")
model, tokenizer = load(sys.argv[1], adapter_path=sys.argv[2] if len(sys.argv) == 3 else None)
settings = request["settings"]
text = tokenizer.apply_chat_template(
    request["messages"],
    tokenize=False,
    add_generation_prompt=True,
    enable_thinking=settings["enable_thinking"],
)
tokens = tokenizer.encode(text, add_special_tokens=False)
parts = []
reason = None
for chunk in stream_generate(
    model,
    tokenizer,
    tokens,
    max_tokens=settings["max_tokens"],
    sampler=make_sampler(temp=settings["temperature"]),
):
    parts.append(chunk.text)
    reason = chunk.finish_reason
print(json.dumps({"text": "".join(parts), "finish_reason": reason}))

"""Line-delimited private MLX inference. Each line is an independent chat."""

import importlib.metadata
import json
import platform
import sys

from mlx_lm import generate, load
from mlx_lm.sample_utils import make_sampler

if (importlib.metadata.version("mlx-lm"), platform.python_version()) != tuple(sys.argv[2:4]):
    raise RuntimeError("Unexpected inference environment")
model, tokenizer = load(sys.argv[1], adapter_path=sys.argv[4] if len(sys.argv) == 5 else None)
for line in sys.stdin:
    tokens = tokenizer.apply_chat_template(
        json.loads(line), tokenize=True, add_generation_prompt=True, enable_thinking=False
    )
    reply = generate(model, tokenizer, prompt=tokens, max_tokens=256, sampler=make_sampler(temp=0))
    print(json.dumps(reply), flush=True)

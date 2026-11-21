"""Apply the serving chat template before MLX masks each assistant target."""

import importlib.metadata
import json
from functools import partial
from pathlib import Path

import numpy as np
from mlx_lm import load
from mlx_lm.lora import CONFIG_DEFAULTS, build_parser, load_dataset, train_model

args = build_parser().parse_args()
for key, value in CONFIG_DEFAULTS.items():
    if getattr(args, key, None) is None:
        setattr(args, key, value)
np.random.seed(args.seed)
model, tokenizer = load(args.model)


class ServingTemplate:
    apply_chat_template = staticmethod(
        partial(tokenizer.apply_chat_template, enable_thinking=False)
    )


train, valid, _ = load_dataset(args, ServingTemplate())
record = {"packages": {p.metadata["Name"]: p.version for p in importlib.metadata.distributions()}}
for name, dataset in (("train", train), ("validation", valid)):
    lengths = []
    for idx in range(len(dataset)):
        sample = dataset[idx]
        tokens, offset = dataset.process(sample)
        prefix = ServingTemplate.apply_chat_template(
            sample["messages"][:-1], add_generation_prompt=True, return_dict=False
        )
        if offset != len(prefix) or tokens[:offset] != prefix or len(tokens) <= offset:
            raise ValueError("Invalid chat target boundary")
        lengths.append(len(tokens))
    if max(lengths) > args.max_seq_length:
        raise ValueError("Pilot would truncate a target")
    record[name] = dict(examples=len(lengths), max_tokens=max(lengths))
(Path(args.adapter_path).parent / "environment.json").write_text(json.dumps(record, indent=2))
train_model(args, model, train, valid)

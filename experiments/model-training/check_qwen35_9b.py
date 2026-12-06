"""Check the pinned 9B public tokenizer locally without downloading weights."""

import argparse
import json
from pathlib import Path

from routing_trainer import encode, load_tokenizer, serialize_target

HERE = Path(__file__).resolve().parent
CONTRACT = json.loads((HERE / "qwen35_9b_tokenizer.json").read_bytes())
CONFIG_SHA256 = "d0883072e01861ed0b2d47be3c16c36a8e81c224c7ffaa310c6558fb3f932b05"

PROBES = (
    (
        "en",
        "Use the permitted parameters to measure the historic window.",
        {"name": "start_weekday", "arguments": {"attempt_id": "fixture"}},
    ),
    (
        "tr",
        "Kay\u0131tl\u0131 F/K ve d\u00f6nemsel getiriyi a\u00e7\u0131kla.",
        {"holdout_pattern": "observed"},
    ),
    (
        "tr",
        "Sonu\u00e7lar\u0131 \u00f6l\u00e7\u00fcmlerle a\u00e7\u0131kla.",
        {"sections": [{"study": 1, "details": [2, 1]}]},
    ),
    ("en", "Assess unavailable prices.", {"refuse": True}),
    ("en", "Finish the completed evidence workflow.", {"finish": True}),
)


def check(directory: Path):
    from hashlib import sha256

    config = (directory / "config.json").read_bytes()
    if sha256(config).hexdigest() != CONFIG_SHA256:
        raise ValueError("9B architecture configuration differs from the pinned bytes")
    architecture = json.loads(config)
    if (
        architecture["model_type"] != "qwen3_5"
        or architecture["text_config"]["dtype"] != "bfloat16"
    ):
        raise ValueError("9B architecture or public text dtype differs")
    tokenizer = load_tokenizer(directory, CONTRACT, CONTRACT["base"], CONTRACT["revision"])
    tests = []
    for language, question, target in PROBES:
        context = json.dumps(
            {"question": question, "verified_studies": [{"study": 1, "measurement": "-0.03"}]},
            ensure_ascii=False,
        )
        answer = serialize_target(target)
        row = {
            "max_new_tokens": 384,
            "messages": [
                {"role": "system", "content": "Choose a permitted structured response."},
                {"role": "user", "content": context},
                {"role": "assistant", "content": answer},
            ],
        }
        ids, prefix, label, positions = encode(tokenizer, row, 6144)
        assert ids[-1] == tokenizer.eos_token_id and positions
        assert tokenizer.decode(ids[prefix:-1], skip_special_tokens=False) == answer
        assert question in tokenizer.decode(ids[:prefix], skip_special_tokens=False)
        tests.append(
            {
                "language": language,
                "target": label,
                "prefix": prefix,
                "target_tokens": len(ids) - prefix,
            }
        )
    return tokenizer, tests


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tokenizer", type=Path)
    directory = parser.parse_args().tokenizer
    tokenizer, tests = check(directory)
    print(
        json.dumps(
            {"revision": CONTRACT["revision"], "eos": tokenizer.eos_token_id, "checks": tests}
        )
    )

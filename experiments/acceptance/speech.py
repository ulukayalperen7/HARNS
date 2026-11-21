"""Reproduce the descriptive Fed speech comparison using private course media and source bytes."""

import argparse
import json
import wave
from datetime import date
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

from harns.application.context import load_context
from harns.application.snapshots import ArtifactRef
from harns.data.policy import parse_fed_policy
from harns.data.transcripts import parse_webvtt
from harns.storage.artifacts import LocalArtifacts

CAPTIONS = "6b0a84da40ce268fc09bf85e5f586910502f9769bdbff87b9233b20179decca5"
POLICY = "465247e18ea8df98fae3b4f32cb275620618968a48d5d8a77851601d584a6c6a"


def verify(artifacts: Path, clip: Path, transcript: Path) -> dict:
    audio_digest = sha256(clip.read_bytes()).hexdigest()
    if audio_digest != "f02c78bd411a19b4f38ae4f71e003287ff65c93a1187eab9002fccb170dfb5d1":
        raise ValueError("Unexpected course audio clip")
    store = LocalArtifacts(artifacts, create=False)
    caption_manifest = store.read(ArtifactRef(CAPTIONS, CAPTIONS, 819))
    original = load_context(caption_manifest, store)
    payload = transcript.read_bytes()
    digest = sha256(payload).hexdigest()
    if digest != "162a17c8333e6392100be86691b14ff95dcf63463fca5fcc128770e17643081d":
        raise ValueError("Unexpected course ASR output")
    cues = parse_webvtt(payload, original.source, digest)
    with wave.open(str(clip), "rb") as audio:
        seconds = Decimal(audio.getnframes()) / audio.getframerate()
    clip_text = " ".join(cue.text.strip() for cue in cues).casefold()
    # The transcriber spells the fraction out. The publisher captions use the fraction glyph.
    if "by a half percentage point" not in clip_text:
        raise ValueError("The expected spoken magnitude requires manual review")
    matching = [cue for cue in original.items if "rate by ½ percentage point" in cue.text]
    if len(matching) != 1:
        raise ValueError("Expected one independently locatable magnitude in the captions")
    history = parse_fed_policy(store.read(ArtifactRef(POLICY, POLICY, 108374)))
    effective = date(2024, 9, 19)
    previous = max(
        (x for x in history.rates if x.effective_date < effective), key=lambda x: x.effective_date
    )
    current = next(x for x in history.rates if x.effective_date == effective)
    changes = tuple(
        (after - before) * 100
        for after, before in (
            (current.lower_percent, previous.lower_percent),
            (current.upper_percent, previous.upper_percent),
        )
    )
    if changes != (Decimal(-50), Decimal(-50)) or current.decrease_basis_points != 50:
        raise ValueError("The numerical speech claim disagrees with the structured rate table")
    return {
        "audio_sha256": audio_digest,
        "transcript_sha256": digest,
        "source_clip_start_seconds": "47.166",
        "clip_seconds": str(seconds),
        "clip_cues": len(cues),
        "last_clip_cue_end_seconds": str(cues[-1].end_seconds),
        "publisher_magnitude_cue": matching[0].ordinal,
        "publisher_magnitude_interval_seconds": [
            str(matching[0].start_seconds),
            str(matching[0].end_seconds),
        ],
        "effective_date": str(effective),
        "target_bound_changes_basis_points": [str(value) for value in changes],
        "source_url": original.source.source_url,
        "use": "retrospective_cross_check_only",
        "point_in_time_eligible": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifacts", type=Path)
    parser.add_argument("clip", type=Path)
    parser.add_argument("transcript", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.artifacts, args.clip, args.transcript), indent=2))

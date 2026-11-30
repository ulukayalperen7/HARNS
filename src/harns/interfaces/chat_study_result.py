"""Present the measurements bound to a verified weekday conversation turn."""

import re
from datetime import date, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

from harns.application.research import ResearchRepository
from harns.application.snapshots import ArtifactStore
from harns.application.verification import artifact_ref, read_json
from harns.application.weekday_evidence import verify_weekday_claims


def weekday_chat_result(
    turn: dict[str, Any],
    research: ResearchRepository,
    artifacts: ArtifactStore,
    *,
    language: str | None = None,
) -> dict[str, Any] | None:
    receipt = turn.get("routing_receipt_id")
    if turn["runtime"] != "remote_study" or not receipt or turn["status"] != "completed":
        return None
    trace = read_json(artifacts.read(research.get_run(UUID(receipt)).report))
    if (
        not isinstance(trace, dict)
        or trace.get("tool") != "start_weekday"
        or trace.get("reason") != "human_review_pending"
        or trace.get("question") != turn["prompt"]
        or trace.get("study_run_id") not in turn["cited_run_ids"]
    ):
        return None
    bundle = read_json(artifacts.read(artifact_ref(trace["evidence"])))
    if not isinstance(bundle, dict):
        return None
    verdict = verify_weekday_claims(bundle, bundle["proposal"])
    if verdict != trace["answer"]["verification"] or verdict["run_id"] != trace["study_run_id"]:
        return None
    # A ticker or a proper name can contain Turkish characters in an English question.
    tr = (
        language == "tr"
        if language
        else bool(
            re.search(
                r"\b(için|itibarıyla|karşılaştır\w*|hafta\s+içi|getiri\w*|örüntü\w*)\b",
                turn["prompt"].lower(),
            )
        )
    )

    def lang(turkish: str, english: str) -> str:
        return turkish if tr else english

    def pct(value: Any) -> str:
        if value is None:
            return lang("Ölçüm yok", "Unavailable")
        percent = Decimal(value) * 100
        magnitude = f"{abs(percent):.2f}"
        sign = "−" if percent < 0 else "+" if percent > 0 else ""
        return sign + ("%" + magnitude.replace(".", ",") if tr else magnitude + "%")

    values = {row["claim_id"]: row["value"] for row in bundle["evidence"]}
    config = bundle["measurement_assumptions"]["parameters"]
    split = date.fromisoformat(config["split"])
    periods = []
    for key, label, start, end in (
        (
            "in_sample",
            lang("Araştırma", "Discovery"),
            config["start"],
            (split - timedelta(days=1)).isoformat(),
        ),
        ("out_of_sample", lang("Test", "Holdout"), config["split"], config["as_of"]),
    ):

        def measure(name: str, period: str = key) -> Any:
            return values[f"{period}:{name}"]

        rows = (
            (
                lang(
                    "Tam örüntü / tamamlanan seçili hafta",
                    "Full pattern / completed selected weeks",
                ),
                f"{measure('full_pattern_matches')} / {measure('completed')}",
            ),
            (
                lang(
                    "Seçili haftalarda ortalama brüt getiri", "Mean gross return in selected weeks"
                ),
                pct(measure("mean_return")),
            ),
            (
                lang("Maliyet sonrası ortalama getiri", "Mean return after assumed costs"),
                pct(measure("mean_cost_sensitivity_return")),
            ),
            (
                lang("Koşulsuz ortalama brüt getiri", "Unconditional mean gross return"),
                pct(measure("unconditional_mean_return")),
            ),
            (
                lang(
                    "Koşulsuz karşılaştırmadaki hafta sayısı",
                    "Weeks in the unconditional comparison",
                ),
                str(measure("unconditional_completed")),
            ),
        )
        periods.append(
            {
                "label": f"{label} · {start} – {end}",
                "rows": [{"label": k, "value": v} for k, v in rows],
            }
        )
    conclusion = {
        "observed": "Test döneminde örüntünün tamamlandığı en az bir hafta vardı.",
        "not_observed": "Test döneminde tam örüntü görülmedi.",
        "unavailable": "Test döneminde seçilip tamamlanan hafta bulunmadı.",
    }
    bps = config["per_side_cost_bps"]
    return {
        "title": lang("Hafta içi örüntüsü", "Weekday pattern"),
        "summary": lang(conclusion[trace["answer"]["holdout_pattern"]], trace["answer"]["summary"]),
        "language": "tr" if tr else "en",
        "periods": periods,
        "limits": [
            lang(
                "Pazartesi, salı ve çarşamba kapanışı bir önceki seansın altında olan "
                "haftalar seçildi. Tam örüntü için perşembe ve cuma da art arda yükselmeliydi.",
                "Selected weeks had three consecutive down closes from Monday through Wednesday. "
                "A full match also required both Thursday and Friday to close higher.",
            ),
            lang(
                "Getiriler çarşamba kapanışından cuma kapanışına ölçüldü. "
                f"Maliyet hesabında giriş ve çıkış için ayrı ayrı {bps} baz puan kullanıldı.",
                "Returns run from Wednesday close to Friday close. "
                f"The cost scenario applies {bps} basis points on each side.",
            ),
            lang(
                "Veri sürümünün ilgili tarihte erişilebilirliği doğrulanmadı. "
                "Sonuç betimseldir ve insan incelemesi bekler.",
                "Historical source availability is unconfirmed. "
                "This descriptive result awaits human review.",
            ),
        ],
        "receipt_id": receipt,
    }

"""Retained evidence admission for the parameterized Strategy C and D rules."""

from dataclasses import asdict, dataclass
from datetime import date, datetime, time, timedelta
from typing import Any, Self
from zoneinfo import ZoneInfo

from harns.analytics.arithmetic import financial_arithmetic
from harns.analytics.fundamentals import calculate_reported_metrics
from harns.application.context_selection import load_context_selection
from harns.application.disclosure_research import _wall_time, read_disclosure_evidence
from harns.application.issuer_transcription import load_issuer_transcription, parse_issuer_measure
from harns.application.macro_bundle import load_macro_bundle
from harns.application.macro_context import load_macro_context
from harns.application.snapshots import ArtifactRef, ArtifactStore
from harns.application.verification import (
    RetainedArtifacts,
    artifact_ref,
    require_decimal,
    require_fields,
    require_string,
)
from harns.data.financial_facts import normalize_reported_facts
from harns.domain.reference import instant


@dataclass(frozen=True)
class IssuerRelease:
    disclosure: ArtifactRef
    transcription: ArtifactRef
    assumed_available_at: datetime


@dataclass(frozen=True)
class StrategyEvidence:
    issuer_path: str | None
    releases: tuple[IssuerRelease, ...]
    macro: tuple[tuple[date, ArtifactRef], ...]
    context: ArtifactRef | None

    @classmethod
    def from_dict(cls, payload: object) -> Self:
        values = require_fields(payload, {"issuer_path", "releases", "macro", "context"})
        releases, macro = values["releases"], values["macro"]
        if not isinstance(releases, list) or len(releases) > 12:
            raise ValueError("At most twelve issuer releases are supported")
        if not isinstance(macro, list) or len(macro) > 266:
            raise ValueError("Too many macro session bindings")
        issuer = None if values["issuer_path"] is None else require_string(values["issuer_path"])
        if releases and (not issuer or not issuer.startswith("/tr/sirket-bilgileri/")):
            raise ValueError("Issuer releases require the declared KAP issuer path")
        filings = []
        for raw in releases:
            fields = require_fields(raw, {"disclosure", "transcription", "assumed_available_at"})
            disclosure, transcription = (
                artifact_ref(fields["disclosure"]),
                artifact_ref(fields["transcription"]),
            )
            if disclosure.size > 16 * 1024 * 1024 or transcription.size > 65536:
                raise ValueError("Issuer evidence artifact exceeds supported size")
            available = datetime.fromisoformat(require_string(fields["assumed_available_at"]))
            instant(available)
            filings.append(IssuerRelease(disclosure, transcription, available))
        bundles = []
        for raw in macro:
            fields = require_fields(raw, {"decision_day", "bundle"})
            bundles.append(
                (
                    date.fromisoformat(require_string(fields["decision_day"])),
                    artifact_ref(fields["bundle"]),
                )
            )
        if len({day for day, _ in bundles}) != len(bundles):
            raise ValueError("Duplicate macro session binding")
        context = None if values["context"] is None else artifact_ref(values["context"])
        return cls(issuer, tuple(filings), tuple(bundles), context)


def issuer_check(
    release: IssuerRelease, issuer: str | None, symbol: str, zone: ZoneInfo, store: ArtifactStore
) -> dict[str, Any]:
    source, capture = read_disclosure_evidence(release.disclosure, store)
    if source.issuer_path != issuer or symbol.removesuffix(".IS").casefold() not in {
        label.casefold() for label in source.issuer_labels
    }:
        raise ValueError("KAP issuer path or ticker differs from the enrolled issuer")
    available = release.assumed_available_at.astimezone(zone)
    published = _wall_time(datetime.fromisoformat(source.reported_local_time), zone)
    if available < published:
        raise ValueError("Issuer transcription availability precedes the reported KAP publication")
    _, report = load_issuer_transcription(store.read(release.transcription), store)
    measures = tuple(parse_issuer_measure(item) for item in report["measures"])
    if {item.context.issuer_ref for item in measures} != {issuer}:
        raise ValueError("Net debt transcription differs from the enrolled issuer")
    if any(
        day is not None and day > available.date()
        for item in measures
        for day in (item.context.period_end, item.context.price_level_date)
    ):
        raise ValueError("Issuer measurement period or price level follows assumed availability")
    metrics = calculate_reported_metrics(normalize_reported_facts(source).facts, descriptive=True)
    margins = [
        metric
        for metric in metrics.metrics
        if metric.name == "net_profit_margin"
        and metric.context.period_basis == "quarter"
        and metric.context.label == "current"
        and metric.context.currency == "TRY"
        and metric.context.period_end <= published.date()
        and metric.value is not None
    ]
    debt = [
        item
        for item in measures
        if len(margins) == 1
        and item.name == "net_debt"
        and item.definition_ref is not None
        and item.context.period_end == margins[0].context.period_end
        and margins[0].context.statement_scope == "Konsolide"
        and item.context.scope == "consolidated"
        and item.context.currency == margins[0].context.currency
    ]
    margin = margins[0].value if len(margins) == len(debt) == 1 else None
    net_debt = debt[0].value if margin is not None else None
    return {
        "disclosure_id": source.disclosure_id,
        "published_at_assumption": published.isoformat(),
        "available_at_assumption": available.isoformat(),
        "disclosure": asdict(release.disclosure),
        "capture": asdict(capture),
        "transcription": asdict(release.transcription),
        "check": margin > 0 and net_debt < 0
        if margin is not None and net_debt is not None
        else None,
        "margin": margin,
        "reported_net_debt": net_debt,
    }


def macro_check(
    day: date, ref: ArtifactRef, zone: ZoneInfo, store: ArtifactStore
) -> dict[str, Any]:
    report = load_macro_bundle(ref, store)
    cutoff = datetime.fromisoformat(report["parameters"]["as_of"])
    if report["mode"] != "descriptive_assumed_latest_vintage" or cutoff != datetime.combine(
        day, time(9), zone
    ):
        raise ValueError("Macro bundle must match the descriptive 09:00 decision cutoff")
    row: dict[str, Any] = {"bundle": asdict(ref), "check": None}
    if report["available_count"] != 5:
        return row | {"reason": "required_macro_components_unavailable"}
    components = report["components"]
    repo = components["cbrt_one_week_repo"]["value"]
    fed = components["fed_target_range"]["value"]
    cpi = components["CPI"]["value"]
    if any(
        datetime.fromisoformat(value["assumed_effective_at"]).astimezone(zone).date() >= day
        for value in (repo, fed)
    ) or (datetime.fromisoformat(cpi["assumed_available_at"]).astimezone(zone).date() >= day):
        return row | {"reason": "macro_source_not_from_prior_day"}
    fx = load_macro_context(artifact_ref(report["source_contexts"]["fx"]), store)
    observations = [
        item for item in fx["observations"] if date.fromisoformat(item["observation_date"]) < day
    ][-2:]
    if len(observations) != 2 or (
        day - date.fromisoformat(observations[-1]["observation_date"]) > timedelta(days=5)
    ):
        return row | {"reason": "two_prior_fx_fixings_unavailable_or_stale"}
    pairs = [
        {
            quote["currency"]: require_decimal(quote["buying_per_unit"])
            for quote in item["quotes"]
            if quote["currency"] in {"USD", "EUR"}
        }
        for item in observations
    ]
    if any(set(pair) != {"USD", "EUR"} or min(pair.values()) <= 0 for pair in pairs):
        return row | {"reason": "incomplete_positive_usd_eur_fixings"}
    changes = {currency: pairs[1][currency] / pairs[0][currency] - 1 for currency in pairs[0]}
    return row | {
        "check": require_decimal(repo["lower_percent"])
        > require_decimal(cpi["year_to_year_percent"])
        and require_decimal(fed["upper_percent"]) <= 5
        and max(changes.values()) <= require_decimal("0.02"),
        "fx_dates": [item["observation_date"] for item in observations],
        "fx_fractional_changes": changes,
        "repo_percent": repo["lower_percent"],
        "fed_upper_percent": fed["upper_percent"],
        "annual_cpi_percent": cpi["year_to_year_percent"],
    }


@financial_arithmetic()
def prepare_context(
    evidence: StrategyEvidence,
    days: tuple[date, ...],
    calendar_zone: str,
    symbol: str,
    artifacts: ArtifactStore,
) -> dict[str, Any]:
    zone = ZoneInfo(calendar_zone)
    store = RetainedArtifacts(artifacts)
    end = datetime.combine(days[-1], time(9), zone)
    releases = []
    for binding in evidence.releases:
        instant(binding.assumed_available_at)
        if binding.assumed_available_at >= end:
            raise ValueError("Issuer evidence is not available before the final decision")
        releases.append(issuer_check(binding, evidence.issuer_path, symbol, zone, store))
    if len({row["disclosure_id"] for row in releases}) != len(releases) or len(
        {row["available_at_assumption"] for row in releases}
    ) != len(releases):
        raise ValueError("Duplicate or ambiguous issuer release binding")
    if any(day not in days for day, _ in evidence.macro):
        raise ValueError("Macro binding must match a selected decision session")
    macro = {str(day): macro_check(day, ref, zone, store) for day, ref in evidence.macro}
    contextual = None
    if evidence.context is not None:
        report = load_context_selection(evidence.context, store)
        if datetime.fromisoformat(report["parameters"]["as_of"]) > end:
            raise ValueError("Context selection follows the final decision cutoff")
        contextual = {"selection": asdict(evidence.context), "strategy_e_eligible": False}
    return {
        "issuer_path": evidence.issuer_path,
        "releases": releases,
        "macro": macro,
        "context": contextual,
    }

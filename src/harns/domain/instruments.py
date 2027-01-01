"""In-memory canonical registration with immutable records and dated symbol mappings."""

import re
from dataclasses import dataclass, replace
from datetime import date, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from harns.domain.reference import (
    Conflict,
    DateRange,
    NotFound,
    Provenance,
    ValidationError,
    calendar_date,
    code,
    identifier,
    text,
    visibility_cutoffs,
)


class AssetClass(StrEnum):
    EQUITY = "equity"
    INDEX = "index"
    ETF = "etf"
    FUND = "fund"
    CRYPTO = "crypto"
    FX = "fx"
    COMMODITY = "commodity"


def validate_isin(value: str) -> None:
    """Check syntax and checksum only; allocation/identity still needs source evidence."""
    text(value, "ISIN")
    if re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", value) is None:
        raise ValidationError("ISIN must contain two letters, nine alphanumerics and a digit.")
    digits = "".join(str(int(char, 36)) for char in value)
    total = 0
    for position, character in enumerate(reversed(digits)):
        digit = int(character) * (2 if position % 2 else 1)
        total += digit // 10 + digit % 10
    if total % 10:
        raise ValidationError("ISIN checksum is invalid.")


@dataclass(frozen=True, slots=True)
class Issuer:
    issuer_id: UUID
    legal_name: str
    source_ref: str

    def __post_init__(self) -> None:
        identifier(self.issuer_id)
        text(self.legal_name, "legal_name")
        text(self.source_ref, "source_ref")


@dataclass(frozen=True, slots=True)
class InstrumentSpec:
    venue: str
    asset_class: AssetClass
    quote_asset: str
    issuer_id: UUID | None = None
    isin: str | None = None
    base_asset: str | None = None

    def __post_init__(self) -> None:
        for field, value in (("venue", self.venue), ("quote_asset", self.quote_asset)):
            code(value, field)
            if value != value.upper():
                raise ValidationError(f"{field} must use an uppercase canonical code.")
        if not isinstance(self.asset_class, AssetClass):
            raise ValidationError("asset_class must be an AssetClass.")
        if self.issuer_id is not None:
            identifier(self.issuer_id)
        if self.isin is not None:
            validate_isin(self.isin)
        if self.base_asset is not None:
            code(self.base_asset, "base_asset")
            if self.base_asset != self.base_asset.upper():
                raise ValidationError("base_asset must use an uppercase canonical code.")


@dataclass(frozen=True, slots=True)
class SymbolAlias:
    symbol: str
    effective: DateRange
    provider: str | None = None

    def __post_init__(self) -> None:
        code(self.symbol, "symbol")
        if not isinstance(self.effective, DateRange):
            raise ValidationError("Aliases require a DateRange.")
        if self.provider is not None:
            code(self.provider, "provider")


def canonical_aliases(aliases: tuple[SymbolAlias, ...]) -> tuple[SymbolAlias, ...]:
    if not isinstance(aliases, tuple) or any(not isinstance(a, SymbolAlias) for a in aliases):
        raise ValidationError("aliases must be a tuple of SymbolAlias values.")
    return tuple(
        sorted(
            set(aliases),
            key=lambda a: (
                a.provider or "",
                a.symbol,
                a.effective.start,
                a.effective.end is None,
                a.effective.end or date.max,
            ),
        )
    )


@dataclass(frozen=True, slots=True)
class Instrument:
    instrument_id: UUID
    revision: int
    spec: InstrumentSpec
    aliases: tuple[SymbolAlias, ...]
    provenance: Provenance


class InstrumentRegistry:
    """Single-process collection; public operations validate fully before publishing state."""

    def __init__(self) -> None:
        self._issuers: dict[UUID, Issuer] = {}
        self._history: dict[UUID, list[Instrument]] = {}
        self._requests: dict[str, tuple[tuple[object, ...], Instrument]] = {}

    def register_issuer(self, issuer: Issuer) -> Issuer:
        previous = self._issuers.get(issuer.issuer_id)
        if previous is not None and previous != issuer:
            raise Conflict("Issuer ID already has different details; names are not identity keys.")
        self._issuers[issuer.issuer_id] = issuer
        return issuer

    def get_issuer(self, issuer_id: UUID) -> Issuer:
        identifier(issuer_id)
        try:
            return self._issuers[issuer_id]
        except KeyError:
            raise NotFound("Unknown issuer.") from None

    def history(self, instrument_id: UUID) -> tuple[Instrument, ...]:
        identifier(instrument_id)
        try:
            return tuple(self._history[instrument_id])
        except KeyError:
            raise NotFound("Unknown instrument.") from None

    def get(
        self,
        instrument_id: UUID,
        *,
        known_by: datetime | None = None,
        ingested_by: datetime | None = None,
    ) -> Instrument:
        visibility_cutoffs(known_by, ingested_by)
        for record in reversed(self.history(instrument_id)):
            if record.provenance.visible(known_by, ingested_by):
                return record
        raise NotFound("Instrument is not visible at the requested cutoff.")

    def _retry(self, key: str, request: tuple[object, ...]) -> Instrument | None:
        text(key, "request key")
        previous = self._requests.get(key)
        if previous is None:
            return None
        if previous[0] != request:
            raise Conflict("Request key was already used for a different operation or payload.")
        return previous[1]

    def register(
        self,
        spec: InstrumentSpec,
        *,
        key: str,
        provenance: Provenance,
        aliases: tuple[SymbolAlias, ...] = (),
        instrument_id: UUID | None = None,
        new_instrument_id: UUID | None = None,
    ) -> Instrument:
        """Link by evidenced ISIN+venue or explicit ID; key identifies the source request."""
        aliases = canonical_aliases(aliases)
        if spec.isin is None and instrument_id is None and not aliases:
            raise ValidationError("Registration requires an ISIN, dated alias, or existing ID.")
        if new_instrument_id is not None:
            identifier(new_instrument_id)
            if instrument_id is not None:
                raise ValidationError(
                    "An existing and a new instrument ID cannot both be supplied."
                )
        request = ("register", spec, aliases, instrument_id, new_instrument_id, provenance.fact_key)
        if (retry := self._retry(key, request)) is not None:
            return retry
        if spec.issuer_id is not None:
            self.get_issuer(spec.issuer_id)
        candidates = {
            identity
            for identity, history in self._history.items()
            if spec.isin is not None
            and history[-1].spec.isin == spec.isin
            and history[-1].spec.venue == spec.venue
        }
        if instrument_id is not None:
            self.get(instrument_id)
            candidates.add(instrument_id)
        if len(candidates) > 1:
            raise Conflict("Explicit ID and ISIN identify different instruments.")
        if new_instrument_id is not None and (candidates or new_instrument_id in self._history):
            raise Conflict("The assigned ID or instrument identity already exists.")
        if candidates:
            previous = self.get(next(iter(candidates)))
            merged = self._merge_spec(previous.spec, spec)
            aliases = canonical_aliases(previous.aliases + aliases)
            result = self._publish(previous.instrument_id, merged, aliases, provenance)
        else:
            result = self._publish(new_instrument_id or uuid4(), spec, aliases, provenance)
        self._requests[key] = request, result
        return result

    @staticmethod
    def _merge_spec(old: InstrumentSpec, new: InstrumentSpec) -> InstrumentSpec:
        if (old.venue, old.asset_class, old.quote_asset) != (
            new.venue,
            new.asset_class,
            new.quote_asset,
        ):
            raise Conflict("Listing venue, asset class or quote asset conflicts with identity.")
        for first, second in (
            (old.isin, new.isin),
            (old.issuer_id, new.issuer_id),
            (old.base_asset, new.base_asset),
        ):
            if first is not None and second is not None and first != second:
                raise Conflict("Conflicting identity attributes require explicit reconciliation.")
        return replace(
            old,
            isin=old.isin or new.isin,
            issuer_id=old.issuer_id or new.issuer_id,
            base_asset=old.base_asset or new.base_asset,
        )

    def _validate_aliases(
        self, identity: UUID, spec: InstrumentSpec, aliases: tuple[SymbolAlias, ...]
    ) -> None:
        tickers = [alias for alias in aliases if alias.provider is None]
        for index, alias in enumerate(tickers):
            if any(alias.effective.overlaps(other.effective) for other in tickers[index + 1 :]):
                raise Conflict("A listing cannot have overlapping canonical ticker assignments.")
        for other_id, history in self._history.items():
            if other_id == identity:
                continue
            other = history[-1]
            for alias in aliases:
                for existing in other.aliases:
                    same_namespace = alias.provider == existing.provider and (
                        alias.provider is not None or spec.venue == other.spec.venue
                    )
                    if (
                        same_namespace
                        and alias.symbol == existing.symbol
                        and alias.effective.overlaps(existing.effective)
                    ):
                        raise Conflict(
                            "Symbol overlaps another identity; resolve the listing explicitly."
                        )

    def _publish(
        self,
        identity: UUID,
        spec: InstrumentSpec,
        aliases: tuple[SymbolAlias, ...],
        provenance: Provenance,
    ) -> Instrument:
        self._validate_aliases(identity, spec, aliases)
        history = self._history.get(identity, [])
        if history:
            previous = history[-1]
            if previous.spec == spec and previous.aliases == aliases:
                return previous
            provenance.follows(previous.provenance)
        result = Instrument(identity, len(history) + 1, spec, aliases, provenance)
        self._history.setdefault(identity, []).append(result)
        return result

    def replace_aliases(
        self,
        instrument_id: UUID,
        aliases: tuple[SymbolAlias, ...],
        *,
        expected_revision: int,
        key: str,
        provenance: Provenance,
    ) -> Instrument:
        """Explicit reconciliation of dated mappings, retaining all preceding versions."""
        aliases = canonical_aliases(aliases)
        request = ("aliases", instrument_id, aliases, expected_revision, provenance.fact_key)
        if (retry := self._retry(key, request)) is not None:
            return retry
        previous = self.get(instrument_id)
        if previous.revision != expected_revision:
            raise Conflict(
                "Instrument revision changed; review the current aliases before retrying."
            )
        result = self._publish(instrument_id, previous.spec, aliases, provenance)
        self._requests[key] = request, result
        return result

    def resolve(
        self,
        symbol: str,
        *,
        on: date,
        provider: str | None = None,
        venue: str | None = None,
        known_by: datetime | None = None,
        ingested_by: datetime | None = None,
    ) -> Instrument:
        code(symbol, "symbol")
        calendar_date(on)
        visibility_cutoffs(known_by, ingested_by)
        if provider is None and venue is None:
            raise ValidationError("Ticker resolution requires a venue.")
        if provider is not None:
            code(provider, "provider")
        if venue is not None:
            code(venue, "venue")
        matches = []
        for identity in self._history:
            try:
                record = self.get(identity, known_by=known_by, ingested_by=ingested_by)
            except NotFound:
                continue
            if venue is not None and record.spec.venue != venue:
                continue
            if any(
                a.symbol == symbol and a.provider == provider and a.effective.contains(on)
                for a in record.aliases
            ):
                matches.append(record)
        if len(matches) > 1:
            raise Conflict("Historical symbol evidence is ambiguous at the requested cutoff.")
        if not matches:
            raise NotFound("No visible symbol mapping for the requested date.")
        return matches[0]

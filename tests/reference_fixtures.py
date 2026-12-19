"""Invented records only: no real listing, ISIN allocation, or index membership claims."""

from datetime import UTC, date, datetime

from harns.domain.instruments import AssetClass, InstrumentRegistry, InstrumentSpec, SymbolAlias
from harns.domain.reference import DateRange, Provenance

START = date(2020, 1, 1)
CHANGE = date(2020, 2, 1)
FIRST_ISIN = "ZZ0000000016"
SECOND_ISIN = "ZZ0000000024"


def stamp(
    day: int = 1, *, ingested_day: int | None = None, source: str = "synthetic:fixture"
) -> Provenance:
    return Provenance(
        source,
        datetime(2020, 1, day, tzinfo=UTC),
        datetime(2020, 1, ingested_day or day, tzinfo=UTC),
    )


def spec(isin: str | None = FIRST_ISIN, venue: str = "XTEST") -> InstrumentSpec:
    return InstrumentSpec(venue, AssetClass.EQUITY, "TST", isin=isin)


def alias(
    symbol: str = "ALPHA", *, end: date | None = None, provider: str | None = None
) -> SymbolAlias:
    return SymbolAlias(symbol, DateRange(START, end), provider)


def populated_registry() -> InstrumentRegistry:
    registry = InstrumentRegistry()
    registry.register(spec(), key="synthetic:alpha", provenance=stamp(), aliases=(alias(),))
    registry.register(
        spec(SECOND_ISIN), key="synthetic:beta", provenance=stamp(), aliases=(alias("BETA"),)
    )
    return registry


# Public interpretation identity emitted by the last bundled Apple Silicon runtime.
HISTORICAL_LOCAL_PROFILE = {
    "model_id": "mlx-community/Qwen3.5-4B-8bit",
    "revision": "1704583a86670ba531b7f2c92530a2f725cfd45b",
    "assets_digest": "8be72cab22dd212274664e2aac711ca39a44eb2b71adac3e569a1f9c875cf2f0",
    "runtime": "isolated_mlx",
    "runtime_version": "0.32.2",
    "python": "3.13.18",
    "worker_digest": "6ca85143384bc506ee45f3570ef8bd9fb49e111913b3fe42b21013edafc70ad2",
}

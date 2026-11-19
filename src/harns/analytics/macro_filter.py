"""Explicit macro stress ceilings for an unoptimized Strategy D experiment."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from harns.analytics.arithmetic import financial_arithmetic
from harns.domain.reference import instant


@dataclass(frozen=True)
class MacroEntryConfig:
    max_fx_spread_fraction: Decimal
    max_cbrt_percent: Decimal
    max_fed_upper_percent: Decimal
    max_cpi_yoy_percent: Decimal

    def __post_init__(self) -> None:
        for value in (
            self.max_fx_spread_fraction,
            self.max_cbrt_percent,
            self.max_fed_upper_percent,
            self.max_cpi_yoy_percent,
        ):
            if not isinstance(value, Decimal) or not value.is_finite():
                raise ValueError("macro ceilings require finite Decimals")
        if self.max_fx_spread_fraction < 0:
            raise ValueError("FX spread ceiling must be nonnegative")


@dataclass(frozen=True)
class MacroEntryEvidence:
    as_of: datetime
    usd_buying: Decimal | None
    usd_selling: Decimal | None
    eur_buying: Decimal | None
    eur_selling: Decimal | None
    cbrt_percent: Decimal | None
    fed_upper_percent: Decimal | None
    cpi_yoy_percent: Decimal | None

    def __post_init__(self) -> None:
        instant(self.as_of)
        for value in (
            self.usd_buying,
            self.usd_selling,
            self.eur_buying,
            self.eur_selling,
            self.cbrt_percent,
            self.fed_upper_percent,
            self.cpi_yoy_percent,
        ):
            if value is not None and (not isinstance(value, Decimal) or not value.is_finite()):
                raise ValueError("macro evidence requires finite Decimals or missing values")
        for buying, selling in (
            (self.usd_buying, self.usd_selling),
            (self.eur_buying, self.eur_selling),
        ):
            if (buying is not None and buying <= 0) or (selling is not None and selling <= 0):
                raise ValueError("FX quotes must be positive")
            if buying is not None and selling is not None and selling < buying:
                raise ValueError("FX selling quote must not precede buying quote")


@dataclass(frozen=True)
class MacroEntryDecision:
    decision_at: datetime
    status: str
    reason: str
    usd_spread_fraction: Decimal | None = None
    eur_spread_fraction: Decimal | None = None
    failed_checks: tuple[str, ...] = ()
    point_in_time_eligible: bool = False
    warnings: tuple[str, ...] = (
        "experimental_macro_ceilings_not_universal_or_optimized_rules",
        "indicative_FX_spreads_not_execution_costs",
        "source_availability_and_vintages_unverified",
        "no_causal_stock_forecast_or_investment_advice",
    )


def evaluate_macro_entry(
    evidence: MacroEntryEvidence, config: MacroEntryConfig, *, descriptive: bool = False
) -> MacroEntryDecision:
    if not descriptive:
        return MacroEntryDecision(
            evidence.as_of, "unknown", "historical_macro_eligibility_unverified"
        )
    values = (
        evidence.usd_buying,
        evidence.usd_selling,
        evidence.eur_buying,
        evidence.eur_selling,
        evidence.cbrt_percent,
        evidence.fed_upper_percent,
        evidence.cpi_yoy_percent,
    )
    if any(value is None for value in values):
        return MacroEntryDecision(evidence.as_of, "unknown", "required_macro_component_unavailable")
    usd_buy, usd_sell, eur_buy, eur_sell, cbrt, fed, cpi = values
    assert (
        usd_buy is not None
        and usd_sell is not None
        and eur_buy is not None
        and eur_sell is not None
    )
    assert cbrt is not None and fed is not None and cpi is not None
    with financial_arithmetic():
        usd = usd_sell / usd_buy - 1
        eur = eur_sell / eur_buy - 1
        checks = (
            ("USD_spread", usd <= config.max_fx_spread_fraction),
            ("EUR_spread", eur <= config.max_fx_spread_fraction),
            ("CBRT_repo", cbrt <= config.max_cbrt_percent),
            ("Fed_upper", fed <= config.max_fed_upper_percent),
            ("CPI_yoy", cpi <= config.max_cpi_yoy_percent),
        )
    failed = tuple(name for name, passed in checks if not passed)
    return MacroEntryDecision(
        evidence.as_of,
        "fail" if failed else "pass",
        "macro_ceilings_exceeded" if failed else "macro_ceilings_satisfied",
        usd,
        eur,
        failed,
    )

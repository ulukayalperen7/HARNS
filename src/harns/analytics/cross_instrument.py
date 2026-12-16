"""Generic cross-instrument event and correlation-regime analytics."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from statistics import median

from harns.analytics.arithmetic import financial_arithmetic
from harns.domain.prices import PriceBar
from harns.domain.reference import calendar_date


def _round_decimal(value: Decimal, places: int) -> Decimal:
    quant = Decimal(10) ** (-places)
    return value.quantize(quant, rounding=ROUND_HALF_UP)


def _pct_1dp(fraction: Decimal | None) -> str | None:
    if fraction is None:
        return None
    return f"{_round_decimal(fraction * Decimal(100), 1):.1f}"


def _quantile(sorted_values: Sequence[Decimal], q: Decimal) -> Decimal:
    n = len(sorted_values)
    if n == 1:
        return sorted_values[0]
    pos = q * Decimal(n - 1)
    lo = int(pos)
    hi = min(lo + 1, n - 1)
    frac = pos - Decimal(lo)
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * frac


def _betacf(a: float, b: float, x: float) -> float:
    """Continued fraction evaluation for regularized incomplete beta (Lentz method)."""
    max_iter = 200
    eps = 3.0e-12
    fpmin = 1.0e-30
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < fpmin:
        d = fpmin
    d = 1.0 / d
    h = d
    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def _regularized_incomplete_beta(a: float, b: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(
        math.lgamma(a + b)
        - math.lgamma(a)
        - math.lgamma(b)
        + a * math.log(x)
        + b * math.log(1.0 - x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def student_t_two_sided_p(t_stat: float, df: float) -> float:
    """Exact two-sided Student-t p-value using regularized incomplete beta."""
    if df <= 0.0 or not math.isfinite(t_stat):
        return 1.0
    x = df / (df + t_stat * t_stat)
    return max(0.0, min(1.0, _regularized_incomplete_beta(0.5 * df, 0.5, x)))


def normal_two_sided_p(z_stat: float) -> float:
    if not math.isfinite(z_stat):
        return 1.0
    return max(0.0, min(1.0, math.erfc(abs(z_stat) / math.sqrt(2.0))))


def exact_binomial_two_sided_p(positives: int, total: int, *, ties: int = 0) -> float:
    """Two-sided fair-binomial tail conditional on the number of nonzero signs."""
    if not 0 <= ties <= total or not 0 <= positives <= total - ties:
        raise ValueError("invalid sign counts")
    n = total - ties
    k = min(positives, n - positives)
    if k == n // 2:
        return 1.0
    # Keep the numerator and denominator exact until the final floating-point division.
    term = tail = 1
    for i in range(1, k + 1):
        term = term * (n - i + 1) // i
        tail += term
    return (2 * tail) / (1 << n)


def _newey_west_hac_test(
    values: Sequence[float], benchmark_mean: float, max_lag: int
) -> tuple[float | None, float | None]:
    """Newey-West Bartlett HAC t-statistic and two-sided t p-value (df=n-1) for excess mean."""
    n = len(values)
    if n < 3:
        return None, None
    excess = [v - benchmark_mean for v in values]
    mean_ex = sum(excess) / n
    centered = [x - mean_ex for x in excess]
    gamma0 = sum(c * c for c in centered) / n
    lag = min(max(0, max_lag), n - 1)
    long_run_var = gamma0
    for k in range(1, lag + 1):
        weight = 1.0 - k / (lag + 1.0)
        gamma_k = sum(centered[t] * centered[t - k] for t in range(k, n)) / n
        long_run_var += 2.0 * weight * gamma_k
    if long_run_var <= 0.0:
        return None, None
    # Finite-sample scaling n / (n - 1)
    se = math.sqrt((long_run_var * (n / (n - 1.0))) / n)
    if se <= 0.0:
        return None, None
    t_stat = mean_ex / se
    return t_stat, student_t_two_sided_p(t_stat, float(n - 1))


def _welch_two_sample_t(
    sample: Sequence[float], baseline: Sequence[float]
) -> tuple[float | None, float | None, float | None]:
    n1, n2 = len(sample), len(baseline)
    if n1 < 2 or n2 < 2:
        return None, None, None
    m1 = sum(sample) / n1
    m2 = sum(baseline) / n2
    v1 = sum((x - m1) ** 2 for x in sample) / (n1 - 1)
    v2 = sum((x - m2) ** 2 for x in baseline) / (n2 - 1)
    denom = v1 / n1 + v2 / n2
    if denom <= 0.0:
        return None, None, None
    t_stat = (m1 - m2) / math.sqrt(denom)
    num = denom * denom
    df_denom = ((v1 / n1) ** 2) / (n1 - 1) + ((v2 / n2) ** 2) / (n2 - 1)
    df = num / df_denom if df_denom > 0.0 else float(min(n1, n2) - 1)
    return t_stat, df, student_t_two_sided_p(t_stat, df)


def _one_sample_t(
    sample: Sequence[float], benchmark_mean: float
) -> tuple[float | None, float | None]:
    n = len(sample)
    if n < 2:
        return None, None
    m = sum(sample) / n
    var = sum((x - m) ** 2 for x in sample) / (n - 1)
    if var <= 0.0:
        return None, None
    se = math.sqrt(var / n)
    t_stat = (m - benchmark_mean) / se
    return t_stat, student_t_two_sided_p(t_stat, float(n - 1))


def _pearson(xs: Sequence[float], ys: Sequence[float]) -> float | None:
    n = len(xs)
    if n < 3 or len(ys) != n:
        return None
    mx = sum(xs) / n
    my = sum(ys) / n
    dx = [x - mx for x in xs]
    dy = [y - my for y in ys]
    sx = math.sqrt(sum(v * v for v in dx))
    sy = math.sqrt(sum(v * v for v in dy))
    if sx <= 0.0 or sy <= 0.0:
        return None
    r = sum(a * b for a, b in zip(dx, dy, strict=True)) / (sx * sy)
    return max(-1.0, min(1.0, r))


def _ranks(values: Sequence[float]) -> list[float]:
    indexed = sorted(enumerate(values), key=lambda item: item[1])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(indexed):
        j = i
        while j + 1 < len(indexed) and indexed[j + 1][1] == indexed[i][1]:
            j += 1
        avg_rank = 0.5 * (i + j) + 1.0
        for k in range(i, j + 1):
            ranks[indexed[k][0]] = avg_rank
        i = j + 1
    return ranks


def _spearman(xs: Sequence[float], ys: Sequence[float]) -> float | None:
    if len(xs) < 3 or len(ys) != len(xs):
        return None
    return _pearson(_ranks(xs), _ranks(ys))


def _fisher_ci95(r: float | None, n: int) -> tuple[float | None, float | None]:
    if r is None or n <= 3 or abs(r) >= 1.0:
        return None, None
    z = math.atanh(r)
    se = 1.0 / math.sqrt(n - 3)
    return math.tanh(z - 1.959963984540054 * se), math.tanh(z + 1.959963984540054 * se)


@dataclass(frozen=True)
class LeadLagEventConfig:
    start: date
    as_of: date
    trigger_lookback: int = 5
    trigger_threshold: Decimal = Decimal("0.08")
    trigger_direction: str = "above"
    forward_horizon: int = 5

    def __post_init__(self) -> None:
        calendar_date(self.start)
        calendar_date(self.as_of)
        if self.start >= self.as_of:
            raise ValueError("start must precede as_of")
        if type(self.trigger_lookback) is not int or not 1 <= self.trigger_lookback <= 60:
            raise ValueError("trigger_lookback must be an integer between 1 and 60")
        if type(self.forward_horizon) is not int or not 1 <= self.forward_horizon <= 60:
            raise ValueError("forward_horizon must be an integer between 1 and 60")
        if not self.trigger_threshold.is_finite():
            raise ValueError("trigger_threshold must be finite")
        if self.trigger_direction not in {"above", "below"}:
            raise ValueError("trigger_direction must be above or below")


@dataclass(frozen=True)
class LeadLagEventRecord:
    session_index: int
    lookback_start: date
    event_date: date
    forward_start: date
    forward_end: date
    trigger_return: Decimal
    target_forward_return: Decimal
    target_next_open_return: Decimal | None
    non_overlapping: bool


@dataclass(frozen=True)
class EventCohortSummary:
    cohort: str
    event_count: int
    overlapping_pairs: int
    mean_return: Decimal | None
    median_return: Decimal | None
    std_dev: Decimal | None
    min_return: Decimal | None
    max_return: Decimal | None
    q25_return: Decimal | None
    q75_return: Decimal | None
    positive_count: int
    negative_count: int
    zero_count: int
    positive_ratio: Decimal | None
    next_open_mean_return: Decimal | None
    mean_pct_1dp: str | None
    median_pct_1dp: str | None
    min_pct_1dp: str | None
    max_pct_1dp: str | None
    positive_ratio_pct_1dp: str | None
    next_open_mean_pct_1dp: str | None


@dataclass(frozen=True)
class LeadLagSignificance:
    non_overlapping_n: int
    unconditional_n: int
    non_overlapping_excess_mean: Decimal | None
    non_overlapping_excess_pct_1dp: str | None
    non_overlapping_one_sample_t: Decimal | None
    non_overlapping_one_sample_df: int | None
    non_overlapping_one_sample_p: Decimal | None
    welch_t_vs_unconditional: Decimal | None
    welch_df: Decimal | None
    welch_p_two_sided: Decimal | None
    non_overlapping_sign_test_p: Decimal | None
    overlapping_hac_lag: int | None
    overlapping_hac_t: Decimal | None
    overlapping_hac_df: int | None
    overlapping_hac_p_two_sided: Decimal | None
    significant_at_5pct: bool | None
    small_sample_flag: bool


@dataclass(frozen=True)
class LeadLagEventResult:
    trigger_symbol: str
    target_symbol: str
    forward_window_label: str
    scheduled_sessions: int
    missing_trigger_sessions: tuple[date, ...]
    missing_target_sessions: tuple[date, ...]
    skipped_missing_trigger_lookback: int
    skipped_missing_target_forward: int
    censored_at_cutoff: int
    overlapping_summary: EventCohortSummary
    non_overlapping_summary: EventCohortSummary
    unconditional_count: int
    unconditional_mean: Decimal | None
    unconditional_median: Decimal | None
    unconditional_std_dev: Decimal | None
    unconditional_positive_ratio: Decimal | None
    unconditional_mean_pct_1dp: str | None
    unconditional_median_pct_1dp: str | None
    unconditional_positive_ratio_pct_1dp: str | None
    significance: LeadLagSignificance
    events: tuple[LeadLagEventRecord, ...]


def _summarize_cohort(
    cohort: str, events: Sequence[LeadLagEventRecord], horizon: int
) -> EventCohortSummary:
    if not events:
        return EventCohortSummary(
            cohort=cohort,
            event_count=0,
            overlapping_pairs=0,
            mean_return=None,
            median_return=None,
            std_dev=None,
            min_return=None,
            max_return=None,
            q25_return=None,
            q75_return=None,
            positive_count=0,
            negative_count=0,
            zero_count=0,
            positive_ratio=None,
            next_open_mean_return=None,
            mean_pct_1dp=None,
            median_pct_1dp=None,
            min_pct_1dp=None,
            max_pct_1dp=None,
            positive_ratio_pct_1dp=None,
            next_open_mean_pct_1dp=None,
        )
    returns = [event.target_forward_return for event in events]
    sorted_rets = sorted(returns)
    n = len(returns)
    mean_ret = sum(returns, Decimal(0)) / Decimal(n)
    med_ret = Decimal(median(sorted_rets))
    if n >= 2:
        var = sum((r - mean_ret) ** 2 for r in returns) / Decimal(n - 1)
        std_ret: Decimal | None = var.sqrt()
    else:
        std_ret = None
    pos = sum(1 for r in returns if r > 0)
    neg = sum(1 for r in returns if r < 0)
    zero = n - pos - neg
    pos_ratio = Decimal(pos) / Decimal(n)
    next_opens = [
        e.target_next_open_return for e in events if e.target_next_open_return is not None
    ]
    next_open_mean = sum(next_opens, Decimal(0)) / Decimal(len(next_opens)) if next_opens else None
    overlapping_pairs = sum(
        1
        for prev, curr in zip(events, events[1:], strict=False)
        if curr.session_index - prev.session_index < horizon
    )
    return EventCohortSummary(
        cohort=cohort,
        event_count=n,
        overlapping_pairs=overlapping_pairs,
        mean_return=_round_decimal(mean_ret, 8),
        median_return=_round_decimal(med_ret, 8),
        std_dev=_round_decimal(std_ret, 8) if std_ret is not None else None,
        min_return=_round_decimal(sorted_rets[0], 8),
        max_return=_round_decimal(sorted_rets[-1], 8),
        q25_return=_round_decimal(_quantile(sorted_rets, Decimal("0.25")), 8),
        q75_return=_round_decimal(_quantile(sorted_rets, Decimal("0.75")), 8),
        positive_count=pos,
        negative_count=neg,
        zero_count=zero,
        positive_ratio=_round_decimal(pos_ratio, 8),
        next_open_mean_return=_round_decimal(next_open_mean, 8)
        if next_open_mean is not None
        else None,
        mean_pct_1dp=_pct_1dp(mean_ret),
        median_pct_1dp=_pct_1dp(med_ret),
        min_pct_1dp=_pct_1dp(sorted_rets[0]),
        max_pct_1dp=_pct_1dp(sorted_rets[-1]),
        positive_ratio_pct_1dp=_pct_1dp(pos_ratio),
        next_open_mean_pct_1dp=_pct_1dp(next_open_mean),
    )


def analyze_lead_lag_event(
    trigger_symbol: str,
    target_symbol: str,
    trigger_bars: Mapping[date, PriceBar],
    target_bars: Mapping[date, PriceBar],
    sessions: tuple[date, ...],
    config: LeadLagEventConfig,
    *,
    legacy_inference: bool = False,
) -> LeadLagEventResult:
    """Measure target forward returns (t+1..t+h) after causal trigger return events."""
    with financial_arithmetic():
        days = tuple(day for day in sessions if config.start <= day <= config.as_of)
        missing_trigger = tuple(day for day in days if day not in trigger_bars)
        missing_target = tuple(day for day in days if day not in target_bars)
        lookback = config.trigger_lookback
        horizon = config.forward_horizon

        unconditional_returns: list[Decimal] = []
        for idx in range(0, len(days) - horizon):
            d0, dh = days[idx], days[idx + horizon]
            if d0 in target_bars and dh in target_bars:
                unconditional_returns.append(target_bars[dh].close / target_bars[d0].close - 1)

        skipped_trigger = 0
        skipped_target = 0
        censored = 0
        raw_events: list[LeadLagEventRecord] = []
        next_allowed_non_overlap = -1

        for idx in range(lookback, len(days)):
            d_prev, d_curr = days[idx - lookback], days[idx]
            if d_prev not in trigger_bars or d_curr not in trigger_bars:
                skipped_trigger += 1
                continue
            trig_ret = trigger_bars[d_curr].close / trigger_bars[d_prev].close - 1
            triggered = (
                trig_ret > config.trigger_threshold
                if config.trigger_direction == "above"
                else trig_ret < config.trigger_threshold
            )
            if not triggered:
                continue
            if idx + horizon >= len(days):
                censored += 1
                continue
            d_fwd_start = days[idx + 1]
            d_fwd_end = days[idx + horizon]
            if d_curr not in target_bars or d_fwd_end not in target_bars:
                skipped_target += 1
                continue
            targ_fwd = target_bars[d_fwd_end].close / target_bars[d_curr].close - 1
            next_open_ret: Decimal | None = None
            if d_fwd_start in target_bars and target_bars[d_fwd_start].open > 0:
                next_open_ret = target_bars[d_fwd_end].close / target_bars[d_fwd_start].open - 1
            is_non_overlap = idx >= next_allowed_non_overlap
            if is_non_overlap:
                next_allowed_non_overlap = idx + horizon
            raw_events.append(
                LeadLagEventRecord(
                    session_index=idx,
                    lookback_start=d_prev,
                    event_date=d_curr,
                    forward_start=d_fwd_start,
                    forward_end=d_fwd_end,
                    trigger_return=_round_decimal(trig_ret, 8),
                    target_forward_return=_round_decimal(targ_fwd, 8),
                    target_next_open_return=_round_decimal(next_open_ret, 8)
                    if next_open_ret is not None
                    else None,
                    non_overlapping=is_non_overlap,
                )
            )

        non_overlap_events = [event for event in raw_events if event.non_overlapping]
        ov_summary = _summarize_cohort("overlapping_all", raw_events, horizon)
        no_summary = _summarize_cohort("non_overlapping", non_overlap_events, horizon)

        if unconditional_returns:
            u_n = len(unconditional_returns)
            u_mean = sum(unconditional_returns, Decimal(0)) / Decimal(u_n)
            u_med = Decimal(median(sorted(unconditional_returns)))
            u_std: Decimal | None = (
                (sum((r - u_mean) ** 2 for r in unconditional_returns) / Decimal(u_n - 1)).sqrt()
                if u_n >= 2
                else None
            )
            u_pos = Decimal(sum(1 for r in unconditional_returns if r > 0)) / Decimal(u_n)
        else:
            u_n, u_mean, u_med, u_std, u_pos = 0, None, None, None, None

        excess_mean = (
            no_summary.mean_return - u_mean
            if no_summary.mean_return is not None and u_mean is not None
            else None
        )
        # Version 1 is recomputed only to verify the original retained report.
        # Non-overlapping events still share a baseline and can be serially dependent.
        one_t: float | None = None
        one_p: float | None = None
        welch_t: float | None = None
        welch_df: float | None = None
        welch_p: float | None = None
        sign_p: float | None = None
        hac_t: float | None = None
        hac_p: float | None = None
        hac_lag: int | None = None
        sig_5pct: bool | None = None
        if legacy_inference:
            no_floats = [float(e.target_forward_return) for e in non_overlap_events]
            ov_floats = [float(e.target_forward_return) for e in raw_events]
            u_floats = [float(r) for r in unconditional_returns]
            u_mean_f = float(u_mean) if u_mean is not None else 0.0

            one_t, one_p = (
                _one_sample_t(no_floats, u_mean_f) if u_mean is not None else (None, None)
            )
            welch_t, welch_df, welch_p = _welch_two_sample_t(no_floats, u_floats)
            sign_p = (
                exact_binomial_two_sided_p(no_summary.positive_count, no_summary.event_count)
                if no_summary.event_count > 0
                else None
            )
            hac_lag = max(0, horizon - 1)
            hac_t, hac_p = (
                _newey_west_hac_test(ov_floats, u_mean_f, hac_lag)
                if u_mean is not None
                else (None, None)
            )
            sig_5pct = bool(
                (welch_p is not None and welch_p < 0.05) and (hac_p is not None and hac_p < 0.05)
            )

        def _dec(val: float | None, places: int = 6) -> Decimal | None:
            return _round_decimal(Decimal(str(val)), places) if val is not None else None

        significance = LeadLagSignificance(
            non_overlapping_n=no_summary.event_count,
            unconditional_n=u_n,
            non_overlapping_excess_mean=_round_decimal(excess_mean, 8)
            if excess_mean is not None
            else None,
            non_overlapping_excess_pct_1dp=_pct_1dp(excess_mean),
            non_overlapping_one_sample_t=_dec(one_t, 4),
            non_overlapping_one_sample_df=(no_summary.event_count - 1)
            if legacy_inference and no_summary.event_count >= 2
            else None,
            non_overlapping_one_sample_p=_dec(one_p, 4),
            welch_t_vs_unconditional=_dec(welch_t, 4),
            welch_df=_dec(welch_df, 2),
            welch_p_two_sided=_dec(welch_p, 4),
            non_overlapping_sign_test_p=_dec(sign_p, 4),
            overlapping_hac_lag=hac_lag,
            overlapping_hac_t=_dec(hac_t, 4),
            overlapping_hac_df=(ov_summary.event_count - 1)
            if legacy_inference and ov_summary.event_count >= 2
            else None,
            overlapping_hac_p_two_sided=_dec(hac_p, 4),
            significant_at_5pct=sig_5pct,
            small_sample_flag=no_summary.event_count < 30,
        )

        return LeadLagEventResult(
            trigger_symbol=trigger_symbol,
            target_symbol=target_symbol,
            forward_window_label=f"t+1..t+{horizon}",
            scheduled_sessions=len(days),
            missing_trigger_sessions=missing_trigger,
            missing_target_sessions=missing_target,
            skipped_missing_trigger_lookback=skipped_trigger,
            skipped_missing_target_forward=skipped_target,
            censored_at_cutoff=censored,
            overlapping_summary=ov_summary,
            non_overlapping_summary=no_summary,
            unconditional_count=u_n,
            unconditional_mean=_round_decimal(u_mean, 8) if u_mean is not None else None,
            unconditional_median=_round_decimal(u_med, 8) if u_med is not None else None,
            unconditional_std_dev=_round_decimal(u_std, 8) if u_std is not None else None,
            unconditional_positive_ratio=_round_decimal(u_pos, 8) if u_pos is not None else None,
            unconditional_mean_pct_1dp=_pct_1dp(u_mean),
            unconditional_median_pct_1dp=_pct_1dp(u_med),
            unconditional_positive_ratio_pct_1dp=_pct_1dp(u_pos),
            significance=significance,
            events=tuple(raw_events),
        )


@dataclass(frozen=True)
class PairCorrelationRegimeConfig:
    start: date
    split: date
    as_of: date
    frequency: str = "weekly"

    def __post_init__(self) -> None:
        calendar_date(self.start)
        calendar_date(self.split)
        calendar_date(self.as_of)
        if not self.start < self.split < self.as_of:
            raise ValueError("require start < split < as_of")
        if self.frequency not in {"weekly", "daily"}:
            raise ValueError("frequency must be weekly or daily")


@dataclass(frozen=True)
class RegimeCorrelationStats:
    regime: str
    sample_size: int
    first_period_end: date | None
    last_period_end: date | None
    pearson_r: Decimal | None
    spearman_rho: Decimal | None
    pearson_ci95_low: Decimal | None
    pearson_ci95_high: Decimal | None
    same_sign_ratio: Decimal | None
    same_sign_ratio_pct_1dp: str | None


@dataclass(frozen=True)
class InstrumentPeriodPerformance:
    symbol: str
    pre_split_start: date | None
    pre_split_end: date | None
    pre_split_return: Decimal | None
    pre_split_return_pct_1dp: str | None
    post_split_start: date | None
    post_split_end: date | None
    post_split_return: Decimal | None
    post_split_return_pct_1dp: str | None
    full_period_return: Decimal | None
    full_period_return_pct_1dp: str | None
    post_split_peak_date: date | None
    post_split_peak_close: Decimal | None
    post_split_trough_date: date | None
    post_split_trough_close: Decimal | None
    post_split_max_drawdown: Decimal | None
    post_split_max_drawdown_pct_1dp: str | None


@dataclass(frozen=True)
class PairCorrelationRegimeResult:
    symbol_a: str
    symbol_b: str
    frequency: str
    split_date: date
    scheduled_sessions: int
    missing_a_sessions: tuple[date, ...]
    missing_b_sessions: tuple[date, ...]
    missing_period_labels: tuple[str, ...]
    full_regime: RegimeCorrelationStats
    before_regime: RegimeCorrelationStats
    after_regime: RegimeCorrelationStats
    pearson_delta: Decimal | None
    spearman_delta: Decimal | None
    fisher_z: Decimal | None
    fisher_p_two_sided: Decimal | None
    statistically_significant_at_5pct: bool
    weakened_statistically: bool
    instrument_a_performance: InstrumentPeriodPerformance
    instrument_b_performance: InstrumentPeriodPerformance
    post_split_return_divergence: Decimal | None
    post_split_return_divergence_pct_1dp: str | None


def _regime_stats(
    regime: str, rows: Sequence[tuple[date, Decimal, Decimal]]
) -> RegimeCorrelationStats:
    if not rows:
        return RegimeCorrelationStats(
            regime=regime,
            sample_size=0,
            first_period_end=None,
            last_period_end=None,
            pearson_r=None,
            spearman_rho=None,
            pearson_ci95_low=None,
            pearson_ci95_high=None,
            same_sign_ratio=None,
            same_sign_ratio_pct_1dp=None,
        )
    xs = [float(a) for _, a, _ in rows]
    ys = [float(b) for _, _, b in rows]
    n = len(rows)
    r = _pearson(xs, ys)
    rho = _spearman(xs, ys)
    ci_lo, ci_hi = _fisher_ci95(r, n)
    same = sum(
        1 for _, a, b in rows if (a > 0 and b > 0) or (a < 0 and b < 0) or (a == 0 and b == 0)
    )
    same_ratio = Decimal(same) / Decimal(n)

    def _dec(v: float | None) -> Decimal | None:
        return _round_decimal(Decimal(str(v)), 4) if v is not None else None

    return RegimeCorrelationStats(
        regime=regime,
        sample_size=n,
        first_period_end=rows[0][0],
        last_period_end=rows[-1][0],
        pearson_r=_dec(r),
        spearman_rho=_dec(rho),
        pearson_ci95_low=_dec(ci_lo),
        pearson_ci95_high=_dec(ci_hi),
        same_sign_ratio=_round_decimal(same_ratio, 4),
        same_sign_ratio_pct_1dp=_pct_1dp(same_ratio),
    )


def _instrument_performance(
    symbol: str,
    bars: Mapping[date, PriceBar],
    days: tuple[date, ...],
    split: date,
) -> InstrumentPeriodPerformance:
    observed = [day for day in days if day in bars]
    pre_days = [day for day in observed if day <= split]
    post_days = [day for day in observed if day > split]

    pre_start = pre_days[0] if pre_days else None
    pre_end = pre_days[-1] if pre_days else None
    pre_ret = (
        bars[pre_end].close / bars[pre_start].close - 1
        if pre_start is not None and pre_end is not None and pre_start != pre_end
        else None
    )

    # Anchor post-split return at the last pre-split close if present, else first post-split close
    post_anchor = pre_end if pre_end is not None else (post_days[0] if post_days else None)
    post_end = post_days[-1] if post_days else None
    post_ret = (
        bars[post_end].close / bars[post_anchor].close - 1
        if post_anchor is not None and post_end is not None and post_anchor != post_end
        else None
    )

    full_ret = (
        bars[observed[-1]].close / bars[observed[0]].close - 1 if len(observed) >= 2 else None
    )

    # Max closing drawdown across [post_anchor .. post_end]
    dd_days = ([post_anchor] if post_anchor is not None else []) + [
        d for d in post_days if d != post_anchor
    ]
    peak_day: date | None = None
    peak_close: Decimal | None = None
    best_peak_day: date | None = None
    best_peak_close: Decimal | None = None
    best_trough_day: date | None = None
    best_trough_close: Decimal | None = None
    max_dd: Decimal | None = None
    for d in dd_days:
        close = bars[d].close
        if peak_close is None or close > peak_close:
            peak_close = close
            peak_day = d
        dd = close / peak_close - 1
        if max_dd is None or dd < max_dd:
            max_dd = dd
            best_peak_day = peak_day
            best_peak_close = peak_close
            best_trough_day = d
            best_trough_close = close

    return InstrumentPeriodPerformance(
        symbol=symbol,
        pre_split_start=pre_start,
        pre_split_end=pre_end,
        pre_split_return=_round_decimal(pre_ret, 8) if pre_ret is not None else None,
        pre_split_return_pct_1dp=_pct_1dp(pre_ret),
        post_split_start=post_anchor,
        post_split_end=post_end,
        post_split_return=_round_decimal(post_ret, 8) if post_ret is not None else None,
        post_split_return_pct_1dp=_pct_1dp(post_ret),
        full_period_return=_round_decimal(full_ret, 8) if full_ret is not None else None,
        full_period_return_pct_1dp=_pct_1dp(full_ret),
        post_split_peak_date=best_peak_day,
        post_split_peak_close=_round_decimal(best_peak_close, 4)
        if best_peak_close is not None
        else None,
        post_split_trough_date=best_trough_day,
        post_split_trough_close=_round_decimal(best_trough_close, 4)
        if best_trough_close is not None
        else None,
        post_split_max_drawdown=_round_decimal(max_dd, 8) if max_dd is not None else None,
        post_split_max_drawdown_pct_1dp=_pct_1dp(max_dd),
    )


def analyze_pair_correlation_regime(
    symbol_a: str,
    symbol_b: str,
    bars_a: Mapping[date, PriceBar],
    bars_b: Mapping[date, PriceBar],
    sessions: tuple[date, ...],
    config: PairCorrelationRegimeConfig,
) -> PairCorrelationRegimeResult:
    """Measure periodic return correlation before vs after a regime split plus period returns."""
    with financial_arithmetic():
        days = tuple(day for day in sessions if config.start <= day <= config.as_of)
        missing_a = tuple(day for day in days if day not in bars_a)
        missing_b = tuple(day for day in days if day not in bars_b)

        missing_periods: list[str] = []
        period_returns: list[tuple[date, Decimal, Decimal]] = []

        if config.frequency == "weekly":
            week_last_scheduled: dict[tuple[int, int], date] = {}
            for day in days:
                iso = day.isocalendar()
                week_last_scheduled[(iso.year, iso.week)] = day
            ordered_weeks = sorted(week_last_scheduled.items())
            prev_valid: date | None = None
            for (yr, wk), last_day in ordered_weeks:
                if last_day in bars_a and last_day in bars_b:
                    if prev_valid is not None:
                        ret_a = bars_a[last_day].close / bars_a[prev_valid].close - 1
                        ret_b = bars_b[last_day].close / bars_b[prev_valid].close - 1
                        period_returns.append((last_day, ret_a, ret_b))
                    prev_valid = last_day
                else:
                    missing_periods.append(f"{yr}-W{wk:02d} ({last_day.isoformat()})")
                    prev_valid = None
        else:
            for prev_d, curr_d in zip(days, days[1:], strict=False):
                if prev_d in bars_a and curr_d in bars_a and prev_d in bars_b and curr_d in bars_b:
                    ret_a = bars_a[curr_d].close / bars_a[prev_d].close - 1
                    ret_b = bars_b[curr_d].close / bars_b[prev_d].close - 1
                    period_returns.append((curr_d, ret_a, ret_b))
                else:
                    missing_periods.append(curr_d.isoformat())

        before_rows = [row for row in period_returns if row[0] <= config.split]
        after_rows = [row for row in period_returns if row[0] > config.split]

        full_stats = _regime_stats("full", period_returns)
        before_stats = _regime_stats("before_split", before_rows)
        after_stats = _regime_stats("after_split", after_rows)

        pearson_delta: Decimal | None = None
        spearman_delta: Decimal | None = None
        fisher_z: Decimal | None = None
        fisher_p: Decimal | None = None
        if before_stats.pearson_r is not None and after_stats.pearson_r is not None:
            pearson_delta = _round_decimal(after_stats.pearson_r - before_stats.pearson_r, 4)
            if (
                before_stats.sample_size > 3
                and after_stats.sample_size > 3
                and abs(float(before_stats.pearson_r)) < 1.0
                and abs(float(after_stats.pearson_r)) < 1.0
            ):
                z1 = math.atanh(float(before_stats.pearson_r))
                z2 = math.atanh(float(after_stats.pearson_r))
                se = math.sqrt(
                    1.0 / (before_stats.sample_size - 3) + 1.0 / (after_stats.sample_size - 3)
                )
                z_val = (z2 - z1) / se
                p_val = normal_two_sided_p(z_val)
                fisher_z = _round_decimal(Decimal(str(z_val)), 4)
                fisher_p = _round_decimal(Decimal(str(p_val)), 4)
        if before_stats.spearman_rho is not None and after_stats.spearman_rho is not None:
            spearman_delta = _round_decimal(after_stats.spearman_rho - before_stats.spearman_rho, 4)

        sig_5pct = bool(fisher_p is not None and fisher_p < Decimal("0.05"))
        weakened_sig = bool(sig_5pct and pearson_delta is not None and pearson_delta < Decimal(0))

        perf_a = _instrument_performance(symbol_a, bars_a, days, config.split)
        perf_b = _instrument_performance(symbol_b, bars_b, days, config.split)
        divergence = (
            perf_a.post_split_return - perf_b.post_split_return
            if perf_a.post_split_return is not None and perf_b.post_split_return is not None
            else None
        )

        return PairCorrelationRegimeResult(
            symbol_a=symbol_a,
            symbol_b=symbol_b,
            frequency=config.frequency,
            split_date=config.split,
            scheduled_sessions=len(days),
            missing_a_sessions=missing_a,
            missing_b_sessions=missing_b,
            missing_period_labels=tuple(missing_periods),
            full_regime=full_stats,
            before_regime=before_stats,
            after_regime=after_stats,
            pearson_delta=pearson_delta,
            spearman_delta=spearman_delta,
            fisher_z=fisher_z,
            fisher_p_two_sided=fisher_p,
            statistically_significant_at_5pct=sig_5pct,
            weakened_statistically=weakened_sig,
            instrument_a_performance=perf_a,
            instrument_b_performance=perf_b,
            post_split_return_divergence=_round_decimal(divergence, 8)
            if divergence is not None
            else None,
            post_split_return_divergence_pct_1dp=_pct_1dp(divergence),
        )

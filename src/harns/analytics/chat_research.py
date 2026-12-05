"""Deterministic daily research measurements over a verified price window."""

from datetime import date
from decimal import Decimal
from statistics import mean, median

from harns.analytics.backtest import DailyBacktestResult, run_buy_and_hold, run_daily_backtest
from harns.analytics.indicators import IndicatorPoint
from harns.analytics.performance import (
    PerformanceConfig,
    PerformanceInput,
    PerformanceResult,
    measure_performance,
)
from harns.domain.prices import PriceBar
from harns.domain.strategies import CloseSignal, DailyBacktestConfig


def pct(value: Decimal | None) -> str:
    return "—" if value is None else f"{value:.2%}"


def advance(bars: dict[date, PriceBar], days: tuple[date, ...], i: int, n: int) -> Decimal | None:
    if n < 1 or i < 0 or i + n >= len(days) or any(day not in bars for day in days[i : i + n + 1]):
        return None
    base, end = bars.get(days[i]), bars.get(days[i + n])
    return end.close / base.close - 1 if base and end else None


def period_return(bars: list[PriceBar]) -> tuple[Decimal, Decimal, Decimal, date, date, date]:
    peak = bars[0]
    drawdown_peak = trough = peak
    maximum = Decimal(0)
    wealth = Decimal(1)
    for previous, bar in zip(bars, bars[1:], strict=False):
        if bar.close > peak.close:
            peak = bar
        decline = bar.close / peak.close - 1
        if decline < maximum:
            maximum, drawdown_peak, trough = decline, peak, bar
        wealth *= (bar.close + (bar.dividend or Decimal(0))) / previous.close
    return (
        bars[-1].close / bars[0].close - 1,
        wealth - 1,
        maximum,
        drawdown_peak.session_date,
        trough.session_date,
        peak.session_date,
    )


def divergence(
    points: tuple[IndicatorPoint, ...],
    bars: dict[date, PriceBar],
    days: tuple[date, ...],
    start: date,
) -> list[str]:
    pivots = []
    for i in range(3, len(points) - 3):
        window = [bars.get(d) for d in days[i - 3 : i + 4]]
        bar = bars.get(days[i])
        if (
            bar is not None
            and points[i].rsi is not None
            and all(item is not None and (item is bar or bar.high > item.high) for item in window)
        ):
            pivots.append(i)
    rows = []
    for left, right in zip(pivots, pivots[1:], strict=False):
        a, b = points[left], points[right]
        if b.session_date < start or not 5 <= right - left <= 60:
            continue
        assert a.rsi is not None and b.rsi is not None
        if bars[days[right]].high >= bars[days[left]].high and a.rsi - b.rsi >= 3:
            confirmed = right + 3
            rows.append(
                f"| {days[left]} → {days[right]} | {bars[days[left]].high:.2f} → "
                f"{bars[days[right]].high:.2f} | {a.rsi:.2f} → {b.rsi:.2f} | "
                f"{days[confirmed]} | {pct(advance(bars, days, confirmed, 20))} |"
            )
    return rows


def squeeze(
    points: tuple[IndicatorPoint, ...],
    bars: dict[date, PriceBar],
    days: tuple[date, ...],
    start: date,
) -> list[str]:
    widths = {
        i: (p.bb_upper - p.bb_lower) / p.bb_middle
        for i, p in enumerate(points)
        if p.session_date >= start
        and p.bb_upper is not None
        and p.bb_lower is not None
        and p.bb_middle
    }
    if not widths:
        return []
    threshold = sorted(widths.values())[(len(widths) - 1) // 10]
    groups: list[list[int]] = []
    for i, width in widths.items():
        if width > threshold:
            continue
        if groups and groups[-1][-1] + 1 == i:
            groups[-1].append(i)
        else:
            groups.append([i])
    rows = []
    for group in sorted(groups, key=lambda g: min(widths[i] for i in g))[:5]:
        bottom = min(group, key=widths.__getitem__)
        breakout = (
            "20 seansta kırılım görülmedi"
            if group[-1] + 20 < len(days)
            else "İzleme penceresi eksik"
        )
        change = None
        for i in range(group[-1] + 1, min(len(days), group[-1] + 21)):
            p, bar = points[i], bars.get(days[i])
            if not bar or p.bb_upper is None or p.bb_lower is None:
                continue
            direction = 1 if bar.close > p.bb_upper else -1 if bar.close < p.bb_lower else 0
            if not direction:
                continue
            retraced = any(
                (next_bar := bars.get(days[j])) is not None
                and (lower := points[j].bb_lower) is not None
                and (upper := points[j].bb_upper) is not None
                and lower <= next_bar.close <= upper
                for j in range(i + 1, min(len(days), i + 4))
            )
            status = (
                "banda döndü"
                if retraced
                else "izleme eksik"
                if i + 3 >= len(days)
                else "banda dönmedi"
            )
            breakout = f"{days[i]} {'yukarı' if direction > 0 else 'aşağı'} · {status}"
            change = advance(bars, days, i, 20)
            break
        rows.append(
            f"| {days[group[0]]} – {days[group[-1]]} | {pct(widths[bottom])} | {breakout} | "
            f"{pct(change)} |"
        )
    return rows


def regime_summary(
    bars: dict[date, PriceBar],
    days: tuple[date, ...],
    points: tuple[IndicatorPoint, ...],
    start: date,
    end: date,
) -> tuple[str, tuple[Decimal | None, ...]]:
    indices = [
        i
        for i, p in enumerate(points)
        if start <= p.session_date <= end
        and p.bb_lower is not None
        and bars[p.session_date].low <= p.bb_lower
    ]
    format_horizon: list[str] = []
    win_rates = []
    for n in (5, 10):
        returns = [
            value
            for i in indices
            if i + n < len(days)
            and days[i + n] <= end
            and (value := advance(bars, days, i, n)) is not None
        ]
        win_rate = Decimal(sum(v > 0 for v in returns)) / len(returns) if returns else None
        win_rates.append(win_rate)
        format_horizon.extend(
            (
                str(len(returns)),
                pct(mean(returns) if returns else None),
                pct(median(returns) if returns else None),
                pct(win_rate),
            )
        )
    return f"| {start} – {end} | {len(indices)} | " + " | ".join(format_horizon) + " |", tuple(
        win_rates
    )


def simulate(
    bars: dict[date, PriceBar],
    days: tuple[date, ...],
    points: tuple[IndicatorPoint, ...],
    start: date,
    end: date,
    *,
    hold: int | None,
    entry_rsi: Decimal,
    cost: Decimal,
) -> tuple[tuple[PerformanceResult, PerformanceResult, DailyBacktestResult] | None, str | None]:
    """One position and next-open fills in independently reset chronological samples."""
    # Stop the simulation at the first missing bar. A later open could change fills.
    window = tuple(day for day in days if start <= day <= end)
    missing = [day for day in window if day not in bars]
    if missing:
        return None, ", ".join(str(day) for day in missing[:8])
    signals = {}
    exit_index = None
    prev = None
    for i, p in enumerate(points):
        bar = bars.get(p.session_date)
        within = start <= p.session_date <= end
        if within and exit_index == i:
            signals[p.session_date] = CloseSignal(exit=True)
            exit_index = None
        elif within and bar and p.rsi is not None and p.bb_middle is not None:
            if hold is not None:
                if (
                    (
                        exit_index is None
                        and p.bb_lower is not None
                        and bar.close < p.bb_lower
                        and p.rsi < entry_rsi
                    )
                    and i + hold + 1 < len(days)
                    and days[i + hold + 1] <= end
                ):
                    signals[p.session_date] = CloseSignal(enter=True)
                    exit_index = i + hold
            elif prev is not None:
                previous_rsi, previous_close, previous_middle = prev
                if previous_close >= previous_middle and bar.close < p.bb_middle:
                    signals[p.session_date] = CloseSignal(exit=True)
                elif previous_rsi <= entry_rsi < p.rsi:
                    signals[p.session_date] = CloseSignal(enter=True)
        prev = (
            (p.rsi, bar.close, p.bb_middle)
            if bar and p.rsi is not None and p.bb_middle is not None
            else None
        )
    config = DailyBacktestConfig(start, end, Decimal(10000), cost, Decimal(0), None)
    strategy = run_daily_backtest(bars, signals, days, config)
    benchmark = run_buy_and_hold(bars, days, config)

    def metrics(result: DailyBacktestResult) -> PerformanceResult:
        assert result.equity is not None and result.fills is not None and result.trades is not None
        return measure_performance(
            PerformanceInput(
                config.initial_cash,
                tuple(p.equity for p in result.equity),
                tuple(p.quantity for p in result.equity),
                tuple(t.pnl for t in result.trades),
                tuple(t.return_fraction for t in result.trades),
                tuple(f.commission for f in result.fills),
            ),
            PerformanceConfig(252, Decimal(0)),
        )

    return (metrics(strategy), metrics(benchmark), strategy), None

"""Read exact net equity, closed trades and fees from a reproduced ledger."""

from decimal import Decimal

from harns.analytics.performance import PerformanceInput
from harns.application.verification import require_decimal, require_fields


def performance_ledger(raw: object, initial: Decimal) -> PerformanceInput | None:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ValueError("backtest ledger must be an object")
    if raw.get("status") != "complete":
        return None
    equity, trades, fills = raw.get("equity"), raw.get("trades"), raw.get("fills")
    if not all(isinstance(rows, list) for rows in (equity, trades, fills)):
        raise ValueError("complete backtest ledger vectors required")
    assert isinstance(equity, list) and isinstance(trades, list) and isinstance(fills, list)
    quantities = []
    marks = []
    for row in equity:
        fields = require_fields(row, {"session_date", "cash", "quantity", "close", "equity"})
        quantity = fields["quantity"]
        if type(quantity) is not int:
            raise ValueError("integer closing quantity required")
        quantities.append(quantity)
        marks.append(require_decimal(fields["equity"]))
    pnls, returns, commissions = [], [], []
    for raw_trade in trades:
        trade = require_fields(raw_trade, {"entry", "exit", "pnl", "return_fraction"})
        pnls.append(require_decimal(trade["pnl"]))
        returns.append(require_decimal(trade["return_fraction"]))
    for fill in fills:
        if not isinstance(fill, dict):
            raise ValueError("fill object required")
        commissions.append(require_decimal(fill.get("commission")))
    return PerformanceInput(
        initial,
        tuple(marks),
        tuple(quantities),
        tuple(pnls),
        tuple(returns),
        tuple(commissions),
    )

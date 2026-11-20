"""Manual research lots, separate from prices and immutable research."""

import re
from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import UUID

from harns.domain.course_cohort import declared_course_members
from harns.storage.sqlite_connection import connect

HOLDING_LIMIT = 500


def exact_amount(raw: object, *, positive: bool) -> str:
    if not isinstance(raw, str) or not re.fullmatch(r"[0-9]{1,18}(?:\.[0-9]{1,12})?", raw):
        raise ValueError("Enter an exact decimal with up to 18 integer and 12 fractional digits.")
    if positive and Decimal(raw) <= 0:
        raise ValueError("Quantity must be positive.")
    return raw


@dataclass(frozen=True)
class ResearchHolding:
    holding_id: str
    symbol: str
    quantity: str
    acquired_on: str
    unit_cost_try: str | None

    def __post_init__(self) -> None:
        if str(UUID(self.holding_id)) != self.holding_id:
            raise ValueError("A canonical holding UUID is required.")
        if self.symbol not in {member.symbol for member in declared_course_members()}:
            raise ValueError("Select a ticker from the declared BIST study catalog.")
        exact_amount(self.quantity, positive=True)
        if date.fromisoformat(self.acquired_on).isoformat() != self.acquired_on:
            raise ValueError("Use an ISO calendar date.")
        if self.unit_cost_try is not None:
            exact_amount(self.unit_cost_try, positive=False)


class SQLiteResearchPortfolio:
    def __init__(self, path: Path) -> None:
        self._path = path

    def holdings(self) -> list[ResearchHolding]:
        with connect(self._path) as connection:
            rows = connection.execute(
                "SELECT holding_id, symbol, quantity, acquired_on, unit_cost_try "
                "FROM research_holdings WHERE removed = 0 ORDER BY acquired_on DESC, holding_id"
            ).fetchall()
        return [ResearchHolding(**dict(row)) for row in rows]

    def add(self, holding: ResearchHolding) -> None:
        values = tuple(asdict(holding).values())
        with connect(self._path, write=True) as connection:
            retained = connection.execute(
                "SELECT holding_id, symbol, quantity, acquired_on, unit_cost_try, removed "
                "FROM research_holdings WHERE holding_id = ?",
                (holding.holding_id,),
            ).fetchone()
            if retained is not None:
                if tuple(retained) == (*values, 0):
                    return
                raise ValueError(
                    "This holding request already exists or was removed. Start a new entry."
                )
            if (
                connection.execute(
                    "SELECT count(*) FROM research_holdings WHERE removed = 0"
                ).fetchone()[0]
                >= HOLDING_LIMIT
            ):
                raise ValueError(f"Remove a holding before adding more than {HOLDING_LIMIT}.")
            connection.execute(
                "INSERT INTO research_holdings "
                "(holding_id, symbol, quantity, acquired_on, unit_cost_try) VALUES (?, ?, ?, ?, ?)",
                values,
            )

    def remove(self, holding_id: str) -> None:
        with connect(self._path, write=True) as connection:
            connection.execute(
                "UPDATE research_holdings SET removed = 1 WHERE holding_id = ?", (holding_id,)
            )

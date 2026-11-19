"""Source-reported monetary observations with explicit unverified availability."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class ReportedFact:
    source_disclosure_id: int
    issuer_source_path: str
    reported_local_time: str
    statement_role: str
    statement_scope: str
    concept: str
    source_taxonomy_key: str
    source_row_index: int
    source_column_index: int
    context_column: int
    context_header: str
    period_start: date | None
    period_end: date
    period_basis: str
    raw_unit: str
    currency: str
    scale: int
    raw_text: str
    reported_value: Decimal
    value: Decimal
    accounting_basis: None = None
    published_at: None = None
    known_at: None = None
    revision_status: str = "unverified"
    point_in_time_eligible: bool = False

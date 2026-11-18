"""Lossless decimal canonical-price serialization using Parquet artifacts."""

from dataclasses import asdict
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

import pyarrow as pa  # type: ignore[import-untyped]
import pyarrow.parquet as pq  # type: ignore[import-untyped]

from harns.domain.prices import PriceBar


def encode_prices(bars: tuple[PriceBar, ...]) -> bytes:
    if not bars:
        raise ValueError("cannot encode empty price series")
    rows = [
        {key: str(value) if value is not None else None for key, value in asdict(bar).items()}
        for bar in bars
    ]
    sink = pa.BufferOutputStream()
    pq.write_table(pa.Table.from_pylist(rows), sink, compression="zstd")
    return bytes(sink.getvalue())


def decode_prices(payload: bytes) -> tuple[PriceBar, ...]:
    rows = pq.read_table(pa.BufferReader(payload)).to_pylist()
    result = []
    for row in rows:
        result.append(
            PriceBar(
                instrument_id=UUID(row["instrument_id"]),
                session_date=date.fromisoformat(row["session_date"]),
                timestamp=datetime.fromisoformat(row["timestamp"]) if row["timestamp"] else None,
                timezone=row["timezone"],
                open=Decimal(row["open"]),
                high=Decimal(row["high"]),
                low=Decimal(row["low"]),
                close=Decimal(row["close"]),
                volume=Decimal(row["volume"]) if row["volume"] is not None else None,
                currency=row["currency"],
                volume_unit=row["volume_unit"],
                basis=row["basis"],
                known_at=datetime.fromisoformat(row["known_at"]) if row["known_at"] else None,
                dividend=Decimal(row["dividend"]) if row["dividend"] is not None else None,
                split=Decimal(row["split"]) if row["split"] is not None else None,
                price_unit=row["price_unit"],
            )
        )
    return tuple(result)

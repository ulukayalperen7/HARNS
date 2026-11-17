"""Regression cases found during the Phase 1-3 engineering review."""

import json
from dataclasses import replace
from datetime import UTC, date, datetime
from uuid import UUID, uuid4

import pytest

from harns.application.acquisition import acquire
from harns.data.normalization import normalize
from harns.data.providers import Capture
from harns.data.validation import validate
from harns.domain.prices import PriceRequest
from tests.test_acquisition import NOW, Simulator, setup


@pytest.mark.parametrize("payload", [b"[null]", b"[1]", b"[[]]", b'[{"label":12}]', b"{}"])
def test_malformed_source_rows_fall_back(payload: bytes) -> None:
    registry, request = setup()

    class Malformed(Simulator):
        def fetch(self, symbol: str, request: PriceRequest, timeout: float) -> Capture:
            return replace(super().fetch(symbol, request, timeout), payload=payload)

    result = acquire(registry, request, (Malformed(), Simulator("backup")))
    assert result.capture is not None and result.capture.provider == "backup"
    assert result.attempts[0].outcome.startswith("invalid_response")
    assert result.attempts[0].capture is not None


def test_index_response_cannot_satisfy_equity_identity() -> None:
    registry, request = setup()

    class Index(Simulator):
        def fetch(self, symbol: str, request: PriceRequest, timeout: float) -> Capture:
            return replace(
                super().fetch(symbol, request, timeout),
                price_unit="index-points",
                volume_unit="provider-index-activity",
            )

    result = acquire(registry, request, (Index(), Simulator("backup")))
    assert result.attempts[0].outcome == "instrument_unit_mismatch"
    assert result.capture is not None and result.capture.provider == "backup"


def test_missing_price_diagnostic_retains_date_and_source() -> None:
    registry, request = setup()

    class Missing(Simulator):
        def fetch(self, symbol: str, request: PriceRequest, timeout: float) -> Capture:
            capture = super().fetch(symbol, request, timeout)
            rows = json.loads(capture.payload)
            rows[0]["Close"] = None
            return replace(capture, payload=json.dumps(rows).encode())

    result = acquire(registry, request, (Missing(),))
    assert result.capture is None
    diagnostic = result.attempts[0].diagnostics[0]
    assert diagnostic.code == "missing_ohlc"
    assert diagnostic.session_date == date(2026, 11, 2)
    assert result.attempts[0].capture is not None


def test_quality_rejection_preserves_structured_diagnostics() -> None:
    registry, request = setup()

    class Invalid(Simulator):
        def fetch(self, symbol: str, request: PriceRequest, timeout: float) -> Capture:
            capture = super().fetch(symbol, request, timeout)
            return replace(
                capture, payload=capture.payload.replace(b'"Volume": 100', b'"Volume": -1')
            )

    result = acquire(registry, request, (Invalid(),))
    assert "invalid_volume" in {d.code for d in result.attempts[0].diagnostics}


def test_local_market_date_controls_incomplete_bar_check() -> None:
    _, request = setup()
    bar = normalize(Simulator().fetch("SYN.IS", request, 10))[0]
    # UTC is still Sunday, but Istanbul is already Monday shortly after midnight.
    fetched = datetime(2026, 11, 1, 22, tzinfo=UTC)
    assert "possibly_incomplete" in {d.code for d in validate((bar,), request, "TRY", fetched)}
    with pytest.raises(ValueError):
        validate((bar,), request, "TRY", fetched.replace(tzinfo=None))
    assert "instrument_mismatch" in {
        d.code for d in validate((replace(bar, instrument_id=uuid4()),), request, "TRY", NOW)
    }


def test_historical_visibility_rejects_impossible_or_naive_times() -> None:
    _, request = setup()
    bar = normalize(Simulator().fetch("SYN.IS", request, 10))[0]
    assert not replace(bar, timestamp=NOW, known_at=NOW.replace(day=16)).visible(
        NOW, adjustment_verified=True
    )
    with pytest.raises(ValueError):
        replace(bar, timestamp=NOW.replace(tzinfo=None), known_at=NOW).visible(
            NOW, adjustment_verified=True
        )
    with pytest.raises(ValueError):
        PriceRequest(UUID(int=0), request.start, request.end)


@pytest.mark.parametrize("retries", [True, 1.5])
def test_invalid_retry_types_are_rejected(retries: object) -> None:
    registry, request = setup()
    with pytest.raises(ValueError):
        acquire(registry, request, (), retries=retries)  # type: ignore[arg-type]

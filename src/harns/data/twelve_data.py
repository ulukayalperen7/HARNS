"""Licensed Twelve Data daily equity prices, retaining the successful source response."""

import json
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from http.client import HTTPException
from urllib.parse import urlencode

from harns.data.historical_price_csv import _decimal
from harns.data.providers import Capabilities, Capture, ProviderError, read_provider_response
from harns.domain.instruments import AssetClass, InstrumentSpec
from harns.domain.prices import BASIS, UNADJUSTED_BASIS, PriceBar, PriceRequest

TWELVE_DATA = "twelve-data"
PRICE_NORMALIZATION = "twelve-data-daily:1"
_LIMIT = 1024 * 1024


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Repeated response field.")
        result[key] = value
    return result


def _document(raw: bytes) -> dict[str, object]:
    parsed = json.loads(raw, object_pairs_hook=_unique_object)
    if not isinstance(parsed, dict):
        raise ValueError("Expected a price response object.")
    return parsed


def _provider_error(code: object) -> ProviderError:
    if code == 429:
        return ProviderError("rate_limit")
    if code in (401, 403):
        return ProviderError("market_entitlement")
    if code in (400, 404):
        return ProviderError("market_symbol_unavailable")
    return ProviderError("market_source_unavailable", retryable=True)


class TwelveDataPrices:
    name = TWELVE_DATA

    def __init__(
        self,
        key: Callable[[], str],
        spec: InstrumentSpec,
        timezone: str,
        basis: str,
        registry_edition: str,
    ) -> None:
        self._key = key
        self._spec = spec
        self._timezone = timezone
        self._registry_edition = registry_edition
        self.capabilities = Capabilities(
            frozenset({spec.venue}), frozenset({AssetClass.EQUITY}), basis=basis
        )

    def fetch(self, symbol: str, request: PriceRequest, timeout: float) -> Capture:
        if request.basis not in {BASIS, UNADJUSTED_BASIS}:
            raise ProviderError("market_basis_unavailable")
        ticker = symbol.removesuffix(".IS")
        params = {
            "symbol": ticker,
            "mic_code": self._spec.venue,
            "interval": "1day",
            "start_date": request.start.isoformat(),
            "end_date": (request.end - timedelta(days=1)).isoformat(),
            "outputsize": str(min(5000, (request.end - request.start).days)),
            "order": "ASC",
            "adjust": "splits" if request.basis == BASIS else "none",
        }
        key = self._key()
        try:
            status, raw = read_provider_response(
                "api.twelvedata.com",
                "/time_series?" + urlencode(params),
                timeout=timeout,
                limit=_LIMIT,
                authorization=f"apikey {key}",
            )
            if status != 200:
                raise _provider_error(status)
            document = _document(raw)
            if document.get("status") == "error":
                raise _provider_error(document.get("code"))
            # Refuse to retain responses that echo the credential, including JSON escapes.
            if key in json.dumps(document, ensure_ascii=False) or key.encode() in raw:
                raise ValueError("Unexpected credential echo.")
            meta = document.get("meta")
            if not isinstance(meta, dict) or document.get("status") != "ok":
                raise ValueError("Missing source metadata.")
            expected = {
                "symbol": ticker,
                "interval": "1day",
                "currency": self._spec.quote_asset,
                "exchange_timezone": self._timezone,
                "mic_code": self._spec.venue,
            }
            if any(meta.get(name) != value for name, value in expected.items()):
                raise ValueError("Source identity does not match the selected listing.")
            if meta.get("type") != "Common Stock":
                raise ValueError("Source asset type does not match the selected equity.")
            if self._spec.isin and meta.get("isin") not in (None, self._spec.isin):
                raise ValueError("Source ISIN does not match the selected listing.")
        except ProviderError:
            raise
        except TimeoutError:
            raise ProviderError("market_timeout", retryable=True) from None
        except (OSError, HTTPException):
            raise ProviderError("market_source_unavailable", retryable=True) from None
        except (ValueError, RecursionError):
            raise ProviderError("market_invalid_response") from None
        return Capture(
            self.name,
            "Twelve Data",
            "1",
            "stdlib-http",
            symbol,
            request,
            datetime.now(UTC),
            self._spec.quote_asset,
            self._timezone,
            raw,
            (*params.items(), ("listing_version", self._registry_edition)),
        )


def normalize_twelve_data(capture: Capture) -> tuple[PriceBar, ...]:
    rows = _document(capture.payload).get("values")
    if not isinstance(rows, list) or len(rows) > 5000:
        raise ValueError("Missing or oversized price series.")
    bars = []
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Expected a daily price row.")
        stamp = row.get("datetime")
        if not isinstance(stamp, str):
            raise ValueError("Missing daily price date.")
        day = date.fromisoformat(stamp)
        if stamp != day.isoformat():
            raise ValueError("Expected an ISO trading date.")
        numbers: list[Decimal] = []
        for field in ("open", "high", "low", "close"):
            value = row.get(field)
            if not isinstance(value, str):
                raise ValueError("Missing daily price.")
            numbers.append(_decimal(value))
        volume_raw = row.get("volume")
        volume = None
        if volume_raw is not None:
            if not isinstance(volume_raw, str):
                raise ValueError("Invalid share volume.")
            volume = _decimal(volume_raw, zero=True)
            if volume != volume.to_integral_value():
                raise ValueError("Expected whole share volume.")
        bars.append(
            PriceBar(
                capture.request.instrument_id,
                day,
                None,
                capture.timezone,
                numbers[0],
                numbers[1],
                numbers[2],
                numbers[3],
                volume,
                capture.currency,
                "shares",
                capture.request.basis,
            )
        )
    return tuple(bars)

"""Daily Yahoo adapter. Explicit flags preserve dividend-exclusive source OHLC."""

import json
from datetime import UTC, datetime
from importlib.metadata import version
from typing import Any

from harns.data.providers import Capabilities, Capture, ProviderError
from harns.domain.instruments import AssetClass
from harns.domain.prices import PriceRequest


class YahooPrices:
    name = "yahoo"
    capabilities = Capabilities(
        frozenset({"XIST"}), frozenset({AssetClass.EQUITY, AssetClass.INDEX})
    )

    def fetch(self, symbol: str, request: PriceRequest, timeout: float) -> Capture:
        import yfinance as yf  # type: ignore[import-untyped]
        from yfinance.exceptions import YFRateLimitError  # type: ignore[import-untyped]

        ticker = yf.Ticker(symbol)
        parameters: dict[str, Any] = {
            "start": request.start.isoformat(),
            "end": request.end.isoformat(),
            "interval": request.interval,
            "auto_adjust": False,
            "back_adjust": False,
            "actions": True,
            "repair": False,
            "keepna": True,
            "rounding": False,
            "timeout": timeout,
            "raise_errors": True,
        }
        try:
            frame = ticker.history(**parameters)
            metadata = dict(ticker.history_metadata)
        except YFRateLimitError as error:
            raise ProviderError("rate_limit", retryable=True) from error
        except Exception as error:
            # SDK exceptions vary with transport version; retain category, not remote text.
            raise ProviderError(f"transport:{type(error).__name__}", retryable=True) from error
        if frame.empty:
            raise ProviderError("unavailable_or_empty")
        if getattr(frame.columns, "nlevels", 1) != 1:
            raise ProviderError("unsupported_column_format")
        if metadata.get("symbol", "").upper() != symbol.upper():
            raise ProviderError("symbol_mismatch")
        if metadata.get("exchangeName") not in {"IST", "BTS"}:
            raise ProviderError("unverified_venue")
        timezone = metadata.get("exchangeTimezoneName")
        currency = metadata.get("currency")
        if timezone != "Europe/Istanbul" or currency != "TRY":
            raise ProviderError("unverified_currency_or_timezone")
        # pandas serializes nonfinite values as null; normalization rejects missing OHLC.
        rows = json.loads(frame.to_json(orient="records"))
        for label, row in zip(frame.index, rows, strict=True):
            row["label"] = label.isoformat()
        return Capture(
            self.name,
            "Yahoo Finance library response",
            "1",
            version("yfinance"),
            symbol,
            request,
            datetime.now(UTC),
            currency,
            timezone,
            json.dumps(rows, sort_keys=True).encode(),
            tuple(sorted((key, str(value)) for key, value in parameters.items())),
            "provider-index-activity" if metadata.get("instrumentType") == "INDEX" else "shares",
            json.dumps(metadata, sort_keys=True, default=str),
            "index-points" if metadata.get("instrumentType") == "INDEX" else "quote-per-share",
        )

"""Authored synthetic CBRT-shaped XML; no retrieved financial values."""

from datetime import date
from decimal import Decimal, localcontext

import pytest

from harns.data.cbrt import parse_cbrt_fx


def bulletin() -> bytes:
    return b"""<?xml version="1.0" encoding="UTF-8"?>
<Tarih_Date Tarih="10.09.2026" Date="09/10/2026" Bulten_No="2026/999">
<Currency Kod="USD" CurrencyCode="USD"><Unit>1</Unit>
<ForexBuying>2.1000</ForexBuying><ForexSelling>2.2000</ForexSelling>
<BanknoteBuying>999</BanknoteBuying></Currency>
<Currency Kod="EUR" CurrencyCode="EUR"><Unit>100</Unit>
<ForexBuying>300.0000</ForexBuying><ForexSelling>301.0000</ForexSelling></Currency>
<Currency Kod="JPY" CurrencyCode="JPY"><Unit>100</Unit></Currency>
</Tarih_Date>"""


def test_source_units_rates_and_fixed_currency_order() -> None:
    result = parse_cbrt_fx(bulletin(), date(2026, 9, 10))
    assert result.observation_date == date(2026, 9, 10)
    assert result.bulletin == "2026/999"
    assert tuple(item.currency for item in result.quotes) == ("USD", "EUR")
    assert result.quotes[0].forex_buying == Decimal("2.1000")
    assert result.quotes[1].unit == 100
    assert result.quotes[1].forex_selling == Decimal("301.0000")


@pytest.mark.parametrize(
    ("before", "after"),
    [
        (b'Tarih="10.09.2026"', b'Tarih="09.09.2026"'),
        (b'Date="09/10/2026"', b'Date="10/09/2026"'),
        (b"Tarih_Date", b"Other"),
        (b' Bulten_No="2026/999"', b""),
        (b"<Unit>1</Unit>", b"<Unit>0</Unit>"),
        (b"<Unit>1</Unit>", b"<Unit>1.0</Unit>"),
        (b"<Unit>1</Unit>", b"<Unit>1</Unit><Unit>1</Unit>"),
        (b"<ForexBuying>2.1000</ForexBuying>", b""),
        (b"<ForexBuying>2.1000</ForexBuying>", b"<ForexBuying>2.1</ForexBuying>" * 2),
        (b'CurrencyCode="USD"', b'CurrencyCode="EUR"'),
        (b'Kod="USD" CurrencyCode="USD"', b'Kod="EUR" CurrencyCode="EUR"'),
        (b"<ForexBuying>2.1000</ForexBuying>", b"<ForexBuying><x>2.1</x></ForexBuying>"),
    ],
)
def test_rejects_ambiguous_or_malformed_source(before: bytes, after: bytes) -> None:
    with pytest.raises(ValueError):
        parse_cbrt_fx(bulletin().replace(before, after), date(2026, 9, 10))


@pytest.mark.parametrize("number", ["0", "-1", "NaN", "Infinity", "1e2", "1,2", "１.２"])
def test_rates_require_positive_finite_ascii_decimal(number: str) -> None:
    with pytest.raises(ValueError):
        parse_cbrt_fx(bulletin().replace(b"2.1000", number.encode()), date(2026, 9, 10))


def test_rejects_crossed_buy_sell_and_missing_currency() -> None:
    with pytest.raises(ValueError):
        parse_cbrt_fx(bulletin().replace(b"2.1000", b"3.1"), date(2026, 9, 10))
    with pytest.raises(ValueError):
        parse_cbrt_fx(bulletin().replace(b'"EUR"', b'"GBP"'), date(2026, 9, 10))


@pytest.mark.parametrize(
    "payload",
    [
        b"x" * (2 * 1024 * 1024 + 1),
        b"<broken",
        b"<!DOCTYPE x><x/>",
        b'<!ENTITY x "y"><x/>',
        bulletin().decode().encode("utf-16"),
    ],
)
def test_rejects_oversize_entities_and_unsupported_encoding(payload: bytes) -> None:
    with pytest.raises(ValueError):
        parse_cbrt_fx(payload, date(2026, 9, 10))


def test_parsing_does_not_round_using_ambient_decimal_context() -> None:
    with localcontext() as context:
        context.prec = 1
        result = parse_cbrt_fx(bulletin(), date(2026, 9, 10))
    assert result.quotes[0].forex_buying == Decimal("2.1000")


def test_expected_date_is_required_to_match_source() -> None:
    with pytest.raises(ValueError):
        parse_cbrt_fx(bulletin(), date(2026, 9, 11))


def test_duplicate_currency_is_rejected_even_with_identical_values() -> None:
    currency = bulletin().split(b'<Currency Kod="USD"')[1].split(b"</Currency>")[0]
    payload = bulletin().replace(
        b"</Tarih_Date>", b'<Currency Kod="USD"' + currency + b"</Currency></Tarih_Date>"
    )
    with pytest.raises(ValueError, match="duplicate"):
        parse_cbrt_fx(payload, date(2026, 9, 10))


def test_unknown_declared_xml_encoding_is_a_validation_failure() -> None:
    with pytest.raises(ValueError):
        parse_cbrt_fx(
            bulletin().replace(b'encoding="UTF-8"', b'encoding="unknown-charset"'),
            date(2026, 9, 10),
        )

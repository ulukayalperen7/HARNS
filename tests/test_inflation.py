"""Synthetic CPI percent-change captures; no downloaded financial values."""

from datetime import date
from decimal import Decimal

import pytest

from harns.data.inflation import MAX_PAYLOAD_BYTES, parse_cbrt_cpi
from harns.domain.inflation import InflationHistory, InflationObservation


def cpi(
    rows: str = "<tr><td>02-2024</td><td>9.13</td><td>-0.42</td></tr>",
    *,
    heading: str = "Consumer Price Index (2025=100) (TURKSTAT)",
    summary: str = "Consumer Price Index (2003=100) (TURKSTAT)",
) -> bytes:
    return (
        f"<h2>{heading}</h2><table summary='{summary}'>"
        "<thead><tr><th>&nbsp;</th><th>CPI (Year to Year % Changes)</th>"
        "<th><p>CPI (Month to Month&nbsp; % Changes)</p></th></tr></thead>"
        "<colgroup><col/><col/><col/></colgroup><tbody>" + rows + "</tbody></table>"
    ).encode()


def test_parses_explicit_changes_and_preserves_both_source_labels() -> None:
    history = parse_cbrt_cpi(
        cpi(
            "<tr><td>02-2024</td><td>9.13</td><td>-0.42</td></tr>"
            "<tr><td>01-2024</td><td>8.21</td><td>0.17</td></tr>"
        )
    )
    assert [r.observation_month for r in history.observations] == [
        date(2024, 1, 1),
        date(2024, 2, 1),
    ]
    assert history.observations[1].year_to_year_percent == Decimal("9.13")
    assert history.observations[1].month_to_month_percent == Decimal("-0.42")
    assert history.heading_label == "Consumer Price Index (2025=100) (TURKSTAT)"
    assert history.table_summary_label == "Consumer Price Index (2003=100) (TURKSTAT)"
    assert history.base_label_mismatch is True


def test_matching_base_labels_are_not_flagged() -> None:
    history = parse_cbrt_cpi(cpi(summary="Consumer Price Index (2025=100) (TURKSTAT)"))
    assert history.base_label_mismatch is False


def test_cpi_rejects_table_with_unclosed_heading() -> None:
    payload = cpi().replace(
        b"</h2><table", b"</h2><h2>Consumer Price Index (2025=100) (TURKSTAT)<table"
    )
    with pytest.raises(ValueError):
        parse_cbrt_cpi(payload)


@pytest.mark.parametrize(
    "payload",
    [
        b"",
        b"\xff",
        b"<script>render()</script>",
        b"x" * (MAX_PAYLOAD_BYTES + 1),
        cpi() + cpi(),
        cpi().replace(b"</table>", b""),
        cpi(rows=""),
        cpi().replace(b"02-2024", b"13-2024"),
        cpi().replace(b"02-2024", b"2-2024"),
        cpi().replace(b"02-2024", b"02-0000"),
        cpi().replace(b"9.13", b"NaN"),
        cpi().replace(b"9.13", b"9,13"),
        cpi().replace(b"-0.42", b"Infinity"),
        cpi().replace(b"<td>-0.42</td>", b""),
        cpi().replace(b"<td>-0.42</td>", b"<td>-0.42</td><td>1</td>"),
        cpi().replace(b"9.13", b"<b>9.13"),
        cpi().replace(b"<td>9.13", b"<td colspan='2'>9.13"),
        cpi().replace(b"Year to Year", b"Index Level"),
        cpi(heading="Unrelated heading"),
        cpi(summary="Unknown series"),
        cpi(rows="<tr><td>02-2024</td><td>9.13</td><td>0.42</td></tr>" * 2),
    ],
)
def test_rejects_invalid_cpi_payloads(payload: bytes) -> None:
    with pytest.raises(ValueError):
        parse_cbrt_cpi(payload)


@pytest.mark.parametrize(
    "month,annual,monthly",
    [
        (date(2024, 1, 2), Decimal(1), Decimal(2)),
        (date(2024, 1, 1), Decimal("NaN"), Decimal(2)),
        (date(2024, 1, 1), Decimal(1), Decimal("Infinity")),
    ],
)
def test_domain_requires_first_day_month_and_finite_changes(
    month: date, annual: Decimal, monthly: Decimal
) -> None:
    with pytest.raises(ValueError):
        InflationObservation(month, annual, monthly)


def test_history_requires_ascending_unique_months() -> None:
    first = InflationObservation(date(2024, 1, 1), Decimal(1), Decimal(2))
    second = InflationObservation(date(2024, 2, 1), Decimal(1), Decimal(2))
    for observations in [(first, first), (second, first), ()]:
        with pytest.raises(ValueError):
            InflationHistory(
                observations,
                "Consumer Price Index (2025=100) (TURKSTAT)",
                "Consumer Price Index (2003=100) (TURKSTAT)",
            )

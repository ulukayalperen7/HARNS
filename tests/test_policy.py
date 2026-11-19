"""Authored policy histories; no retained official source values."""

from datetime import date
from decimal import Decimal

import pytest

from harns.data.policy import MAX_PAYLOAD_BYTES, parse_cbrt_policy, parse_fed_policy
from harns.domain.policy import PolicyHistory, PolicyRate, PolicySeries


def cbrt(rows: str = "<tr><td>02.01.2024</td><td>-</td><td>12.75</td></tr>") -> bytes:
    return (
        "<table id='midTable'><tr><td>Tarih</td><td>Borç Alma</td>"
        "<td>Borç Verme</td></tr>" + rows + "</table>"
    ).encode()


def fed(
    year: str = "2024",
    rows: str = "<tr><td>January 3</td><td>0</td><td>20</td><td>1.25-1.50</td></tr>",
) -> bytes:
    return (
        "<h4>" + year + "</h4><div id='data-table-0'><table class='pubtables'>"
        "<tr><th>Date</th><th>Increase</th><th>Decrease</th><th>Level (%)</th></tr>"
        + rows
        + "</table></div>"
    ).encode()


def test_parse_cbrt_sorts_effective_rates() -> None:
    result = parse_cbrt_policy(
        cbrt(
            "<tr><td>04.01.2024</td><td>-</td><td>13.25</td></tr>"
            "<tr><td>02.01.2024</td><td>-</td><td>12.75</td></tr>"
        )
    )
    assert result.series is PolicySeries.CBRT_ONE_WEEK_REPO
    assert [r.effective_date for r in result.rates] == [date(2024, 1, 2), date(2024, 1, 4)]
    assert result.rates[0].lower_percent == result.rates[0].upper_percent == Decimal("12.75")


def test_fed_uses_heading_year_and_ignores_unsupported_formats() -> None:
    result = parse_fed_policy(
        fed() + fed("2022", "<tr><td>unsupported format</td></tr>") + fed("2026")
    )
    assert [r.effective_date for r in result.rates] == [date(2024, 1, 3), date(2026, 1, 3)]
    assert result.ignored_years == (2022,)
    assert result.rates[0].lower_percent == Decimal("1.25")
    assert result.rates[0].increase_basis_points == Decimal(0)
    assert result.rates[0].decrease_basis_points == Decimal(20)


@pytest.mark.parametrize(
    "payload", [b"", b"\xff", b"<script>render()</script>", b"x" * (MAX_PAYLOAD_BYTES + 1)]
)
@pytest.mark.parametrize("parser", [parse_cbrt_policy, parse_fed_policy])
def test_rejects_invalid_payload(payload: bytes, parser: object) -> None:
    with pytest.raises(ValueError):
        parser(payload)  # type: ignore[operator]


@pytest.mark.parametrize(
    "payload",
    [
        cbrt() + cbrt(),
        cbrt().replace(b"</table>", b""),
        cbrt().replace(b"12.75", b"NaN"),
        cbrt().replace(b"02.01.2024", b"31.02.2024"),
        cbrt().replace(b"<td>-</td>", b"<td>2</td>"),
        cbrt(""),
        cbrt().replace(b"</td>", b"", 1),
        cbrt("<tr><td>02.01.2024</td><td>-</td><td>12.75</td></tr>" * 2),
    ],
)
def test_rejects_invalid_cbrt_structure(payload: bytes) -> None:
    with pytest.raises(ValueError):
        parse_cbrt_policy(payload)


@pytest.mark.parametrize(
    "payload",
    [
        fed() + fed(),
        fed("2022"),
        fed("unknown"),
        fed(rows=""),
        fed().replace(b"January 3", b"Jan 3"),
        fed().replace(b"1.25-1.50", b"1.50-1.25"),
        fed().replace(b"1.25-1.50", b"1.50"),
        fed().replace(b"<td>0</td>", b"<td>bad</td>"),
        fed().replace(b"<td>0</td>", b"<td>10</td>"),
    ],
)
def test_rejects_invalid_selected_fed_content(payload: bytes) -> None:
    with pytest.raises(ValueError):
        parse_fed_policy(payload)


def test_optional_fed_change_cells() -> None:
    result = parse_fed_policy(fed().replace(b"<td>0</td><td>20</td>", b"<td></td><td>-</td>"))
    assert result.rates[0].increase_basis_points is None
    assert result.rates[0].decrease_basis_points is None


@pytest.mark.parametrize("lower,upper", [("NaN", "2"), ("1", "Infinity"), ("2", "1")])
def test_domain_validates_bounds(lower: str, upper: str) -> None:
    with pytest.raises(ValueError):
        PolicyRate(PolicySeries.FED_TARGET_RANGE, date(2024, 1, 1), Decimal(lower), Decimal(upper))


def test_domain_rejects_duplicate_dates_and_point_range_mismatch() -> None:
    rate = PolicyRate(PolicySeries.FED_TARGET_RANGE, date(2024, 1, 1), Decimal(1), Decimal(2))
    with pytest.raises(ValueError):
        PolicyHistory(PolicySeries.FED_TARGET_RANGE, (rate, rate))
    with pytest.raises(ValueError):
        PolicyRate(PolicySeries.CBRT_ONE_WEEK_REPO, date(2024, 1, 1), Decimal(1), Decimal(2))


@pytest.mark.parametrize(
    "payload",
    [
        cbrt().replace(b"12.75", b"<b>12.75"),
        cbrt().replace(b"<td>-</td>", b"<td colspan='2'>-</td>"),
        cbrt().replace(b"id='midTable'", b"id='midTable' id='other'"),
        cbrt().replace(b"<tr><td>02", b"</tbody><tr><td>02"),
    ],
)
def test_rejects_ambiguous_html_cell_structure(payload: bytes) -> None:
    with pytest.raises(ValueError):
        parse_cbrt_policy(payload)


@pytest.mark.parametrize("heading", [b"<h4>2025", b"<h4>2025<h4>2024</h4>"])
def test_fed_rejects_unclosed_or_nested_year_heading(heading: bytes) -> None:
    payload = b"<h4>2024</h4>" + heading + fed().split(b"</h4>", 1)[1]
    with pytest.raises(ValueError):
        parse_fed_policy(payload)

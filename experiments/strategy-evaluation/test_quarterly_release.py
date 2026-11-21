from decimal import Decimal

import pytest

from .quarterly_release import consensus_profit, income_change, table_row


def test_second_quarter_growth_uses_prior_quarter_on_same_half_year_basis():
    values = list(map(Decimal, (180, 150, 100, 80)))
    result = income_change(2, values)
    assert result["qoq_growth"] == Decimal(".25")
    assert result["yoy_growth"] == Decimal(".25")
    assert income_change(3, values)["qoq_growth"] is None
    assert income_change(4, values[:2])["qoq_growth"] is None


def test_publisher_column_parser_handles_notes_sign_and_thousands():
    row = "  Revenue       25        -1.200       9.150        600        725"
    assert table_row(row, "Revenue", 4, skip_note=True) == [-1200, 9150, 600, 725]
    with pytest.raises(ValueError, match="Missing Revenue"):
        table_row(row, "Revenue", 4)


def test_consensus_excludes_brokers_own_forecast_and_other_company():
    text = (
        "TUPRS: Tüpraş bugün piyasa kapanışının ardından 1Ç26 finansal sonuçlarını açıklayacak. "
        "Beklentimiz 5.000 milyon TL net kar açıklaması yönünde. Piyasa beklentisi ise "
        "3.808 milyon TL net kar açıklaması yönünde."
    )
    assert consensus_profit(text, "1Ç26") == 3808
    with pytest.raises(ValueError, match="No pre-release"):
        consensus_profit(text.replace("TUPRS:", "THYAO:"), "1Ç26")

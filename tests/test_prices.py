import pandas as pd
import pytest

from advisor.prices import read_prices, window_prices


def write_csv(tmp_path, text):
    p = tmp_path / "prices.csv"
    p.write_text(text, encoding="utf-8")
    return p


def test_reads_valid_file(tmp_path):
    p = write_csv(tmp_path, "timestamp_utc,price_eur_mwh\n"
                            "2026-10-27T20:00:00Z,85.2\n"
                            "2026-10-27T20:15:00Z,90.0\n")
    df = read_prices(p)
    assert len(df) == 2
    assert str(df["timestamp_utc"].dt.tz) == "UTC"
    assert df["price_eur_mwh"].tolist() == [85.2, 90.0]


def test_missing_price_stays_nan_not_imputed(tmp_path):
    p = write_csv(tmp_path, "timestamp_utc,price_eur_mwh\n"
                            "2026-10-27T20:00:00Z,85.2\n"
                            "2026-10-27T20:15:00Z,\n"
                            "2026-10-27T20:30:00Z,88.0\n")
    df = read_prices(p)
    assert pd.isna(df["price_eur_mwh"].iloc[1])


def test_missing_column_raises(tmp_path):
    p = write_csv(tmp_path, "timestamp_utc,price\n2026-10-27T20:00:00Z,85\n")
    with pytest.raises(ValueError, match="eksik sütunlar"):
        read_prices(p)


def test_duplicate_timestamp_raises(tmp_path):
    p = write_csv(tmp_path, "timestamp_utc,price_eur_mwh\n"
                            "2026-10-27T20:00:00Z,85\n"
                            "2026-10-27T20:00:00Z,86\n")
    with pytest.raises(ValueError, match="birden fazla"):
        read_prices(p)


def test_unparseable_timestamp_row_is_dropped(tmp_path):
    p = write_csv(tmp_path, "timestamp_utc,price_eur_mwh\n"
                            "bozuk,85\n"
                            "2026-10-27T20:00:00Z,86\n")
    df = read_prices(p)
    assert len(df) == 1


def test_window_is_half_open(tmp_path):
    p = write_csv(tmp_path, "timestamp_utc,price_eur_mwh\n"
                            "2026-10-27T20:00:00Z,1\n"
                            "2026-10-27T20:15:00Z,2\n"
                            "2026-10-27T20:30:00Z,3\n")
    df = read_prices(p)
    w = window_prices(df, "2026-10-27T20:00:00Z", "2026-10-27T20:30:00Z")
    assert w["price_eur_mwh"].tolist() == [1, 2]

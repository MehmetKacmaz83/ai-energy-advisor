import pandas as pd
import pytest

from advisor.entsoe import merge_into_csv, parse_publication
from advisor.prices import read_prices

XML_15 = b"""<?xml version="1.0" encoding="UTF-8"?>
<Publication_MarketDocument xmlns="urn:iec62325.351:tc57wg16:451-3:publicationdocument:7:0">
  <TimeSeries>
    <Period>
      <timeInterval><start>2026-10-27T22:00Z</start><end>2026-10-27T22:30Z</end></timeInterval>
      <resolution>PT15M</resolution>
      <Point><position>1</position><price.amount>80.5</price.amount></Point>
      <Point><position>2</position><price.amount>75.0</price.amount></Point>
    </Period>
  </TimeSeries>
</Publication_MarketDocument>
"""

XML_60 = b"""<?xml version="1.0" encoding="UTF-8"?>
<Publication_MarketDocument xmlns="urn:iec62325.351:tc57wg16:451-3:publicationdocument:7:0">
  <TimeSeries>
    <Period>
      <timeInterval><start>2026-10-27T00:00Z</start><end>2026-10-27T02:00Z</end></timeInterval>
      <resolution>PT60M</resolution>
      <Point><position>1</position><price.amount>50.0</price.amount></Point>
      <Point><position>2</position><price.amount>55.0</price.amount></Point>
    </Period>
  </TimeSeries>
</Publication_MarketDocument>
"""


def test_parses_15_minute_points_with_correct_times():
    prices, skipped = parse_publication(XML_15)
    assert skipped == 0
    assert prices[pd.Timestamp("2026-10-27T22:00Z")] == 80.5
    assert prices[pd.Timestamp("2026-10-27T22:15Z")] == 75.0


def test_hourly_points_are_skipped_not_interpolated():
    prices, skipped = parse_publication(XML_60)
    assert prices == {}
    assert skipped == 2


def test_merge_only_adds_missing_and_reports_remaining_gaps(tmp_path):
    csv = tmp_path / "p.csv"
    csv.write_text(
        "timestamp_utc,price_eur_mwh\n"
        "2026-10-27T22:00:00Z,99.0\n"
        "2026-10-27T22:30:00Z,10.0\n",
        encoding="utf-8",
    )
    new = {
        pd.Timestamp("2026-10-27T22:00Z"): 1.0,
        pd.Timestamp("2026-10-27T22:15Z"): 75.0,
    }
    start = pd.Timestamp("2026-10-27T22:00Z")
    end = pd.Timestamp("2026-10-27T23:00Z")
    added, missing = merge_into_csv(csv, new, start, end)

    assert added == 1
    df = read_prices(csv)
    row = df[df["timestamp_utc"] == pd.Timestamp("2026-10-27T22:00Z")]
    assert row["price_eur_mwh"].iloc[0] == 99.0
    assert [m.strftime("%H:%M") for m in missing] == ["22:45"]

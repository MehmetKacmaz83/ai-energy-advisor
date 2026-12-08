import pandas as pd
import pytest

from advisor.scheduler import cheapest_block


def make_df(prices, start="2026-10-27T20:00:00Z"):
    ts = pd.date_range(start, periods=len(prices), freq="15min", tz="UTC")
    return pd.DataFrame({"timestamp_utc": ts, "price_eur_mwh": prices})


def test_picks_cheapest_contiguous_block():
    # 4 dilim, güç 4 kW -> dilim başına 1 kWh -> 2 kWh için 2 dilim.
    df = make_df([100, 10, 10, 100])
    r = cheapest_block(df, required_kwh=2, power_kw=4,
                       window_start="2026-10-27T20:00:00Z",
                       window_end="2026-10-27T21:00:00Z")
    assert r["start"] == pd.Timestamp("2026-10-27T20:15:00Z")
    assert r["slots"] == 2
    # maliyet = (10 + 10) EUR/MWh * 1 kWh / 1000 = 0.02 EUR
    assert r["cost_eur"] == pytest.approx(0.02)


def test_block_with_missing_price_is_skipped():
    df = make_df([10, None, 10, 50])
    r = cheapest_block(df, required_kwh=2, power_kw=4,
                       window_start="2026-10-27T20:00:00Z",
                       window_end="2026-10-27T21:00:00Z")
    # (10,None) ve (None,10) atlanmalı; tek geçerli blok (10,50) -> 20:30'da başlar.
    assert r["start"] == pd.Timestamp("2026-10-27T20:30:00Z")
    assert r["cost_eur"] == pytest.approx((10 + 50) * 1 / 1000)


def test_returns_none_when_window_too_short():
    df = make_df([10, 10])
    r = cheapest_block(df, required_kwh=3, power_kw=4,
                       window_start="2026-10-27T20:00:00Z",
                       window_end="2026-10-27T20:30:00Z")
    assert r is None


def test_block_stays_inside_window():
    df = make_df([100, 100, 1, 1, 100])
    r = cheapest_block(df, required_kwh=2, power_kw=4,
                       window_start="2026-10-27T20:00:00Z",
                       window_end="2026-10-27T20:45:00Z")
    # Pencere 20:00-20:45: sadece ilk 3 dilim (100,100,1).
    # Blok adayları: (100,100)=200 ve (100,1)=101 -> en ucuzu 20:15'te başlayan.
    assert r["start"] == pd.Timestamp("2026-10-27T20:15:00Z")
    assert r["end"] == pd.Timestamp("2026-10-27T20:45:00Z")
    assert r["cost_eur"] == pytest.approx(0.101)


def test_rejects_non_positive_inputs():
    df = make_df([10, 10])
    with pytest.raises(ValueError):
        cheapest_block(df, required_kwh=0, power_kw=4,
                       window_start="2026-10-27T20:00:00Z",
                       window_end="2026-10-27T21:00:00Z")

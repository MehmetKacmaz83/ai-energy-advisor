import pandas as pd
import pytest

from advisor.planner import Device, plan_devices


def make_df(prices, start="2026-10-27T20:00:00Z"):
    ts = pd.date_range(start, periods=len(prices), freq="15min", tz="UTC")
    return pd.DataFrame({"timestamp_utc": ts, "price_eur_mwh": prices})


W0 = "2026-10-27T20:00:00Z"
W1 = "2026-10-27T21:00:00Z"


def test_two_devices_fit_together_when_limit_allows():
    df = make_df([10, 10, 100, 100])
    a = Device("A", required_kwh=1, power_kw=4, window_start=W0, window_end=W1)
    b = Device("B", required_kwh=1, power_kw=4, window_start=W0, window_end=W1)
    r = plan_devices(df, [a, b], site_limit_kw=8)
    assert r is not None
    assert r["total_cost_eur"] == pytest.approx(2 * (10 * 1 / 1000))


def test_site_limit_forces_devices_apart():
    df = make_df([10, 100, 100, 100])
    a = Device("A", required_kwh=1, power_kw=4, window_start=W0, window_end=W1)
    b = Device("B", required_kwh=1, power_kw=4, window_start=W0, window_end=W1)
    r = plan_devices(df, [a, b], site_limit_kw=5)
    assert r is not None
    starts = [blk["slots"][0] for blk in r["schedule"].values()]
    assert len(set(starts)) == 2
    assert r["total_cost_eur"] == pytest.approx((10 + 100) * 1 / 1000)


def test_base_load_is_counted_against_limit():
    df = make_df([10, 10, 10, 10])
    a = Device("A", required_kwh=1, power_kw=4, window_start=W0, window_end=W1)
    assert plan_devices(df, [a], site_limit_kw=5, base_load_kw=2) is None


def test_deadline_is_respected_even_if_later_slot_is_cheaper():
    df = make_df([100, 100, 100, 100, 1, 1, 1, 1])
    ev = Device("EV", required_kwh=1, power_kw=4, window_start=W0,
                window_end="2026-10-27T22:00:00Z",
                deadline="2026-10-27T20:30:00Z")
    r = plan_devices(df, [ev], site_limit_kw=10)
    assert r is not None
    block = r["schedule"]["EV"]
    last_end = block["slots"][-1] + pd.Timedelta(minutes=15)
    assert last_end <= pd.Timestamp("2026-10-27T20:30:00Z")
    assert r["total_cost_eur"] == pytest.approx(0.1)


def test_no_candidates_returns_none():
    df = make_df([None, None, None, None])
    a = Device("A", required_kwh=1, power_kw=4, window_start=W0, window_end=W1)
    assert plan_devices(df, [a], site_limit_kw=10) is None


def test_too_many_combinations_raises(monkeypatch):
    import advisor.planner as planner
    monkeypatch.setattr(planner, "MAX_COMBINATIONS", 3)
    df = make_df([10] * 8)
    a = Device("A", required_kwh=1, power_kw=1, window_start=W0,
               window_end="2026-10-27T22:00:00Z")
    b = Device("B", required_kwh=1, power_kw=1, window_start=W0,
               window_end="2026-10-27T22:00:00Z")
    with pytest.raises(ValueError, match="Çok fazla kombinasyon"):
        plan_devices(df, [a, b], site_limit_kw=10)

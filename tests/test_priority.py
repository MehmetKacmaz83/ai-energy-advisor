import pandas as pd
import pytest

from advisor.planner import Device
from advisor.priority import plan_by_priority


def make_df(prices, start="2026-10-27T20:00:00Z"):
    ts = pd.date_range(start, periods=len(prices), freq="15min", tz="UTC")
    return pd.DataFrame({"timestamp_utc": ts, "price_eur_mwh": prices})


W0 = "2026-10-27T20:00:00Z"
W1 = "2026-10-27T21:00:00Z"


def test_higher_priority_gets_cheapest_slot():
    df = make_df([10, 100, 100, 100])
    ev = Device("EV", required_kwh=1, power_kw=4, window_start=W0, window_end=W1)
    bat = Device("Batarya", required_kwh=1, power_kw=4, window_start=W0, window_end=W1)
    r = plan_by_priority(df, [ev, bat], site_limit_kw=5,
                         priorities={"EV": 1, "Batarya": 2})
    assert r["unscheduled"] == []
    assert r["schedule"]["EV"]["slots"][0] == pd.Timestamp(W0)
    assert r["schedule"]["Batarya"]["slots"][0] != pd.Timestamp(W0)


def test_priority_order_can_be_swapped():
    df = make_df([10, 100, 100, 100])
    ev = Device("EV", required_kwh=1, power_kw=4, window_start=W0, window_end=W1)
    bat = Device("Batarya", required_kwh=1, power_kw=4, window_start=W0, window_end=W1)
    r = plan_by_priority(df, [ev, bat], site_limit_kw=5,
                         priorities={"EV": 2, "Batarya": 1})
    assert r["schedule"]["Batarya"]["slots"][0] == pd.Timestamp(W0)


def test_lower_priority_can_be_unscheduled_even_if_full_plan_exists():
    df = make_df([10, 50, 100, 100])
    a = Device("A", required_kwh=1, power_kw=4, window_start=W0, window_end=W1)
    b = Device("B", required_kwh=1, power_kw=4, window_start=W0,
               window_end="2026-10-27T20:15:00Z")
    r = plan_by_priority(df, [a, b], site_limit_kw=5,
                         priorities={"A": 1, "B": 2})
    assert r["unscheduled"] == ["B"]
    assert r["total_cost_eur"] == pytest.approx(10 / 1000)


def test_base_load_reduces_available_power():
    df = make_df([10, 10, 10, 10])
    a = Device("A", required_kwh=1, power_kw=4, window_start=W0, window_end=W1)
    r = plan_by_priority(df, [a], site_limit_kw=5, base_load_kw=2)
    assert r["schedule"] == {}
    assert r["unscheduled"] == ["A"]


def test_deadline_still_applies():
    df = make_df([100, 100, 100, 100, 1, 1, 1, 1])
    ev = Device("EV", required_kwh=1, power_kw=4, window_start=W0,
                window_end="2026-10-27T22:00:00Z",
                deadline="2026-10-27T20:30:00Z")
    r = plan_by_priority(df, [ev], site_limit_kw=10)
    block = r["schedule"]["EV"]
    last_end = block["slots"][-1] + pd.Timedelta(minutes=15)
    assert last_end <= pd.Timestamp("2026-10-27T20:30:00Z")

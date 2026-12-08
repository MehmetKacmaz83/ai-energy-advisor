from datetime import datetime, timezone

from advisor.daily import default_window


def test_window_covers_yesterday_today_and_tomorrow():
    now = datetime(2026, 12, 8, 14, 30, tzinfo=timezone.utc)
    start, end = default_window(now)
    assert start == datetime(2026, 12, 7, tzinfo=timezone.utc)
    assert end == datetime(2026, 12, 10, tzinfo=timezone.utc)


def test_window_is_utc_midnight_aligned():
    now = datetime(2026, 12, 8, 23, 59, tzinfo=timezone.utc)
    start, end = default_window(now)
    assert start.hour == 0 and start.minute == 0
    assert end.hour == 0 and end.minute == 0
    assert (end - start).days == 3

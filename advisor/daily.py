from datetime import datetime, timedelta, timezone
from pathlib import Path

import os

import pandas as pd

from advisor.entsoe import fetch_range, merge_into_csv
from advisor.tls import use_system_certs

DEFAULT_CSV = Path.home() / "Documents" / "ozel_veri" / "gunluk_fiyat.csv"


def default_window(now):
    """Dünün 00:00 UTC'sinden, yarının sonuna kadar olan aralık (bitiş hariç)."""
    today = datetime(now.year, now.month, now.day, tzinfo=timezone.utc)
    start = today - timedelta(days=1)
    end = today + timedelta(days=2)
    return start, end


def main():
    token = os.getenv("ENTSOE_API_TOKEN", "").strip()
    if not token:
        print("HATA: ENTSOE_API_TOKEN bulunamadı. Günlük çekme yapılmadı.")
        return 1

    use_system_certs()
    start, end = default_window(datetime.now(timezone.utc))
    print(f"Günlük fiyat çekme: {start:%Y-%m-%d} -> {end:%Y-%m-%d} (UTC)")

    DEFAULT_CSV.parent.mkdir(parents=True, exist_ok=True)
    new_prices, skipped = fetch_range(start, end, token)
    added, missing = merge_into_csv(
        DEFAULT_CSV, new_prices, pd.Timestamp(start), pd.Timestamp(end)
    )
    print(f"Yeni eklenen dilim: {added}")
    print(f"Aralıkta hâlâ eksik: {len(missing)}")
    if skipped:
        print(f"Atlanan saatlik dilim: {skipped}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

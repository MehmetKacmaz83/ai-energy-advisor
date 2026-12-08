from pathlib import Path
import numpy as np
import pandas as pd
rng = np.random.default_rng(2026)
ts = pd.date_range("2026-12-01 00:00", "2026-12-08 23:45", freq="15min", tz="UTC")
hour = ts.hour + ts.minute / 60
shape = 70 + 25 * np.exp(-((hour - 8) / 1.5) ** 2) + 45 * np.exp(-((hour - 19) / 2.0) ** 2) - 20 * np.exp(-((hour - 13) / 3.0) ** 2)
days = ts.normalize()
day_offset = {d: rng.normal(0, 12) for d in sorted(set(days))}
offset = np.array([day_offset[d] for d in days])
price = np.clip(shape + offset + rng.normal(0, 8, len(ts)), 5, 250).round(2)
out = pd.DataFrame({"timestamp_utc": ts.strftime("%Y-%m-%dT%H:%M:%SZ"), "price_eur_mwh": price})
path = Path(__file__).resolve().parent / "data" / "demo_sentetik_fiyat.csv"
out.to_csv(path, index=False)
print("Yazildi:", path, "| satir:", len(out))

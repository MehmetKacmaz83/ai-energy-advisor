"""Tek cihaz için en ucuz kesintisiz çalışma bloğunu bulur.

Varsayımlar (bilerek basit tutuldu):
- Her zaman dilimi 15 dakika (0.25 saat).
- Cihaz çalıştığı her dilimde tam güçte çalışır.
- Bir blokta tek bir fiyat bile eksikse o blok atlanır (tahmin yok).
- Blok, verilen zaman aralığının tamamen içinde olmalıdır.
"""

import math

import pandas as pd

from advisor.prices import window_prices

SLOT = pd.Timedelta(minutes=15)
SLOT_HOURS = 0.25


def cheapest_block(df, required_kwh, power_kw, window_start, window_end):
    """Gerekli enerjiyi karşılayan en ucuz blok.

    Döndürür: dict (start, end, slots, energy_kwh, cost_eur)
              veya uygun blok yoksa None.
    """
    if required_kwh <= 0:
        raise ValueError("required_kwh pozitif olmalı.")
    if power_kw <= 0:
        raise ValueError("power_kw pozitif olmalı.")

    energy_per_slot = power_kw * SLOT_HOURS
    n = math.ceil(required_kwh / energy_per_slot)

    w = window_prices(df, window_start, window_end)
    if len(w) < n:
        return None

    best = None
    for i in range(len(w) - n + 1):
        block = w.iloc[i : i + n]

        # Eksik fiyat içeren blok geçersiz.
        if block["price_eur_mwh"].isna().any():
            continue

        # Dilimler kesintisiz ve 15'er dakikalık olmalı.
        gaps = block["timestamp_utc"].diff().dropna()
        if not (gaps == SLOT).all():
            continue

        energy_kwh = n * energy_per_slot
        cost = float((block["price_eur_mwh"] * energy_per_slot / 1000).sum())

        if best is None or cost < best["cost_eur"]:
            best = {
                "start": block["timestamp_utc"].iloc[0],
                "end": block["timestamp_utc"].iloc[-1] + SLOT,
                "slots": n,
                "energy_kwh": energy_kwh,
                "cost_eur": cost,
            }
    return best

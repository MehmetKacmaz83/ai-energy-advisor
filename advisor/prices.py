"""Elektrik spot fiyatlarını okur ve temizler.

Beklenen CSV formatı:
    timestamp_utc,price_eur_mwh
    2026-10-27T20:00:00Z,85.20

Kurallar:
- Eksik fiyatlar TAHMİN EDİLMEZ; NaN olarak bırakılır.
- Aynı UTC zaman iki kez varsa hata verilir (sessizce silinmez).
- Zaman dilimi her zaman UTC olarak tutulur.
"""

from pathlib import Path

import pandas as pd

REQUIRED_COLUMNS = {"timestamp_utc", "price_eur_mwh"}


def read_prices(path):
    """CSV dosyasını okur ve temiz bir DataFrame döndürür."""
    path = Path(path)
    df = pd.read_csv(path)

    missing_cols = REQUIRED_COLUMNS - set(df.columns)
    if missing_cols:
        raise ValueError(f"Fiyat dosyasında eksik sütunlar: {sorted(missing_cols)}")

    df = df[["timestamp_utc", "price_eur_mwh"]].copy()
    df["timestamp_utc"] = pd.to_datetime(df["timestamp_utc"], format="ISO8601", errors="coerce", utc=True)
    df["price_eur_mwh"] = pd.to_numeric(df["price_eur_mwh"], errors="coerce")

    # Zamanı okunamayan satırlar kullanılamaz, bu satırları at.
    df = df.dropna(subset=["timestamp_utc"]).reset_index(drop=True)

    if df["timestamp_utc"].duplicated().any():
        raise ValueError("Fiyat dosyasında aynı UTC zaman birden fazla kez var.")

    return df.sort_values("timestamp_utc").reset_index(drop=True)


def window_prices(df, start, end):
    """[start, end) aralığındaki fiyatları döndürür.

    start ve end zaman damgası olmalı (tz-aware önerilir).
    Eksik fiyatlı satırlar NaN olarak kalır.
    """
    start = pd.Timestamp(start)
    end = pd.Timestamp(end)
    mask = (df["timestamp_utc"] >= start) & (df["timestamp_utc"] < end)
    return df.loc[mask].reset_index(drop=True)

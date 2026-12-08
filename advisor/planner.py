import itertools
import math
from dataclasses import dataclass
from typing import Optional

import pandas as pd

from advisor.prices import window_prices

SLOT = pd.Timedelta(minutes=15)
SLOT_HOURS = 0.25
MAX_COMBINATIONS = 200_000


@dataclass
class Device:
    name: str
    required_kwh: float
    power_kw: float
    window_start: str
    window_end: str
    deadline: Optional[str] = None  # Bu saatten sonra bitmemeli


def candidate_blocks(prices_df, device):
    """Cihaz için geçerli tüm kesintisiz blokları listeler."""
    if device.required_kwh <= 0 or device.power_kw <= 0:
        raise ValueError(f"{device.name}: enerji ve güç pozitif olmalı.")

    n = math.ceil(device.required_kwh / (device.power_kw * SLOT_HOURS))
    end = pd.Timestamp(device.window_end)
    if device.deadline is not None:
        end = min(end, pd.Timestamp(device.deadline))

    w = window_prices(prices_df, device.window_start, end)
    blocks = []
    for i in range(len(w) - n + 1):
        block = w.iloc[i : i + n]
        if block["price_eur_mwh"].isna().any():
            continue
        if not (block["timestamp_utc"].diff().dropna() == SLOT).all():
            continue
        cost = float((block["price_eur_mwh"] * device.power_kw * SLOT_HOURS / 1000).sum())
        blocks.append({
            "device": device.name,
            "slots": list(block["timestamp_utc"]),
            "power_kw": device.power_kw,
            "cost_eur": cost,
        })
    return blocks


def plan_devices(prices_df, devices, site_limit_kw, base_load_kw=0.0):
    """Tüm cihazlar için site limitine uyan en ucuz kombinasyonu bulur.

    Döndürür: dict (schedule, total_cost_eur) veya uygun plan yoksa None.
    """
    if base_load_kw + max(d.power_kw for d in devices) > site_limit_kw:
        return None

    candidates = [candidate_blocks(prices_df, d) for d in devices]
    if any(len(c) == 0 for c in candidates):
        return None

    total = 1
    for c in candidates:
        total *= len(c)
    if total > MAX_COMBINATIONS:
        raise ValueError(
            f"Çok fazla kombinasyon ({total}). Pencereyi daraltın "
            "ya da cihaz sayısını azaltın."
        )

    best = None
    for combo in itertools.product(*candidates):
        load = {}
        for block in combo:
            for ts in block["slots"]:
                load[ts] = load.get(ts, 0.0) + block["power_kw"]
        if any(base_load_kw + kw > site_limit_kw for kw in load.values()):
            continue
        cost = sum(b["cost_eur"] for b in combo)
        if best is None or cost < best["total_cost_eur"]:
            best = {
                "schedule": {b["device"]: b for b in combo},
                "total_cost_eur": cost,
            }
    return best

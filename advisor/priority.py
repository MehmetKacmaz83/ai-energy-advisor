from advisor.planner import candidate_blocks


def plan_by_priority(prices_df, devices, site_limit_kw,
                     priorities=None, base_load_kw=0.0):
    """Öncelik sırasına göre planlar.

    priorities: {cihaz_adı: öncelik_numarası}. Verilmezse liste sırası kullanılır.
    Döndürür: dict (schedule, unscheduled, total_cost_eur).
    """
    if priorities is None:
        priorities = {d.name: i + 1 for i, d in enumerate(devices)}

    ordered = sorted(devices, key=lambda d: priorities.get(d.name, 999))

    committed = {}
    schedule = {}
    unscheduled = []

    for device in ordered:
        feasible = []
        for block in candidate_blocks(prices_df, device):
            fits = all(
                base_load_kw + committed.get(ts, 0.0) + block["power_kw"] <= site_limit_kw
                for ts in block["slots"]
            )
            if fits:
                feasible.append(block)

        if not feasible:
            unscheduled.append(device.name)
            continue

        best = min(feasible, key=lambda b: b["cost_eur"])
        schedule[device.name] = best
        for ts in best["slots"]:
            committed[ts] = committed.get(ts, 0.0) + best["power_kw"]

    total = sum(b["cost_eur"] for b in schedule.values())
    return {
        "schedule": schedule,
        "unscheduled": unscheduled,
        "total_cost_eur": total,
    }

from pathlib import Path

import pandas as pd
import streamlit as st

from advisor.planner import Device
from advisor.prices import read_prices
from advisor.priority import plan_by_priority

DATA_DIR = Path(__file__).resolve().parent / "data"
SAMPLE = DATA_DIR / "demo_sentetik_fiyat.csv"
UPLOADED = DATA_DIR / "yuklenen_fiyat.csv"

st.set_page_config(page_title="AI Energy Advisor", layout="wide")
st.title("AI Energy Advisor: Cihaz Planlayıcı")
st.caption(
    "Bu bir simülasyondur ve tasarruf garantisi vermez. "
    "Eksik fiyatlar tahmin edilmez."
)

uploaded = st.file_uploader(
    "Fiyat CSV'si (sütunlar: timestamp_utc, price_eur_mwh). Boş bırakırsan sentetik demo verisi kullanılır (gerçek fiyat değildir).",
    type=["csv"],
)

if uploaded is not None:
    UPLOADED.write_bytes(uploaded.getvalue())
    price_path = UPLOADED
else:
    price_path = SAMPLE

try:
    prices = read_prices(price_path)
except Exception as exc:
    st.error(f"Fiyat dosyası okunamadı: {exc}")
    st.stop()

if prices.empty:
    st.error("Fiyat dosyasında kullanılabilir satır yok.")
    st.stop()

window_start = prices["timestamp_utc"].min()
window_end = prices["timestamp_utc"].max() + pd.Timedelta(minutes=15)
st.caption(f"Plan penceresi: {window_start} ile {window_end} arası (UTC)")

col1, col2 = st.columns(2)
site_limit = col1.number_input(
    "Site güç limiti (kW)", min_value=0.5, value=3.0, step=0.5
)
base_load = col2.number_input(
    "Sabit ev yükü (kW). Maliyete dahil değildir.",
    min_value=0.0, value=0.0, step=0.5,
)

default_devices = pd.DataFrame([
    {"Ad": "EV", "Enerji (kWh)": 0.5, "Güç (kW)": 2.0,
     "Öncelik": 1, "Son teslim (ISO, opsiyonel)": ""},
    {"Ad": "Batarya", "Enerji (kWh)": 0.5, "Güç (kW)": 2.0,
     "Öncelik": 2, "Son teslim (ISO, opsiyonel)": ""},
])

st.subheader("Cihazlar")
st.caption("Öncelik 1 en yüksektir. Son teslim boşsa kısıt yoktur. Örnek: 2026-10-27T20:30:00Z")
edited = st.data_editor(default_devices, num_rows="dynamic", key="devices")

if st.button("Planla", type="primary"):
    devices = []
    priorities = {}
    for _, row in edited.iterrows():
        if pd.isna(row["Ad"]) or pd.isna(row["Enerji (kWh)"]) or pd.isna(row["Güç (kW)"]):
            continue
        name = str(row["Ad"]).strip()
        deadline_raw = row["Son teslim (ISO, opsiyonel)"]
        deadline = None
        if isinstance(deadline_raw, str) and deadline_raw.strip():
            deadline = deadline_raw.strip()
        devices.append(Device(
            name=name,
            required_kwh=float(row["Enerji (kWh)"]),
            power_kw=float(row["Güç (kW)"]),
            window_start=str(window_start),
            window_end=str(window_end),
            deadline=deadline,
        ))
        priorities[name] = int(row["Öncelik"]) if not pd.isna(row["Öncelik"]) else 999

    if not devices:
        st.warning("En az bir cihaz girin.")
        st.stop()

    try:
        result = plan_by_priority(
            prices,
            devices,
            site_limit_kw=site_limit,
            priorities=priorities,
            base_load_kw=base_load,
        )
    except ValueError as exc:
        st.error(str(exc))
        st.stop()

    st.subheader("Plan")
    rows = []
    for name, blk in result["schedule"].items():
        start = blk["slots"][0]
        end = blk["slots"][-1] + pd.Timedelta(minutes=15)
        rows.append({
            "Cihaz": name,
            "Başlangıç (UTC)": start,
            "Bitiş (UTC)": end,
            "Güç (kW)": blk["power_kw"],
            "Dilim sayısı": len(blk["slots"]),
            "Maliyet (EUR)": round(blk["cost_eur"], 4),
        })

    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True)
        st.download_button(
            "Planı CSV olarak indir",
            pd.DataFrame(rows).to_csv(index=False).encode("utf-8-sig"),
            file_name="plan.csv",
            mime="text/csv",
        )
    else:
        st.info("Hiçbir cihaz planlanamadı.")

    st.metric("Toplam maliyet (EUR)", f"{result['total_cost_eur']:.4f}")

    if result["unscheduled"]:
        st.warning(
            "Planlanamayan cihazlar: " + ", ".join(result["unscheduled"]) +
            ". Öncelik sırasına göre önce planlanan cihazlar boşlukları kullandı "
            "ya da kısıtlar uymadı."
        )

    st.caption(
        "Maliyet yalnızca planlanan cihazların elektrik piyasası maliyetidir. "
        "Vergiler, şebeke ücretleri ve sabit ev yükünün maliyeti dahil değildir."
    )

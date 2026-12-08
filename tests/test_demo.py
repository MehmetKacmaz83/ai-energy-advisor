import pandas as pd
from pathlib import Path
from advisor.prices import read_prices
DEMO = Path(__file__).resolve().parent.parent / "data" / "demo_sentetik_fiyat.csv"
def test_demo_dataset_is_complete_15_minute_series():
    df = read_prices(DEMO)
    assert len(df) == 768
    assert df["price_eur_mwh"].isna().sum() == 0
    gaps = df["timestamp_utc"].diff().dropna()
    assert (gaps == pd.Timedelta(minutes=15)).all()

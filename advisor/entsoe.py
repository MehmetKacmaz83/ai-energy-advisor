import argparse
import os
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

import pandas as pd

from advisor.prices import read_prices
from advisor.tls import use_system_certs

API = "https://web-api.tp.entsoe.eu/api"
ESTONIA_EIC = "10Y1001A1001A39I"
SLOT = pd.Timedelta(minutes=15)
CHUNK = timedelta(hours=6)


def parse_publication(xml_bytes):
    """ENTSO-E XML'inden {UTC zaman: fiyat} sözlüğü ve atlanan saatlik dilim sayısını döndürür."""
    root = ET.fromstring(xml_bytes)
    prices = {}
    skipped_hourly = 0

    for series in root.iter():
        if not series.tag.endswith("TimeSeries"):
            continue
        for period in series:
            if not period.tag.endswith("Period"):
                continue
            start_text = None
            resolution = None
            points = []
            for child in period.iter():
                tag = child.tag.split("}")[-1]
                if tag == "start" and start_text is None:
                    start_text = child.text
                elif tag == "resolution":
                    resolution = child.text
                elif tag == "Point":
                    pos = amount = None
                    for item in child:
                        name = item.tag.split("}")[-1]
                        if name == "position":
                            pos = int(item.text)
                        elif name == "price.amount":
                            amount = float(item.text)
                    points.append((pos, amount))

            if start_text is None or resolution is None:
                continue
            if resolution == "PT60M":
                skipped_hourly += len(points)
                continue
            if resolution != "PT15M":
                continue

            base = datetime.strptime(start_text, "%Y-%m-%dT%H:%MZ").replace(tzinfo=timezone.utc)
            for pos, amount in points:
                if pos is None or amount is None:
                    continue
                ts = pd.Timestamp(base) + SLOT * (pos - 1)
                prices[ts] = amount

    return prices, skipped_hourly


def fetch_range(start, end, token):
    """[start, end) aralığını 6 saatlik parçalar halinde çeker."""
    found = {}
    skipped = 0
    cursor = start
    while cursor < end:
        chunk_end = min(cursor + CHUNK, end)
        params = {
            "securityToken": token,
            "documentType": "A44",
            "in_Domain": ESTONIA_EIC,
            "out_Domain": ESTONIA_EIC,
            "periodStart": cursor.strftime("%Y%m%d%H%M"),
            "periodEnd": chunk_end.strftime("%Y%m%d%H%M"),
        }
        url = API + "?" + urllib.parse.urlencode(params)
        try:
            with urllib.request.urlopen(url, timeout=60) as resp:
                body = resp.read()
            prices, skip = parse_publication(body)
            found.update(prices)
            skipped += skip
            print(f"  {cursor:%Y-%m-%d %H:%M} - {chunk_end:%Y-%m-%d %H:%M}: {len(prices)} dilim")
        except Exception as exc:
            print(f"  {cursor:%Y-%m-%d %H:%M}: HATA ({type(exc).__name__}), bu parca atlandi")
        cursor = chunk_end
    return found, skipped


def merge_into_csv(csv_path, new_prices, start, end):
    """Sadece eksik zamanları ekler. Döndürür: (eklenen_sayisi, kalan_eksikler)."""
    if csv_path.exists():
        df = read_prices(csv_path)
    else:
        df = pd.DataFrame(columns=["timestamp_utc", "price_eur_mwh"])

    existing = set(df["timestamp_utc"]) if not df.empty else set()
    new_rows = [
        {"timestamp_utc": ts, "price_eur_mwh": price}
        for ts, price in sorted(new_prices.items())
        if ts not in existing and start <= ts < end
    ]
    if new_rows:
        df = pd.concat([df, pd.DataFrame(new_rows)], ignore_index=True)
    df = df.sort_values("timestamp_utc").reset_index(drop=True)
    df.to_csv(csv_path, index=False)

    expected = pd.date_range(start, end - SLOT, freq="15min", tz="UTC")
    present = set(df["timestamp_utc"])
    still_missing = [ts for ts in expected if ts not in present]
    return len(new_rows), still_missing


def main():
    from pathlib import Path

    use_system_certs()

    parser = argparse.ArgumentParser()
    parser.add_argument("--start", required=True, help="YYYY-MM-DD (UTC)")
    parser.add_argument("--end", required=True, help="YYYY-MM-DD (UTC, bu gün dahil değil)")
    parser.add_argument("--csv", required=True)
    args = parser.parse_args()

    token = os.getenv("ENTSOE_API_TOKEN", "").strip()
    if not token:
        print("HATA: ENTSOE_API_TOKEN ortam değişkeni bulunamadı. CSV değiştirilmedi.")
        return 1

    start = pd.Timestamp(args.start, tz="UTC")
    end = pd.Timestamp(args.end, tz="UTC")
    csv_path = Path(args.csv)

    print(f"ENTSO-E sorgusu: {start} -> {end}")
    new_prices, skipped = fetch_range(start.to_pydatetime(), end.to_pydatetime(), token)
    print(f"Çekilen 15 dk dilim: {len(new_prices)}")
    if skipped:
        print(f"Atlanan saatlik dilim (uydurulmadı): {skipped}")

    added, missing = merge_into_csv(csv_path, new_prices, start, end)
    print(f"CSV'ye eklenen yeni satır: {added}")
    print(f"Aralıkta hâlâ eksik kalan dilim: {len(missing)}")
    for ts in missing[:20]:
        print("  ", ts)
    if len(missing) > 20:
        print(f"   ... ve {len(missing) - 20} dilim daha")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

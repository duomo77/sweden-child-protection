"""Download Kolada API v3 KPIs cleanly year-by-year for all 290 Swedish municipalities (type K)."""
import json
import time
import urllib.request
from pathlib import Path

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
HEADERS = {"User-Agent": "Mozilla/5.0 (Academic Research Replication)"}

MUNIS = {m["id"] for m in json.loads((RAW / "kolada_municipalities.json").read_text(encoding="utf-8"))}
assert len(MUNIS) == 290, f"Expected 290 municipalities, got {len(MUNIS)}"

SPECS = {
    "U33401": [2021, 2022, 2023, 2024, 2025],
    "U33402": [2021, 2022, 2023, 2024],
    "N02926": [2015, 2021, 2022, 2023, 2024, 2025],
    "N30223": [2021, 2022, 2023, 2024, 2025],
    "U33816": [2021, 2022, 2023, 2024, 2025],
    "N00905": [2015, 2023, 2024],
    "N02280": [2023, 2024],
    "N01455": [2015, 2023, 2024],
    "N01951": [2015, 2021, 2022, 2023, 2024, 2025],
    "N33016": [2024, 2025],
    "N30005": [2024, 2025],
    "N03067": [2024, 2025],
    "N03010": [2024, 2025],
}


def fetch_year(kpi: str, year: int):
    url = f"https://api.kolada.se/v3/data/kpi/{kpi}/year/{year}"
    rows = []
    while url:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=60) as resp:
            obj = json.loads(resp.read().decode("utf-8"))
        for r in obj.get("values", []):
            if r.get("municipality") in MUNIS:
                rows.append(r)
        url = obj.get("next_page")
        if url:
            time.sleep(0.1)
    return rows


def main():
    for kpi, years in SPECS.items():
        all_rows = []
        counts = {}
        for y in years:
            r = fetch_year(kpi, y)
            all_rows.extend(r)
            t_nonnull = sum(
                1 for row in r
                if any(v["gender"] == "T" and v["value"] is not None for v in row.get("values", []))
            )
            counts[y] = t_nonnull
            time.sleep(0.08)
        out = RAW / f"kolada_{kpi}_clean.json"
        out.write_text(json.dumps(all_rows, ensure_ascii=False), encoding="utf-8")
        print(f"{kpi}: {counts}", flush=True)


if __name__ == "__main__":
    main()

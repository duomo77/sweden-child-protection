"""Download official Swedish municipal statistics from Kolada API v3, SCB API v2, and Socialstyrelsen."""
import json
import os
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

HEADERS = {"User-Agent": "Mozilla/5.0 (Academic Research Replication)"}


def fetch_json(url: str, data: bytes | None = None, content_type: str | None = None):
    hdrs = dict(HEADERS)
    if content_type:
        hdrs["Content-Type"] = content_type
    req = urllib.request.Request(url, data=data, headers=hdrs)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_file(url: str, dest: Path):
    if dest.exists() and dest.stat().st_size > 0:
        print(f"SKIP existing {dest.name} ({dest.stat().st_size} bytes)")
        return
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=90) as resp:
        dest.write_bytes(resp.read())
    print(f"SAVED {dest.name} ({dest.stat().st_size} bytes)")


def fetch_kolada_all_pages(url: str):
    values = []
    next_url = url
    while next_url:
        obj = fetch_json(next_url)
        values.extend(obj.get("values", []))
        next_url = obj.get("next_page")
        if next_url:
            time.sleep(0.15)
    return values


def main():
    # 1. Socialstyrelsen 2026 VIND28 official workbook + Metodbeskrivning
    fetch_file(
        "https://www.socialstyrelsen.se/contentassets/11a181f7bb3f4fd3b827c842b7df21c9/2026-6-10349.xlsx",
        RAW / "socialstyrelsen_2026_6_10349.xlsx",
    )

    # 2. Kolada municipalities list (type K)
    muni_path = RAW / "kolada_municipalities.json"
    if not muni_path.exists():
        munis = fetch_kolada_all_pages("https://api.kolada.se/v3/municipality?type=K")
        muni_path.write_text(json.dumps(munis, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"SAVED {muni_path.name} ({len(munis)} municipalities)")
    else:
        print(f"SKIP {muni_path.name}")

    # 3. Search Kolada for child-welfare statutory 4-month duration KPIs
    kpi_search_path = RAW / "kolada_kpi_search_utredning.json"
    if not kpi_search_path.exists():
        q = urllib.parse.quote("utredning")
        kpis = fetch_kolada_all_pages(f"https://api.kolada.se/v3/kpi?title={q}")
        kpi_search_path.write_text(json.dumps(kpis, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"SAVED {kpi_search_path.name} ({len(kpis)} KPIs matching 'utredning')")
    else:
        print(f"SKIP {kpi_search_path.name}")

    # 4. Kolada KPI data needed for Case 1, Case 2, socioeconomic & fiscal controls
    kolada_specs = {
        "U33401": "2021,2022,2023,2024,2025",
        "U33402": "2021,2022,2023,2024,2025",
        "N02926": "2015,2021,2022,2023,2024,2025",
        "N30223": "2021,2022,2023,2024,2025",
        "U33816": "2021,2022,2023,2024,2025",
        "N00905": "2015,2023,2024,2025",
        "N02280": "2023,2024,2025",
        "N01455": "2015,2023,2024,2025",
        "N01951": "2015,2021,2022,2023,2024,2025",
        "N33016": "2023,2024,2025",
        "N30005": "2023,2024,2025",
        "N03067": "2023,2024,2025",
        "N03010": "2023,2024,2025",
        # Also check U33403 / U33404 if they exist (e.g., >4 months investigation share)
    }
    for kpi, years in kolada_specs.items():
        out = RAW / f"kolada_{kpi}.json"
        if out.exists():
            print(f"SKIP {out.name}")
            continue
        url = f"https://api.kolada.se/v3/data/kpi/{kpi}/year/{years}"
        vals = fetch_kolada_all_pages(url)
        out.write_text(json.dumps(vals, ensure_ascii=False), encoding="utf-8")
        print(f"SAVED {out.name} ({len(vals)} rows)")
        time.sleep(0.15)

    # 5. SCB Storstadsomraden codelist
    stor_path = RAW / "scb_storstadsomraden.json"
    if not stor_path.exists():
        stor = fetch_json("https://statistikdatabasen.scb.se/api/v2/codeLists/agg_RegionStoromr05-_1?lang=sv")
        stor_path.write_text(json.dumps(stor, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"SAVED {stor_path.name}")
    else:
        print(f"SKIP {stor_path.name}")

    # 6. SCB TAB4824 metadata + data (2015, 2021, 2022, 2023, 2024; ages 0-20; all 290 munis)
    meta_path = RAW / "scb_tab4824_meta.json"
    if not meta_path.exists():
        meta = fetch_json("https://statistikdatabasen.scb.se/api/v2/tables/TAB4824/metadata?lang=sv")
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"SAVED {meta_path.name}")
    else:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        print(f"SKIP {meta_path.name}")

    # Inspect metadata variable names & codes for TAB4824
    dims = meta.get("dimension", {})
    print("SCB TAB4824 dimensions:", list(dims.keys()))
    for k, v in dims.items():
        idx = list(v.get("category", {}).get("index", {}).keys())
        print(f"  {k}: {len(idx)} codes, sample={idx[:8]}")

    # Query TAB4824 for 290 municipalities (4-digit codes), ages 0..20, years 2015, 2021-2024
    tab_path = RAW / "scb_tab4824_data.json"
    if not tab_path.exists():
        region_codes = [c for c in dims["Region"]["category"]["index"].keys() if len(c) == 4 and c.isdigit() and c != "0000"]
        age_codes = [str(a) for a in range(0, 21) if str(a) in dims["Alder"]["category"]["index"]]
        bg_codes = list(dims["UtlBakgrund"]["category"]["index"].keys()) if "UtlBakgrund" in dims else []
        # Find exact background dimension key
        bg_key = None
        for k in dims.keys():
            if "bakgr" in k.lower() or "utl" in k.lower():
                bg_key = k
                bg_codes = list(dims[k]["category"]["index"].keys())
                break
        sex_key = "Kon" if "Kon" in dims else [k for k in dims if "kon" in k.lower()][0]
        sex_codes = list(dims[sex_key]["category"]["index"].keys())
        time_key = "Tid" if "Tid" in dims else [k for k in dims if "tid" in k.lower()][0]
        avail_years = set(dims[time_key]["category"]["index"].keys())
        req_years = [y for y in ["2015", "2021", "2022", "2023", "2024", "2025"] if y in avail_years]
        print(f"Querying SCB TAB4824: regions={len(region_codes)}, ages={len(age_codes)}, {bg_key}={bg_codes}, {sex_key}={sex_codes}, {time_key}={req_years}")

        # Fetch year by year to stay well below SCB cell limit (150k cells)
        all_years_data = {}
        for y in req_years:
            payload = {
                "selection": [
                    {"variableCode": "Region", "valueCodes": region_codes},
                    {"variableCode": bg_key, "valueCodes": bg_codes},
                    {"variableCode": "Alder", "valueCodes": age_codes},
                    {"variableCode": sex_key, "valueCodes": sex_codes},
                    {"variableCode": time_key, "valueCodes": [y]},
                ]
            }
            url = "https://statistikdatabasen.scb.se/api/v2/tables/TAB4824/data?outputFormat=json-stat2"
            resp = fetch_json(url, data=json.dumps(payload).encode("utf-8"), content_type="application/json")
            all_years_data[y] = resp
            print(f"  Fetched SCB TAB4824 year {y}: {len(resp.get('value', []))} cells")
            time.sleep(0.5)
        tab_path.write_text(json.dumps(all_years_data, ensure_ascii=False), encoding="utf-8")
        print(f"SAVED {tab_path.name}")
    else:
        print(f"SKIP {tab_path.name}")


if __name__ == "__main__":
    main()

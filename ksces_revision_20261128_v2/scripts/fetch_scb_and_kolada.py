import json, urllib.request, time
from pathlib import Path
import numpy as np
import pandas as pd

OUT = Path(r"C:\Users\PRO\.gemini\antigravity\brain\9d6ae787-273c-4524-95c2-c8afc5a34009\scratch\official_data")
PKG = Path(r"C:\Users\PRO\.gemini\antigravity\brain\9d6ae787-273c-4524-95c2-c8afc5a34009\scratch\sweden_pkg")

# 1. Fetch SCB TAB4824 for all 290 municipalities, ages 0-20, UtlBakgrund 08/4/5/6, Kon 1/2, years 2015, 2022, 2023, 2024
d290 = pd.read_csv(PKG / "sweden_pdf_revision/national_290_extended.csv", dtype={"code": str, "county_code": str})
munis = sorted(d290["code"].unique().tolist())
print(f"Target 290 municipalities: {len(munis)}, first={munis[0]}, last={munis[-1]}")

url_scb = "https://statistikdatabasen.scb.se/api/v2/tables/TAB4824/data?outputFormat=json-stat2"
ages = [str(a) for a in range(0, 21)]  # 0 to 20 inclusive

# Query year by year to stay well within SCB cell limit (290 * 4 * 21 * 2 = 48,720 cells per year < 150,000 limit)
all_rows = []
for yr in ["2015", "2022", "2023", "2024"]:
    payload = {
        "selection": [
            {"variableCode": "Region", "valueCodes": munis},
            {"variableCode": "UtlBakgrund", "valueCodes": ["08", "4", "5", "6"]},
            {"variableCode": "Alder", "valueCodes": ages},
            {"variableCode": "Kon", "valueCodes": ["1", "2"]},
            {"variableCode": "ContentsCode", "valueCodes": ["000001NT"]},
            {"variableCode": "Tid", "valueCodes": [yr]},
        ]
    }
    req = urllib.request.Request(
        url_scb,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        js = json.loads(resp.read().decode("utf-8"))
    dims = js["id"]
    sizes = js["size"]
    vals = np.array(js["value"], dtype=float).reshape(sizes)
    # dims order: ['Region', 'UtlBakgrund', 'Alder', 'Kon', 'ContentsCode', 'Tid']
    print(f"SCB {yr}: dims={dims}, shape={vals.shape}, nulls={np.isnan(vals).sum()}")
    idx_reg = list(js["dimension"]["Region"]["category"]["index"].keys())
    idx_bg = list(js["dimension"]["UtlBakgrund"]["category"]["index"].keys())
    idx_age = list(js["dimension"]["Alder"]["category"]["index"].keys())
    # Sum over Kon (axis=3), squeeze ContentsCode(4) and Tid(5)
    v_sum_kon = vals.sum(axis=3)[:, :, :, 0, 0]  # shape (Region, UtlBakgrund, Alder)
    # Age masks
    age_ints = np.array([int(a) for a in idx_age])
    mask_0_17 = age_ints <= 17
    mask_0_20 = age_ints <= 20
    bg_pos = {b: i for i, b in enumerate(idx_bg)}
    for r_i, code in enumerate(idx_reg):
        row = {"code": code, "year": int(yr)}
        for suffix, mask in [("17", mask_0_17), ("20", mask_0_20)]:
            A = v_sum_kon[r_i, bg_pos["08"], mask].sum()
            B = v_sum_kon[r_i, bg_pos["4"], mask].sum()
            C = v_sum_kon[r_i, bg_pos["5"], mask].sum()
            E = v_sum_kon[r_i, bg_pos["6"], mask].sum()
            tot = A + B + C + E
            swe = B + C + E
            row[f"A_{suffix}"] = A
            row[f"B_{suffix}"] = B
            row[f"C_{suffix}"] = C
            row[f"E_{suffix}"] = E
            row[f"F_{suffix}"] = 100.0 * (A + B) / tot if tot > 0 else np.nan
            row[f"P_{suffix}"] = 100.0 * (B + C) / swe if swe > 0 else np.nan
            row[f"Q_{suffix}"] = 100.0 * B / swe if swe > 0 else np.nan
        all_rows.append(row)
    time.sleep(0.5)

df_scb = pd.DataFrame(all_rows)
df_scb.to_csv(OUT / "national_child_background_panel.csv", index=False)
print("Saved national_child_background_panel.csv:", len(df_scb), "rows")

# Cross-check against existing Metro51_panel.csv!
mp = pd.read_csv(PKG / "sweden_atlas/Metro51_panel.csv", dtype={"code": str})
chk = mp[mp["year"].between(2022, 2024)].merge(df_scb, on=["code", "year"], how="left")
for col_old, col_new in [("F_pct", "F_17"), ("P_pct", "P_17"), ("Q_pct", "Q_17")]:
    diff = (chk[col_old] - chk[col_new]).abs()
    print(f"Metro51 cross-check {col_old} vs {col_new}: max_abs_diff={diff.max():.6f}, mean_abs_diff={diff.mean():.6f}")

# 2. Fetch Kolada U33402 (2022-2024 median investigation duration)
u2_rows = []
for yr in [2022, 2023, 2024]:
    u_url = f"https://api.kolada.se/v3/data/kpi/U33402/year/{yr}"
    with urllib.request.urlopen(u_url, timeout=30) as resp:
        kj = json.loads(resp.read().decode("utf-8"))
    for item in kj.get("values", []):
        m_id = str(item.get("municipality", ""))
        if len(m_id) == 4 and m_id in set(munis):
            for v in item.get("values", []):
                if v.get("gender") == "T" and v.get("value") is not None:
                    u2_rows.append({"code": m_id, "year": yr, "U33402_median": float(v["value"])})
df_u2 = pd.DataFrame(u2_rows)
df_u2.to_csv(OUT / "kolada_u33402_median.csv", index=False)
print("Saved kolada_u33402_median.csv:", df_u2.groupby("year").size().to_dict())

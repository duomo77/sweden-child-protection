import warnings
warnings.filterwarnings("ignore")
from pathlib import Path
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy.stats import t as tdist

OUT = Path(r"C:\Users\PRO\.gemini\antigravity\brain\9d6ae787-273c-4524-95c2-c8afc5a34009\scratch\official_data")
PKG = Path(r"C:\Users\PRO\.gemini\antigravity\brain\9d6ae787-273c-4524-95c2-c8afc5a34009\scratch\sweden_pkg")

scb = pd.read_csv(OUT / "national_child_background_panel.csv", dtype={"code": str})
d290 = pd.read_csv(PKG / "sweden_pdf_revision/national_290_extended.csv", dtype={"code": str, "county_code": str})
kp = pd.read_csv(PKG / "sweden_atlas/Kolada_panel.csv", dtype={"code": str})
mp = pd.read_csv(PKG / "sweden_atlas/Metro51_panel.csv", dtype={"code": str})

print("=== 1. SCB TAB4824 NATIONWIDE COVERAGE & CROSS-VALIDATION ===")
print("SCB rows:", len(scb), "unique codes:", scb["code"].nunique(), "years:", sorted(scb["year"].unique()))
print("Any nulls in F_17/P_17/Q_17/Q_20:", scb[["F_17","P_17","Q_17","F_20","P_20","Q_20"]].isna().sum().to_dict())

# Cross-validate against Metro51_panel.csv (2022-2024)
chk = mp[mp["year"].between(2022, 2024)].merge(scb, on=["code", "year"], how="left")
for old_c, new_c in [("F_pct", "F_17"), ("P_pct", "P_17"), ("Q_pct", "Q_17")]:
    diff = (chk[old_c] - chk[new_c]).abs()
    print(f"  Metro51 cross-check {old_c} vs {new_c}: max_abs_diff={diff.max():.6f}, mean_abs_diff={diff.mean():.6f}")

# Check B05 Upplands-Bro & Nynäshamn exact ratio decomposition (2022->2024)
print("\n=== 2. B05 RATIO DECOMPOSITION CHECK (2022->2024, 0-17) ===")
for name, code in [("Upplands-Bro", "0139"), ("Nynäshamn", "0192")]:
    s22 = scb[(scb["code"]==code) & (scb["year"]==2022)].iloc[0]
    s24 = scb[(scb["code"]==code) & (scb["year"]==2024)].iloc[0]
    B0, S0 = s22["B_17"], s22["B_17"]+s22["C_17"]+s22["E_17"]
    B1, S1 = s24["B_17"], s24["B_17"]+s24["C_17"]+s24["E_17"]
    dQ = s24["Q_17"] - s22["Q_17"]
    num_c = 100.0 * 0.5*(1/S1 + 1/S0) * (B1 - B0)
    den_c = 100.0 * 0.5*(B1 + B0) * (1/S1 - 1/S0)
    print(f"  {name} ({code}): B {int(B0)}->{int(B1)}, S {int(S0)}->{int(S1)} | dQ={dQ:+.4f}, num={num_c:+.4f}, den={den_c:+.4f}, sum={num_c+den_c:+.4f}")

# Merge SCB 2022-2024 with Kolada_panel 2022-2024 + metro flag
k22_24 = kp[kp["year"].between(2022, 2024)].merge(scb, on=["code", "year"], how="left").merge(
    d290[["code", "SCB2015", "income2015", "poverty2015", "N01951_2025"]], on="code", how="left"
)
k22_24["is_metro"] = k22_24["metro"].isin(["Stockholm", "Göteborg", "Malmö"]).astype(int)
k22_24["logpop"] = np.log(k22_24["N01951_2025"])

def run_twfe(df, ycol, xcols, wcol=None):
    sub = df.dropna(subset=[ycol] + xcols + ([wcol] if wcol else [])).copy()
    sub = sub[sub.groupby("code")["year"].transform("count") >= 2].copy()
    f = f"{ycol} ~ " + " + ".join(xcols) + " + C(code) + C(year)"
    if wcol is None:
        fit = smf.ols(f, data=sub).fit(cov_type="cluster", cov_kwds={"groups": sub["code"], "use_correction": True})
    else:
        fit = smf.wls(f, data=sub, weights=sub[wcol]).fit(cov_type="cluster", cov_kwds={"groups": sub["code"], "use_correction": True})
    G = sub["code"].nunique(); crit = tdist.ppf(0.975, G - 1)
    out = {}
    for x in xcols:
        b = fit.params[x]; se = fit.bse[x]; p = 2*tdist.sf(abs(b/se), G-1)
        out[x] = (b, se, b-crit*se, b+crit*se, p, int(fit.nobs), G)
    return out

print("\n=== 3. NATIONWIDE 290-MUNI CROSS-SECTION (2024, HC3) ===")
k24 = k22_24[(k22_24["year"]==2024) & (k22_24["U33401_days"].notna())].copy()
for col in ["N02926_pct", "F_17", "P_17", "Q_17", "Q_20"]:
    fit = smf.ols(f"U33401_days ~ {col}", data=k24).fit(cov_type="HC3")
    b = fit.params[col]; se = fit.bse[col]; df_r = int(fit.df_resid); crit = tdist.ppf(0.975, df_r)
    p = 2*tdist.sf(abs(b/se), df_r)
    print(f"  National 2024 CS {col:10s}: b={b:+.3f}, 95% CI [{b-crit*se:+.3f}, {b+crit*se:+.3f}], p={p:.3f}, N={int(fit.nobs)}")

print("\n=== 4. NATIONWIDE 290-MUNI TWFE (2022-2024): F, P, Q (0-17 & 0-20) ===")
for col in ["N02926_pct", "F_17", "P_17", "Q_17", "F_20", "P_20", "Q_20"]:
    r = run_twfe(k22_24, "U33401_days", [col])[col]
    print(f"  National TWFE {col:10s}: b={r[0]:+.2f}, 95% CI [{r[2]:+.2f}, {r[3]:+.2f}], p={r[4]:.4f}, N/G={r[5]}/{r[6]}")

print("\n=== 5. METRO 51 TWFE (2022-2024): 0-17 vs 0-20 AGE-MATCHED SENSITIVITY ===")
m22_24 = k22_24[k22_24["is_metro"]==1].copy()
for col in ["F_17", "P_17", "Q_17", "F_20", "P_20", "Q_20"]:
    r = run_twfe(m22_24, "U33401_days", [col])[col]
    print(f"  Metro51 TWFE  {col:10s}: b={r[0]:+.2f}, 95% CI [{r[2]:+.2f}, {r[3]:+.2f}], p={r[4]:.4f}, N/G={r[5]}/{r[6]}")

print("\n=== 6. FORMAL INTERACTION TEST: Q x METRO (0-17 & 0-20) & NON-METRO Q ===")
for col in ["F_17", "P_17", "Q_17", "Q_20"]:
    k22_24[f"{col}_x_m"] = k22_24[col] * k22_24["is_metro"]
    r_nm = run_twfe(k22_24[k22_24["is_metro"]==0], "U33401_days", [col])[col]
    r_int = run_twfe(k22_24, "U33401_days", [col, f"{col}_x_m"])
    ri = r_int[f"{col}_x_m"]
    print(f"  {col:5s} | Non-metro: {r_nm[0]:+.2f} [{r_nm[2]:+.2f},{r_nm[3]:+.2f}] p={r_nm[4]:.3f} ({r_nm[5]}/{r_nm[6]}) | Interaction xMetro: {ri[0]:+.2f} [{ri[2]:+.2f},{ri[3]:+.2f}] p={ri[4]:.3f} ({ri[5]}/{ri[6]})")

# IPW for National Q_17 TWFE (2022-2024)
k22_24["rep"] = k22_24["U33401_days"].notna().astype(int)
rep_m = smf.logit("rep ~ SCB2015 + income2015 + poverty2015 + logpop + is_metro + C(year)", data=k22_24).fit(disp=False)
k22_24["ipw"] = np.where(k22_24["rep"]==1, 1.0 / rep_m.predict(k22_24), np.nan)
r_nat_q_ipw = run_twfe(k22_24, "U33401_days", ["Q_17"], wcol="ipw")["Q_17"]
print(f"\n  National Q_17 IPW TWFE (2022-24): b={r_nat_q_ipw[0]:+.2f}, 95% CI [{r_nat_q_ipw[2]:+.2f}, {r_nat_q_ipw[3]:+.2f}], p={r_nat_q_ipw[4]:.4f}, N/G={r_nat_q_ipw[5]}/{r_nat_q_ipw[6]}")

# National balanced panel within-between for Q_17 (2022-2024)
bal = k22_24.dropna(subset=["U33401_days", "Q_17"]).copy()
bal = bal[bal.groupby("code")["year"].transform("count") == 3].copy()
bal["Q_bar"] = bal.groupby("code")["Q_17"].transform("mean")
bal["Q_w"] = bal["Q_17"] - bal["Q_bar"]
fit_wb = smf.ols("U33401_days ~ Q_w + Q_bar + C(year)", data=bal).fit(cov_type="cluster", cov_kwds={"groups": bal["code"], "use_correction": True})
G = bal["code"].nunique(); crit = tdist.ppf(0.975, G-1)
bw, bb = fit_wb.params["Q_w"], fit_wb.params["Q_bar"]
sew, seb = fit_wb.bse["Q_w"], fit_wb.bse["Q_bar"]
pw, pb = 2*tdist.sf(abs(bw/sew), G-1), 2*tdist.sf(abs(bb/seb), G-1)
diff_wb = bw - bb
cov_wb = fit_wb.cov_params()
sed = np.sqrt(cov_wb.loc["Q_w","Q_w"] + cov_wb.loc["Q_bar","Q_bar"] - 2*cov_wb.loc["Q_w","Q_bar"])
pd_wb = 2*tdist.sf(abs(diff_wb/sed), G-1)
print(f"\n=== 7. NATIONWIDE BALANCED PANEL WITHIN-BETWEEN Q_17 (N={len(bal)}, G={G}) ===")
print(f"  Within  b_W: {bw:+.2f} [{bw-crit*sew:+.2f}, {bw+crit*sew:+.2f}], p={pw:.3f}")
print(f"  Between b_B: {bb:+.2f} [{bb-crit*seb:+.2f}, {bb+crit*seb:+.2f}], p={pb:.3f}")
print(f"  Diff b_W-b_B: {diff_wb:+.2f} [{diff_wb-crit*sed:+.2f}, {diff_wb+crit*sed:+.2f}], p={pd_wb:.3f}")

# Check if kolada_u33402_median.csv exists and run median sensitivity!
u2_path = OUT / "kolada_u33402_median.csv"
if u2_path.exists():
    u2 = pd.read_csv(u2_path, dtype={"code": str})
    km = k22_24.merge(u2, on=["code", "year"], how="left")
    print("\n=== 8. A05 AUXILIARY: U33402 MEDIAN INVESTIGATION DURATION (2022-2024) ===")
    r_m_med = run_twfe(km[km["is_metro"]==1], "U33402_median", ["Q_17"])["Q_17"]
    r_n_med = run_twfe(km, "U33402_median", ["Q_17"])["Q_17"]
    print(f"  Metro51 Q_17 on U33402 Median : b={r_m_med[0]:+.2f} [{r_m_med[2]:+.2f}, {r_m_med[3]:+.2f}], p={r_m_med[4]:.4f}, N/G={r_m_med[5]}/{r_m_med[6]}")
    print(f"  National Q_17 on U33402 Median: b={r_n_med[0]:+.2f} [{r_n_med[2]:+.2f}, {r_n_med[3]:+.2f}], p={r_n_med[4]:.4f}, N/G={r_n_med[5]}/{r_n_med[6]}")

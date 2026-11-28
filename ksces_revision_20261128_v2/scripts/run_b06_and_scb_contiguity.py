import warnings, zipfile
warnings.filterwarnings("ignore")
from pathlib import Path
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy.stats import t as tdist
import shapefile
from shapely.geometry import shape

OUT = Path(r"C:\Users\PRO\.gemini\antigravity\brain\9d6ae787-273c-4524-95c2-c8afc5a34009\scratch\official_data")
PKG = Path(r"C:\Users\PRO\.gemini\antigravity\brain\9d6ae787-273c-4524-95c2-c8afc5a34009\scratch\sweden_pkg")

# 1. B06: Staffing & caseworker experience auxiliary check (2022-2024)
scb = pd.read_csv(OUT / "national_child_background_panel.csv", dtype={"code": str})
scb["pop_0_20"] = scb["A_20"] + scb["B_20"] + scb["C_20"] + scb["E_20"]
kp = pd.read_csv(PKG / "sweden_atlas/Kolada_panel.csv", dtype={"code": str})
n30 = pd.read_csv(OUT / "kolada_N30223.csv", dtype={"code": str})
u33 = pd.read_csv(OUT / "kolada_U33816.csv", dtype={"code": str})

k = kp[kp["year"].between(2022, 2024)].merge(scb, on=["code", "year"], how="left") \
    .merge(n30, on=["code", "year"], how="left") \
    .merge(u33, on=["code", "year"], how="left")
k["is_metro"] = k["metro"].isin(["Stockholm", "Göteborg", "Malmö"]).astype(int)
k["sw_per_1k_child"] = 1000.0 * k["N30223"] / k["pop_0_20"]

print("=== 1. B06 AUXILIARY CAPACITY DESCRIPTIVES (2022-2024) ===")
for sc, sub in [("National", k), ("Metro51", k[k["is_metro"]==1])]:
    print(f"  [{sc}] sw_per_1k_child: N={sub['sw_per_1k_child'].notna().sum()}, mean={sub['sw_per_1k_child'].mean():.2f}, SD={sub['sw_per_1k_child'].std():.2f}")
    print(f"  [{sc}] U33816 (exp %): N={sub['U33816'].notna().sum()}, mean={sub['U33816'].mean():.2f}, SD={sub['U33816'].std():.2f}")

def run_twfe(df, ycol, xcols):
    sub = df.dropna(subset=[ycol] + xcols).copy()
    sub = sub[sub.groupby("code")["year"].transform("count") >= 2].copy()
    fit = smf.ols(f"{ycol} ~ " + " + ".join(xcols) + " + C(code) + C(year)", data=sub).fit(
        cov_type="cluster", cov_kwds={"groups": sub["code"], "use_correction": True}
    )
    G = sub["code"].nunique(); crit = tdist.ppf(0.975, G-1)
    out = {}
    for x in xcols:
        b, se = fit.params[x], fit.bse[x]
        p = 2*tdist.sf(abs(b/se), G-1)
        out[x] = (b, b-crit*se, b+crit*se, p, int(fit.nobs), G)
    return out

print("\n=== 2. B06 TWFE WITH CAPACITY COVARIATES (SAME SAMPLE COMPARISON) ===")
for sc, sub in [("Metro51", k[k["is_metro"]==1]), ("National", k)]:
    common = sub.dropna(subset=["U33401_days", "Q_17", "sw_per_1k_child", "U33816"]).copy()
    r0 = run_twfe(common, "U33401_days", ["Q_17"])["Q_17"]
    r1 = run_twfe(common, "U33401_days", ["Q_17", "sw_per_1k_child", "U33816"])
    print(f"  [{sc}] Same-sample Q only  : b={r0[0]:+.2f} [{r0[1]:+.2f},{r0[2]:+.2f}] p={r0[3]:.4f} (N/G={r0[4]}/{r0[5]})")
    print(f"  [{sc}] + Staffing & Exp  Q : b={r1['Q_17'][0]:+.2f} [{r1['Q_17'][1]:+.2f},{r1['Q_17'][2]:+.2f}] p={r1['Q_17'][3]:.4f}")
    print(f"  [{sc}]   sw_per_1k_child   : b={r1['sw_per_1k_child'][0]:+.2f} [{r1['sw_per_1k_child'][1]:+.2f},{r1['sw_per_1k_child'][2]:+.2f}] p={r1['sw_per_1k_child'][3]:.4f}")
    print(f"  [{sc}]   U33816 (exp %)    : b={r1['U33816'][0]:+.2f} [{r1['U33816'][1]:+.2f},{r1['U33816'][2]:+.2f}] p={r1['U33816'][3]:.4f}")

# 2. D02: Official SCB Kommun_Sweref99TM Queen boundary contiguity Moran's I
bdir = OUT / "scb_kommun_shp"
bdir.mkdir(exist_ok=True)
with zipfile.ZipFile(OUT / "scb_boundaries.zip") as z1:
    z1.extract("Kommun_Sweref99TM.zip", bdir)
with zipfile.ZipFile(bdir / "Kommun_Sweref99TM.zip") as z2:
    z2.extractall(bdir)

shp_files = list(bdir.glob("*.shp"))
sf = shapefile.Reader(str(shp_files[0]), encoding="latin1")
fields = [f[0] for f in sf.fields[1:]]
print("\n=== 3. D02 OFFICIAL SCB BOUNDARY QUEEN CONTIGUITY MORAN'S I ===")
print("Shapefile:", shp_files[0].name, "records:", len(sf), "fields:", fields)
code_idx = fields.index("KnKod") if "KnKod" in fields else 0
geoms = {}
for sr in sf.iterShapeRecords():
    c = str(sr.record[code_idx]).strip().zfill(4)
    geoms[c] = shape(sr.shape.__geo_interface__).buffer(0)
print("Unique SCB boundary codes:", len(geoms))

d290 = pd.read_csv(PKG / "sweden_pdf_revision/national_290_extended.csv", dtype={"code": str, "county_code": str})
d290["foreign5"] = d290["SCB2015"]/5; d290["logpop"] = np.log(d290["N01951_2025"])
d290["income50k"] = d290["N00905_2024"]/50000; d290["child1000"] = d290["N33016_2025"]/1000
d290["net10000"] = d290["N03067_2025"]/10000; d290["tax10000"] = d290["N03010_2025"]/10000
d290["is_metro"] = d290["metro"].isin(["Stockholm","Göteborg","Malmö"]).astype(int)

# Compute L3 Pearson residual & U2024 OLS residual
d274 = d290.dropna(subset=["V2026"]).copy()
fml_l3 = "V2026 ~ foreign5 + logpop + income50k + N02280_2024 + N01455_2024 + child1000 + net10000 + tax10000"
phat = smf.logit(fml_l3, data=d274).fit(disp=False).predict(d274)
d274["l3_pearson"] = (d274["V2026"] - phat) / np.sqrt(phat * (1 - phat))

n195 = d290.dropna(subset=["U2024"]).copy()
n195["u_resid"] = smf.ols("U2024 ~ M2024", data=n195).fit().resid

# Precompute pairwise adjacency on all 290 codes (100m buffer tolerance in SWEREF99TM meters handles minor simplification gaps)
codes_all = sorted(geoms.keys())
adj = {c: set() for c in codes_all}
buffered = {c: geoms[c].buffer(250.0) for c in codes_all}
for i, c1 in enumerate(codes_all):
    g1 = buffered[c1]
    b1 = g1.bounds
    for j in range(i+1, len(codes_all)):
        c2 = codes_all[j]
        g2 = buffered[c2]
        b2 = g2.bounds
        if b1[2] < b2[0] or b2[2] < b1[0] or b1[3] < b2[1] or b2[3] < b1[1]:
            continue
        if g1.intersects(g2):
            adj[c1].add(c2); adj[c2].add(c1)

islands = [c for c, nb in adj.items() if len(nb) == 0]
print(f"SCB Queen contiguity: avg neighbors={np.mean([len(v) for v in adj.values()]):.2f}, islands={len(islands)} ({islands})")

def moran_queen(df_s, col, nperm=999, seed=20261128):
    sub_codes = df_s["code"].tolist()
    vals = df_s[col].to_numpy(dtype=float)
    code_to_idx = {c: i for i, c in enumerate(sub_codes)}
    n = len(sub_codes)
    W = np.zeros((n, n))
    for i, c in enumerate(sub_codes):
        nbs = [code_to_idx[nb] for nb in adj.get(c, set()) if nb in code_to_idx]
        if nbs:
            W[i, nbs] = 1.0 / len(nbs)
    keep = W.sum(axis=1) > 0
    W = W[np.ix_(keep, keep)]
    v = vals[keep]
    m = len(v)
    z = v - v.mean()
    denom = np.sum(z**2)
    I = (m / W.sum()) * (z @ (W @ z)) / denom
    rng = np.random.default_rng(seed)
    ge = 0
    for _ in range(nperm):
        zp = rng.permutation(z)
        Ip = (m / W.sum()) * (zp @ (W @ zp)) / denom
        if abs(Ip) >= abs(I):
            ge += 1
    return I, (ge + 1) / (nperm + 1), m

for label, df_s, col in [
    ("M2024 raw (SCB Queen)", d290, "M2024"),
    ("V2026 raw (SCB Queen)", d274, "V2026"),
    ("L3 Pearson resid (SCB Queen)", d274, "l3_pearson"),
    ("U2024 raw (SCB Queen)", n195, "U2024"),
    ("U2024 National OLS resid (SCB Queen)", n195, "u_resid"),
]:
    I, pv, m = moran_queen(df_s, col)
    print(f"  {label:38s}: N_conn={m:3d}, I={I:+.3f}, p={pv:.3f}")

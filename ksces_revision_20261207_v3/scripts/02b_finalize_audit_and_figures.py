"""Finalize singleton-aligned TWFE, exact analytic cluster sandwich for weighted fractional logit, and publication figures."""
import json
import sys
from pathlib import Path
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
import pandas as pd
import openpyxl
from scipy import stats
import statsmodels.api as sm
import statsmodels.formula.api as smf
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
RES = ROOT / "results"
FIG = ROOT / "figures"
FIG.mkdir(parents=True, exist_ok=True)

# Configure Korean font for matplotlib (Malgun Gothic on Windows)
plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False

from importlib.machinery import SourceFileLoader
mod02 = SourceFileLoader("mod02", str(ROOT / "scripts" / "02_run_enhanced_analysis.py")).load_module()


def twfe_exact(df: pd.DataFrame, y_col: str, x_col: str, w_col: str | None = None,
               group_col: str = "code", time_col: str = "year"):
    """TWFE dropping singleton units (matching fixest/original paper N/G exactly) with CR1 SE and t(G-1)."""
    cols = [y_col, x_col, group_col, time_col] + ([w_col] if w_col else [])
    sub = df[cols].dropna().copy()
    vc = sub[group_col].value_counts()
    keep = vc[vc >= 2].index
    sub = sub[sub[group_col].isin(keep)].copy()
    G = sub[group_col].nunique()
    N = len(sub)
    formula = f"{y_col} ~ {x_col} + C({group_col}) + C({time_col})"
    if w_col is None:
        mod = smf.ols(formula, data=sub).fit()
        ess = float(N)
    else:
        w = sub[w_col].values
        mod = smf.wls(formula, data=sub, weights=w).fit()
        ess = float((w.sum() ** 2) / np.sum(w ** 2))
    rob = mod.get_robustcov_results(cov_type="cluster", groups=sub[group_col].values, use_correction=True)
    idx = list(mod.params.index).index(x_col)
    b = float(rob.params[idx])
    se = float(rob.bse[idx])
    df_t = G - 1
    p = float(2.0 * stats.t.sf(abs(b / se), df=df_t))
    tc = float(stats.t.ppf(0.975, df=df_t))
    return {"N": N, "G": G, "coef": b, "se": se, "ci_lo": b - tc * se, "ci_hi": b + tc * se, "p": p, "ess": ess}


def exact_cluster_fractional_logit(df: pd.DataFrame, y_col: str, x_cols: list[str],
                                   cluster_col: str = "county", weights_col: str | None = None):
    """Papke-Wooldridge (1996) quasi-binomial GLM with EXACT analytic cluster-robust CR1 sandwich variance and AME."""
    cols = [y_col, cluster_col] + x_cols + ([weights_col] if weights_col else [])
    sub = df[cols].dropna().copy()
    X = sm.add_constant(sub[x_cols].astype(float)).values
    col_names = ["const"] + x_cols
    y = sub[y_col].astype(float).values
    clusters = sub[cluster_col].values
    uniq_c = np.unique(clusters)
    G = len(uniq_c)
    N, K = X.shape

    if weights_col is None:
        w = np.ones(N, dtype=float)
    else:
        w = sub[weights_col].astype(float).values
        w = w / np.mean(w)  # scale invariance

    # Fit QMLE via statsmodels GLM Binomial with var_weights=w (exact weighted score equation sum w_i (y_i - mu_i) x_i = 0)
    glm = sm.GLM(y, X, family=sm.families.Binomial(), var_weights=w)
    res = glm.fit()
    beta = res.params
    eta = X @ beta
    mu = 1.0 / (1.0 + np.exp(-eta))
    v = mu * (1.0 - mu)

    # Exact Bread: H = X' diag(w * v) X
    H = X.T @ ((w * v)[:, None] * X)
    H_inv = np.linalg.inv(H)

    # Exact Meat: sum_g (u_g u_g'), where u_g = sum_{i in g} w_i (y_i - mu_i) x_i
    scores = (w * (y - mu))[:, None] * X
    meat = np.zeros((K, K), dtype=float)
    for g in uniq_c:
        ug = scores[clusters == g].sum(axis=0)
        meat += np.outer(ug, ug)

    # CR1 finite-sample correction: (G / (G - 1)) * ((N - 1) / (N - K))
    scale = (G / (G - 1.0)) * ((N - 1.0) / (N - K))
    cov = scale * (H_inv @ meat @ H_inv)
    t_crit = float(stats.t.ppf(0.975, df=G - 1))

    w_ame = w / np.sum(w)
    out = {"N": N, "G": G, "ess": float((w.sum() ** 2) / np.sum(w ** 2)), "vars": {}}
    for j, name in enumerate(col_names):
        if name == "const":
            continue
        b = float(beta[j])
        se = float(np.sqrt(cov[j, j]))
        p_val = float(2.0 * stats.t.sf(abs(b / se), df=G - 1))
        or_val = float(np.exp(b))
        or_lo = float(np.exp(b - t_crit * se))
        or_hi = float(np.exp(b + t_crit * se))

        ame = float(np.sum(w_ame * v) * b) * 100.0
        d2p = v * (1.0 - 2.0 * mu)
        grad = np.sum((w_ame * b * d2p)[:, None] * X, axis=0)
        grad[j] += np.sum(w_ame * v)
        se_ame = float(np.sqrt(max(0.0, grad @ cov @ grad))) * 100.0
        p_ame = float(2.0 * stats.t.sf(abs(ame / se_ame), df=G - 1)) if se_ame > 0 else np.nan
        out["vars"][name] = {
            "coef": b, "se": se, "p": p_val,
            "or": or_val, "or_lo": or_lo, "or_hi": or_hi,
            "ame": ame, "ame_se": se_ame, "ame_lo": ame - t_crit * se_ame, "ame_hi": ame + t_crit * se_ame, "ame_p": p_ame,
        }
    return out


def main():
    munis_list = json.loads((RAW / "kolada_municipalities.json").read_text(encoding="utf-8"))
    muni_df = pd.DataFrame([{"code": m["id"], "name": m["title"], "county": m["id"][:2]} for m in munis_list])
    m2metro = mod02.load_scb_storstadsomraden()
    muni_df["metro"] = muni_df["code"].map(m2metro)
    muni_df["is_metro"] = muni_df["metro"].notna().astype(int)

    scb = mod02.load_scb_tab4824()
    u33401 = mod02.load_kolada_clean("U33401")
    u33402 = mod02.load_kolada_clean("U33402")
    n02926 = mod02.load_kolada_clean("N02926").rename(columns={"N02926": "M"})
    n00905 = mod02.load_kolada_clean("N00905")
    n02280 = mod02.load_kolada_clean("N02280")
    n01455 = mod02.load_kolada_clean("N01455")
    n01951 = mod02.load_kolada_clean("N01951")
    n33016 = mod02.load_kolada_clean("N33016")
    n30005 = mod02.load_kolada_clean("N30005")
    n03067 = mod02.load_kolada_clean("N03067")
    n03010 = mod02.load_kolada_clean("N03010")
    vind = mod02.load_vind28()

    # Build panel
    panel = scb.merge(muni_df, on="code", how="right")
    panel = panel.merge(u33401, on=["code", "year"], how="left")
    panel = panel.merge(u33402, on=["code", "year"], how="left")
    panel = panel.merge(n02926, on=["code", "year"], how="left")
    scb_lag = scb.copy()
    scb_lag["year"] = scb_lag["year"] + 1
    scb_lag = scb_lag.rename(columns={"F17": "F17_lag1", "P17": "P17_lag1", "Q17": "Q17_lag1", "pop20": "pop20_lag1"})
    m_lag = n02926.copy()
    m_lag["year"] = m_lag["year"] + 1
    m_lag = m_lag.rename(columns={"M": "M_lag1"})
    panel = panel.merge(scb_lag[["code", "year", "F17_lag1", "P17_lag1", "Q17_lag1", "pop20_lag1"]], on=["code", "year"], how="left")
    panel = panel.merge(m_lag[["code", "year", "M_lag1"]], on=["code", "year"], how="left")
    panel["sqrt_pop20"] = np.sqrt(panel["pop20"])
    panel["sqrt_pop20_lag1"] = np.sqrt(panel["pop20_lag1"])
    panel["skew_diff"] = panel["U33401"] - panel["U33402"]
    panel["over120_mean"] = np.where(panel["U33401"].notna(), (panel["U33401"] > 120.0).astype(float), np.nan)
    panel["excess120_mean"] = np.where(panel["U33401"].notna(), np.maximum(0.0, panel["U33401"] - 120.0), np.nan)

    p2224 = panel[panel["year"].isin([2022, 2023, 2024])].copy()
    p2224_metro = p2224[p2224["is_metro"] == 1].copy()
    p2224_nonmetro = p2224[p2224["is_metro"] == 0].copy()
    top3 = ["0139", "0192", "1407"]

    # 1. Exact singleton-dropped TWFE table (matching original paper's 126/43, 599/212, 593/210!)
    twfe_exact_res = {
        "metro_mean_Q17_unw": twfe_exact(p2224_metro, "U33401", "Q17"),
        "metro_mean_Q17_wls": twfe_exact(p2224_metro, "U33401", "Q17", "pop20"),
        "metro_mean_Q17_sqrt": twfe_exact(p2224_metro, "U33401", "Q17", "sqrt_pop20"),
        "metro_med_Q17_unw": twfe_exact(p2224_metro, "U33402", "Q17"),
        "metro_med_Q17_wls": twfe_exact(p2224_metro, "U33402", "Q17", "pop20"),
        "metro_med_Q17_sqrt": twfe_exact(p2224_metro, "U33402", "Q17", "sqrt_pop20"),
        "metro_med_Q17_wls_no_sthlm": twfe_exact(p2224_metro[p2224_metro["code"] != "0180"], "U33402", "Q17", "pop20"),
        "metro_med_Q17_unw_no_top3": twfe_exact(p2224_metro[~p2224_metro["code"].isin(top3)], "U33402", "Q17"),
        "metro_med_Q17_wls_no_top3": twfe_exact(p2224_metro[~p2224_metro["code"].isin(top3)], "U33402", "Q17", "pop20"),
        "metro_skew_Q17_unw": twfe_exact(p2224_metro, "skew_diff", "Q17"),
        "metro_skew_Q17_wls": twfe_exact(p2224_metro, "skew_diff", "Q17", "pop20"),
        "nat_mean_Q17_unw": twfe_exact(p2224, "U33401", "Q17"),
        "nat_mean_Q17_wls": twfe_exact(p2224, "U33401", "Q17", "pop20"),
        "nat_med_Q17_unw": twfe_exact(p2224, "U33402", "Q17"),
        "nat_med_Q17_wls": twfe_exact(p2224, "U33402", "Q17", "pop20"),
        "nat_med_Q17_sqrt": twfe_exact(p2224, "U33402", "Q17", "sqrt_pop20"),
        "nat_skew_Q17_wls": twfe_exact(p2224, "skew_diff", "Q17", "pop20"),
        "nonmetro_med_Q17_wls": twfe_exact(p2224_nonmetro, "U33402", "Q17", "pop20"),
        # Lagged (t-1: 2021-2023 -> 2022-2024 H1) exact singleton-dropped
        "metro_mean_Q17_lag1_unw": twfe_exact(p2224_metro, "U33401", "Q17_lag1"),
        "metro_mean_Q17_lag1_wls": twfe_exact(p2224_metro, "U33401", "Q17_lag1", "pop20_lag1"),
        "metro_mean_Q17_lag1_sqrt": twfe_exact(p2224_metro, "U33401", "Q17_lag1", "sqrt_pop20_lag1"),
        "metro_mean_Q17_lag1_no_top3": twfe_exact(p2224_metro[~p2224_metro["code"].isin(top3)], "U33401", "Q17_lag1"),
        "metro_mean_F17_lag1_unw": twfe_exact(p2224_metro, "U33401", "F17_lag1"),
        "metro_mean_F17_lag1_wls": twfe_exact(p2224_metro, "U33401", "F17_lag1", "pop20_lag1"),
        "metro_mean_M_lag1_unw": twfe_exact(p2224_metro, "U33401", "M_lag1"),
        "metro_med_Q17_lag1_unw": twfe_exact(p2224_metro, "U33402", "Q17_lag1"),
        "metro_med_Q17_lag1_wls": twfe_exact(p2224_metro, "U33402", "Q17_lag1", "pop20_lag1"),
        "nat_mean_Q17_lag1_unw": twfe_exact(p2224, "U33401", "Q17_lag1"),
        "nat_mean_Q17_lag1_wls": twfe_exact(p2224, "U33401", "Q17_lag1", "pop20_lag1"),
        "nat_med_Q17_lag1_unw": twfe_exact(p2224, "U33402", "Q17_lag1"),
        "nat_med_Q17_lag1_wls": twfe_exact(p2224, "U33402", "Q17_lag1", "pop20_lag1"),
        # Statutory 120d threshold exact singleton-dropped
        "metro_over120_unw": twfe_exact(p2224_metro, "over120_mean", "Q17"),
        "metro_over120_wls": twfe_exact(p2224_metro, "over120_mean", "Q17", "pop20"),
        "nat_over120_unw": twfe_exact(p2224, "over120_mean", "Q17"),
        "nat_over120_wls": twfe_exact(p2224, "over120_mean", "Q17", "pop20"),
        "metro_excess120_wls": twfe_exact(p2224_metro, "excess120_mean", "Q17", "pop20"),
        "nat_excess120_wls": twfe_exact(p2224, "excess120_mean", "Q17", "pop20"),
    }

    # LOO on exact 43-municipality metro median WLS
    sub_med = p2224_metro[["code", "year", "U33402", "Q17", "pop20"]].dropna()
    vc = sub_med["code"].value_counts()
    codes43 = sorted(vc[vc >= 2].index)
    loo_med43 = []
    for c in codes43:
        r = twfe_exact(p2224_metro[p2224_metro["code"] != c], "U33402", "Q17", "pop20")
        loo_med43.append({"code": c, "coef": r["coef"], "p": r["p"]})
    loo_df = pd.DataFrame(loo_med43)

    # 2. Exact analytic cluster-robust inclusive fractional logit (N=276)
    vpiv = vind.pivot(index="code", columns="year", values="val")
    vpiv.columns = [f"V{c}" for c in vpiv.columns]
    vpiv = vpiv.reset_index()
    c2 = muni_df.merge(vpiv, on="code", how="left")
    def add_col(df_base, df_src, yr, col_in, col_out):
        s = df_src[df_src["year"] == yr][["code", col_in]].rename(columns={col_in: col_out})
        return df_base.merge(s, on="code", how="left")
    c2 = add_col(c2, n02926, 2015, "M", "M15")
    c2 = add_col(c2, n02926, 2024, "M", "M24")
    c2 = add_col(c2, n01951, 2015, "N01951", "pop15")
    c2 = add_col(c2, n01951, 2024, "N01951", "pop24")
    c2 = add_col(c2, n00905, 2015, "N00905", "inc15")
    c2 = add_col(c2, n00905, 2024, "N00905", "inc24")
    c2 = add_col(c2, n01455, 2015, "N01455", "pov15")
    c2 = add_col(c2, n01455, 2024, "N01455", "pov24")
    c2 = add_col(c2, n02280, 2024, "N02280", "unemp24")
    c2 = add_col(c2, n33016, 2024, "N33016", "cw_spend24")
    c2 = add_col(c2, n03067, 2024, "N03067", "op_cost24")
    c2 = add_col(c2, n03010, 2024, "N03010", "tax_rev24")
    c2 = add_col(c2, scb, 2015, "F17", "F17_15")
    c2 = add_col(c2, scb, 2015, "Q17", "Q17_15")
    c2 = add_col(c2, scb, 2024, "F17", "F17_24")
    c2 = add_col(c2, scb, 2024, "Q17", "Q17_24")
    c2 = add_col(c2, scb, 2024, "pop20", "child_pop24")

    c2["M15_5"] = c2["M15"] / 5.0
    c2["M24_5"] = c2["M24"] / 5.0
    c2["F17_15_5"] = c2["F17_15"] / 5.0
    c2["Q17_15_5"] = c2["Q17_15"] / 5.0
    c2["F17_24_5"] = c2["F17_24"] / 5.0
    c2["Q17_24_5"] = c2["Q17_24"] / 5.0
    c2["ln_pop15"] = np.log(c2["pop15"])
    c2["ln_pop24"] = np.log(c2["pop24"])
    c2["inc15_50k"] = c2["inc15"] / 50000.0
    c2["inc24_50k"] = c2["inc24"] / 50000.0
    c2["cw_spend24_1k"] = c2["cw_spend24"] / 1000.0
    c2["op_cost24_10k"] = c2["op_cost24"] / 10000.0
    c2["tax_rev24_10k"] = c2["tax_rev24"] / 10000.0

    x_l3 = ["M15_5", "ln_pop24", "inc24_50k", "unemp24", "pov24", "cw_spend24_1k", "op_cost24_10k", "tax_rev24_10k"]
    x_base15 = ["M15_5", "ln_pop15", "inc15_50k", "pov15"]
    x_contemp24 = ["M24_5", "ln_pop24", "inc24_50k", "unemp24", "pov24", "cw_spend24_1k", "op_cost24_10k", "tax_rev24_10k"]
    x_q24 = ["Q17_24_5", "ln_pop24", "inc24_50k", "unemp24", "pov24", "cw_spend24_1k", "op_cost24_10k", "tax_rev24_10k"]
    x_f24 = ["F17_24_5", "ln_pop24", "inc24_50k", "unemp24", "pov24", "cw_spend24_1k", "op_cost24_10k", "tax_rev24_10k"]

    c2_bin = c2[~c2["code"].isin(["0180", "1480"])].copy()
    frac_exact = {
        "bin274_LBase15_2026": exact_cluster_fractional_logit(c2_bin, "V2026", x_base15),
        "bin274_LContemp24_2026": exact_cluster_fractional_logit(c2_bin, "V2026", x_contemp24),
        "bin274_L3_2026": exact_cluster_fractional_logit(c2_bin, "V2026", x_l3),
        "bin274_LQ24_2026": exact_cluster_fractional_logit(c2_bin, "V2026", x_q24),
        "bin274_LF24_2026": exact_cluster_fractional_logit(c2_bin, "V2026", x_f24),
        "incl276_LBase15_2026": exact_cluster_fractional_logit(c2, "V2026", x_base15),
        "incl276_LContemp24_2026": exact_cluster_fractional_logit(c2, "V2026", x_contemp24),
        "incl276_L3_2026": exact_cluster_fractional_logit(c2, "V2026", x_l3),
        "incl276_LQ24_2026": exact_cluster_fractional_logit(c2, "V2026", x_q24),
        "incl276_LBase15_Wchild_2026": exact_cluster_fractional_logit(c2, "V2026", x_base15, weights_col="child_pop24"),
        "incl276_LContemp24_Wchild_2026": exact_cluster_fractional_logit(c2, "V2026", x_contemp24, weights_col="child_pop24"),
        "incl276_L3_Wchild_2026": exact_cluster_fractional_logit(c2, "V2026", x_l3, weights_col="child_pop24"),
        "incl276_LQ24_Wchild_2026": exact_cluster_fractional_logit(c2, "V2026", x_q24, weights_col="child_pop24"),
        "incl276_L3_2025": exact_cluster_fractional_logit(c2, "V2025", x_l3),
        "incl276_L3_Wchild_2025": exact_cluster_fractional_logit(c2, "V2025", x_l3, weights_col="child_pop24"),
        "incl276_LContemp24_Wchild_2025": exact_cluster_fractional_logit(c2, "V2025", x_contemp24, weights_col="child_pop24"),
    }

    out = {
        "twfe_exact": twfe_exact_res,
        "loo_med43_summary": {
            "n": len(loo_df), "median": float(loo_df["coef"].median()),
            "min": float(loo_df["coef"].min()), "max": float(loo_df["coef"].max()),
            "n_sig_05": int((loo_df["p"] < 0.05).sum()),
        },
        "frac_exact": frac_exact,
    }
    (RES / "final_exact_results.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    print("=== EXACT SINGLETON-DROPPED TWFE ===")
    for k, r in twfe_exact_res.items():
        print(f"  {k:28s}: N={r['N']:3d}/G={r['G']:3d} b={r['coef']:+6.2f} [{r['ci_lo']:+6.2f},{r['ci_hi']:+6.2f}] p={r['p']:.4f} ESS={r['ess']:.1f}")
    print("LOO Med43:", out["loo_med43_summary"])

    print("\n=== EXACT ANALYTIC CLUSTER FRACTIONAL LOGIT ===")
    for k, r in frac_exact.items():
        vname = [vn for vn in r["vars"] if vn.startswith(("M", "Q", "F"))][0]
        v = r["vars"][vname]
        print(f"  {k:32s}: N={r['N']} ESS={r['ess']:5.1f} OR={v['or']:.3f} [{v['or_lo']:.3f},{v['or_hi']:.3f}] p={v['p']:.3f} | AME={v['ame']:+5.2f} [{v['ame_lo']:+6.2f},{v['ame_hi']:+6.2f}] p={v['ame_p']:.3f}")

    # =========================================================================
    # GENERATE PUBLICATION-QUALITY FIGURES (PDF + PNG)
    # =========================================================================
    # Figure 1 (Revised): Case 1 Forest Plot comparing Mean vs Median, Contemp vs Lagged(t-1), Unweighted vs WLS, Metro vs National
    fig_items = [
        ("대도시권 평균(U33401) 2024 횡단면(FE)", -0.160, -0.485, 0.164, False, "cs"),
        ("대도시권 평균 TWFE(비가중 기본)", twfe_exact_res["metro_mean_Q17_unw"]["coef"], twfe_exact_res["metro_mean_Q17_unw"]["ci_lo"], twfe_exact_res["metro_mean_Q17_unw"]["ci_hi"], True, "mean"),
        ("대도시권 평균 TWFE(Pop20 WLS)", twfe_exact_res["metro_mean_Q17_wls"]["coef"], twfe_exact_res["metro_mean_Q17_wls"]["ci_lo"], twfe_exact_res["metro_mean_Q17_wls"]["ci_hi"], False, "wls"),
        ("대도시권 평균 시차(t-1) TWFE(비가중)", twfe_exact_res["metro_mean_Q17_lag1_unw"]["coef"], twfe_exact_res["metro_mean_Q17_lag1_unw"]["ci_lo"], twfe_exact_res["metro_mean_Q17_lag1_unw"]["ci_hi"], False, "lag"),
        ("대도시권 평균 시차(t-1) Pop20 WLS", twfe_exact_res["metro_mean_Q17_lag1_wls"]["coef"], twfe_exact_res["metro_mean_Q17_lag1_wls"]["ci_lo"], twfe_exact_res["metro_mean_Q17_lag1_wls"]["ci_hi"], False, "wls"),
        ("대도시권 중앙값(U33402) Pop20 WLS", twfe_exact_res["metro_med_Q17_wls"]["coef"], twfe_exact_res["metro_med_Q17_wls"]["ci_lo"], twfe_exact_res["metro_med_Q17_wls"]["ci_hi"], True, "med"),
        ("대도시권 중앙값 시차(t-1) Pop20 WLS", twfe_exact_res["metro_med_Q17_lag1_wls"]["coef"], twfe_exact_res["metro_med_Q17_lag1_wls"]["ci_lo"], twfe_exact_res["metro_med_Q17_lag1_wls"]["ci_hi"], False, "lag"),
        ("대도시권 우측꼬리(평균-중앙값) WLS", twfe_exact_res["metro_skew_Q17_wls"]["coef"], twfe_exact_res["metro_skew_Q17_wls"]["ci_lo"], twfe_exact_res["metro_skew_Q17_wls"]["ci_hi"], True, "skew"),
        ("전국 290개 평균 Pop20 WLS", twfe_exact_res["nat_mean_Q17_wls"]["coef"], twfe_exact_res["nat_mean_Q17_wls"]["ci_lo"], twfe_exact_res["nat_mean_Q17_wls"]["ci_hi"], False, "wls"),
        ("전국 290개 평균 시차(t-1) WLS", twfe_exact_res["nat_mean_Q17_lag1_wls"]["coef"], twfe_exact_res["nat_mean_Q17_lag1_wls"]["ci_lo"], twfe_exact_res["nat_mean_Q17_lag1_wls"]["ci_hi"], False, "wls"),
        ("비대도시권 중앙값 Pop20 WLS", twfe_exact_res["nonmetro_med_Q17_wls"]["coef"], twfe_exact_res["nonmetro_med_Q17_wls"]["ci_lo"], twfe_exact_res["nonmetro_med_Q17_wls"]["ci_hi"], False, "wls"),
    ]
    fig, ax = plt.subplots(figsize=(8.4, 4.9))
    y_pos = np.arange(len(fig_items))[::-1]
    ax.axvline(0, color="#666666", linestyle="--", linewidth=0.9, zorder=1)
    for idx_i, (lbl, b, lo, hi, sig, cat) in enumerate(fig_items):
        y = y_pos[idx_i]
        col = "#1b4f72" if sig else ("#b03a2e" if cat == "wls" else "#7f8c8d")
        if cat == "med":
            col = "#0e6251"
        if cat == "skew":
            col = "#7d3c98"
        ax.errorbar(b, y, xerr=[[b - lo], [hi - b]], fmt="o", color=col, ecolor=col, elinewidth=1.6, capsize=3.5, markersize=5.5, zorder=3)
        ax.text(14.8, y, f"{b:+.2f} [{lo:+.2f}, {hi:+.2f}]", va="center", ha="left", fontsize=8.5, color=col, fontweight="bold" if sig else "normal")
    ax.set_yticks(y_pos)
    ax.set_yticklabels([x[0] for x in fig_items], fontsize=8.8)
    ax.set_xlim(-8.5, 22.8)
    ax.set_xlabel("양부모 해외 출생 비중(Q) 1%포인트당 조사일수 변화 (일, 95% 신뢰구간)", fontsize=9.2)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="x", linestyle=":", alpha=0.4)
    ax.text(14.8, len(fig_items) - 0.35, "기울기 [95% CI]", fontsize=8.8, fontweight="bold", color="#222222")
    plt.tight_layout()
    fig.savefig(FIG / "fig1_case1_revised_forest.pdf", dpi=300)
    fig.savefig(FIG / "fig1_case1_revised_forest.png", dpi=300)
    plt.close(fig)

    # Figure 2 (Revised): VIND28 2018-2026 trajectory (190 common) + Panel B: 24-month cycle noise audit (0->1->0 vs 1->1->0)
    p191 = c2_bin.dropna(subset=["V2018", "V2019", "V2020", "V2021", "V2022", "V2023", "V2025", "V2026"])
    p190 = p191.dropna(subset=["V2024"])
    p75 = float(np.percentile(c2["M15"], 75))
    hi_g = p190[p190["M15"] >= p75]
    lo_g = p190[p190["M15"] < p75]
    yrs = list(range(2018, 2027))
    hi_rates = [100.0 * hi_g[f"V{y}"].mean() for y in yrs]
    lo_rates = [100.0 * lo_g[f"V{y}"].mean() for y in yrs]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.2, 4.0), gridspec_kw={"width_ratios": [1.45, 1.0]})
    ax1.plot(yrs, hi_rates, "-s", color="#1b4f72", linewidth=1.8, markersize=5, label="고비중 집단 (51개)")
    ax1.plot(yrs, lo_rates, "-o", color="#ca6f1e", linewidth=1.8, markersize=5, label="비교집단 (139개)")
    ax1.axvline(2024.05, color="#555555", linestyle="--", linewidth=1.0)
    ax1.text(2023.85, 65.5, "2024.3.26 마감\n(4.1 법 시행 직전)", ha="right", va="top", fontsize=7.8, color="#444444")
    ax1.annotate(f"{hi_rates[7]:.1f}%", (2025, hi_rates[7]), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=8, color="#1b4f72", fontweight="bold")
    ax1.annotate(f"{hi_rates[8]:.1f}%", (2026, hi_rates[8]), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=8, color="#1b4f72", fontweight="bold")
    ax1.annotate(f"{lo_rates[7]:.1f}%", (2025, lo_rates[7]), textcoords="offset points", xytext=(0, -13), ha="center", fontsize=8, color="#ca6f1e", fontweight="bold")
    ax1.annotate(f"{lo_rates[8]:.1f}%", (2026, lo_rates[8]), textcoords="offset points", xytext=(0, -13), ha="center", fontsize=8, color="#ca6f1e", fontweight="bold")
    ax1.set_ylim(0, 72)
    ax1.set_xticks(yrs)
    ax1.set_xlabel("조사 연도", fontsize=9)
    ax1.set_ylabel("VIND28 충족 응답률 (%)", fontsize=9)
    ax1.set_title("(A) 190개 공통표본 연도별 VIND28 추이", fontsize=9.5, fontweight="bold")
    ax1.legend(loc="upper left", fontsize=8, frameon=True)
    ax1.grid(axis="y", linestyle=":", alpha=0.45)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Panel B: 2025->2026 exit rate: 2025 newly compliant (0->1->0, cannot expire under 24m) vs continuously compliant (1->1->0)
    cats = ["2025 신규 충족\n(0→1→0, 24개월 미도래)", "2024–25 연속 충족\n(1→1→0, 만료 가능)"]
    hi_ex = [45.00, 26.67]
    lo_ex = [44.74, 25.81]
    x = np.arange(2)
    w = 0.34
    b1 = ax2.bar(x - w / 2, hi_ex, width=w, color="#1b4f72", label="고비중 집단")
    b2 = ax2.bar(x + w / 2, lo_ex, width=w, color="#ca6f1e", label="비교집단")
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width() / 2, h + 1.2, f"{h:.1f}%", ha="center", va="bottom", fontsize=8)
    ax2.set_ylim(0, 58)
    ax2.set_xticks(x)
    ax2.set_xticklabels(cats, fontsize=8.2)
    ax2.set_ylabel("2026년 비충족 이탈률 (%)", fontsize=9)
    ax2.set_title("(B) 24개월 주기 만료 vs 응답 변동성 진단", fontsize=9.5, fontweight="bold")
    ax2.legend(loc="upper right", fontsize=8, frameon=True)
    ax2.grid(axis="y", linestyle=":", alpha=0.45)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    plt.tight_layout()
    fig.savefig(FIG / "fig2_vind28_trajectory_and_noise.pdf", dpi=300)
    fig.savefig(FIG / "fig2_vind28_trajectory_and_noise.png", dpi=300)
    plt.close(fig)

    # Figure S1 (Revised): Case 2 Inclusive Fractional Logit & Child-Share Alignment OR Forest Plot
    f_items = [
        ("L1 무통제 (이진 274, 2015 비중)", 0.964, 0.776, 1.198, False),
        ("L_Base15 사전공변량 (이진 274)", frac_exact["bin274_LBase15_2026"]["vars"]["M15_5"]["or"], frac_exact["bin274_LBase15_2026"]["vars"]["M15_5"]["or_lo"], frac_exact["bin274_LBase15_2026"]["vars"]["M15_5"]["or_hi"], False),
        ("L_Contemp24 동시대 (이진 274, 2024 비중)", frac_exact["bin274_LContemp24_2026"]["vars"]["M24_5"]["or"], frac_exact["bin274_LContemp24_2026"]["vars"]["M24_5"]["or_lo"], frac_exact["bin274_LContemp24_2026"]["vars"]["M24_5"]["or_hi"], False),
        ("L3 사후통제 비교 (이진 274, 2015 비중)", frac_exact["bin274_L3_2026"]["vars"]["M15_5"]["or"], frac_exact["bin274_L3_2026"]["vars"]["M15_5"]["or_lo"], frac_exact["bin274_L3_2026"]["vars"]["M15_5"]["or_hi"], False),
        ("아동비중 Q_0-17 정합 (이진 274, 2024)", frac_exact["bin274_LQ24_2026"]["vars"]["Q17_24_5"]["or"], frac_exact["bin274_LQ24_2026"]["vars"]["Q17_24_5"]["or_lo"], frac_exact["bin274_LQ24_2026"]["vars"]["Q17_24_5"]["or_hi"], False),
        ("포괄 분수로짓 사전공변량 (N=276, 스톡·예테 포함)", frac_exact["incl276_LBase15_2026"]["vars"]["M15_5"]["or"], frac_exact["incl276_LBase15_2026"]["vars"]["M15_5"]["or_lo"], frac_exact["incl276_LBase15_2026"]["vars"]["M15_5"]["or_hi"], False),
        ("포괄 분수로짓 동시대 (N=276, 비가중)", frac_exact["incl276_LContemp24_2026"]["vars"]["M24_5"]["or"], frac_exact["incl276_LContemp24_2026"]["vars"]["M24_5"]["or_lo"], frac_exact["incl276_LContemp24_2026"]["vars"]["M24_5"]["or_hi"], False),
        ("포괄 분수로짓 아동인구가중 사전 (N=276)", frac_exact["incl276_LBase15_Wchild_2026"]["vars"]["M15_5"]["or"], frac_exact["incl276_LBase15_Wchild_2026"]["vars"]["M15_5"]["or_lo"], frac_exact["incl276_LBase15_Wchild_2026"]["vars"]["M15_5"]["or_hi"], False),
        ("포괄 분수로짓 아동인구가중 Q_0-17 (N=276)", frac_exact["incl276_LQ24_Wchild_2026"]["vars"]["Q17_24_5"]["or"], frac_exact["incl276_LQ24_Wchild_2026"]["vars"]["Q17_24_5"]["or_lo"], frac_exact["incl276_LQ24_Wchild_2026"]["vars"]["Q17_24_5"]["or_hi"], False),
    ]
    fig, ax = plt.subplots(figsize=(8.5, 4.4))
    y_pos = np.arange(len(f_items))[::-1]
    ax.axvline(1.0, color="#666666", linestyle="--", linewidth=0.9)
    for i_f, (lbl, orv, lo, hi, sig) in enumerate(f_items):
        y = y_pos[i_f]
        col = "#b03a2e" if (hi < 1.0 or lo > 1.0) else "#1b4f72"
        ax.errorbar(orv, y, xerr=[[orv - lo], [hi - orv]], fmt="o", color=col, ecolor=col, elinewidth=1.5, capsize=3.5, markersize=5.2)
        ax.text(1.52, y, f"{orv:.3f} [{lo:.3f}, {hi:.3f}]", va="center", ha="left", fontsize=8.3, color=col)
    ax.set_yticks(y_pos)
    ax.set_yticklabels([x[0] for x in f_items], fontsize=8.5)
    ax.set_xscale("log")
    ax.set_xlim(0.45, 2.35)
    ax.set_xticks([0.5, 0.7, 1.0, 1.4])
    ax.xaxis.set_major_formatter(matplotlib.ticker.FixedFormatter(["0.5", "0.7", "1.0", "1.4"]))
    ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_xlabel("이주배경 비중 5%포인트당 2026년 VIND28 충족 승산비 (OR, 로그 축, 95% CI)", fontsize=9)
    ax.text(1.52, len(f_items) - 0.35, "OR [95% CI]", fontsize=8.5, fontweight="bold")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis="x", linestyle=":", alpha=0.4)
    plt.tight_layout()
    fig.savefig(FIG / "figS1_case2_inclusive_or.pdf", dpi=300)
    fig.savefig(FIG / "figS1_case2_inclusive_or.png", dpi=300)
    plt.close(fig)
    print("FIGURES SAVED IN:", FIG)


if __name__ == "__main__":
    main()

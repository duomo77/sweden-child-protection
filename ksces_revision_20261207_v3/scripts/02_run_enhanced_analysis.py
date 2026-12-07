"""Full replication & 5-Critique empirical upgrade on official Swedish data (Kolada, SCB TAB4824, Socialstyrelsen VIND28)."""
import json
import math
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

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
RES = ROOT / "results"
RES.mkdir(parents=True, exist_ok=True)


def load_kolada_clean(kpi: str) -> pd.DataFrame:
    rows = json.loads((RAW / f"kolada_{kpi}_clean.json").read_text(encoding="utf-8"))
    recs = []
    for r in rows:
        t_val = None
        for v in r.get("values", []):
            if v.get("gender") == "T":
                t_val = v.get("value")
                break
        if t_val is not None:
            recs.append({"code": r["municipality"], "year": int(r["period"]), kpi: float(t_val)})
    return pd.DataFrame(recs)


def load_scb_storstadsomraden() -> dict[str, str]:
    obj = json.loads((RAW / "scb_storstadsomraden.json").read_text(encoding="utf-8"))
    m2metro = {}
    for item in obj.get("values", []):
        label = item.get("label", "")
        code = item.get("code", "")
        if "Stockholm" in label:
            mname = "Stockholm"
        elif "Göteborg" in label:
            mname = "Goteborg"
        elif "Malmö" in label:
            mname = "Malmo"
        else:
            continue
        for c in item.get("valueMap", []):
            m2metro[c] = mname
    return m2metro


def load_scb_tab4824() -> pd.DataFrame:
    raw = json.loads((RAW / "scb_tab4824_data.json").read_text(encoding="utf-8"))
    # UtlBakgrund: '08'=A (foreign born), '4'=B (SE born, 2 foreign parents), '5'=C (1 foreign), '6'=E (2 SE)
    bg_map = {"08": "A", "4": "B", "5": "C", "6": "E"}
    records = []
    for yr_str, ds in raw.items():
        yr = int(yr_str)
        dims = ds["dimension"]
        ids = ds["id"]
        sizes = ds["size"]
        vals = ds["value"]
        # Build ordered code lists for each dimension
        code_lists = []
        for d in ids:
            idx = dims[d]["category"]["index"]
            if isinstance(idx, dict):
                ordered = [k for k, _ in sorted(idx.items(), key=lambda kv: kv[1])]
            else:
                ordered = list(idx)
            code_lists.append(ordered)

        arr = np.array(vals, dtype=float).reshape(sizes)
        # Axes: Region, UtlBakgrund, Alder, Kon, ContentsCode, Tid
        ax_reg = ids.index("Region")
        ax_bg = ids.index("UtlBakgrund")
        ax_age = ids.index("Alder")
        # Sum over Kon, ContentsCode, Tid -> keep (Region, UtlBakgrund, Alder)
        keep = (ax_reg, ax_bg, ax_age)
        sum_axes = tuple(i for i in range(len(ids)) if i not in keep)
        arr3 = np.nansum(arr, axis=sum_axes)
        # Reorder if needed
        order = np.argsort(keep)
        if not np.array_equal(order, [0, 1, 2]):
            arr3 = np.transpose(arr3, order)

        regs = code_lists[ax_reg]
        bgs = code_lists[ax_bg]
        ages = [int(a) for a in code_lists[ax_age]]
        idx_0_17 = [i for i, a in enumerate(ages) if 0 <= a <= 17]
        idx_0_20 = [i for i, a in enumerate(ages) if 0 <= a <= 20]

        for r_i, code in enumerate(regs):
            d17 = {}
            d20 = {}
            for b_i, b_code in enumerate(bgs):
                key = bg_map[b_code]
                d17[key] = float(np.sum(arr3[r_i, b_i, idx_0_17]))
                d20[key] = float(np.sum(arr3[r_i, b_i, idx_0_20]))
            tot17 = d17["A"] + d17["B"] + d17["C"] + d17["E"]
            se17 = d17["B"] + d17["C"] + d17["E"]
            tot20 = d20["A"] + d20["B"] + d20["C"] + d20["E"]
            se20 = d20["B"] + d20["C"] + d20["E"]
            records.append({
                "code": code,
                "year": yr,
                "pop17": tot17,
                "pop20": tot20,
                "F17": 100.0 * (d17["A"] + d17["B"]) / tot17 if tot17 > 0 else np.nan,
                "P17": 100.0 * (d17["B"] + d17["C"]) / se17 if se17 > 0 else np.nan,
                "Q17": 100.0 * d17["B"] / se17 if se17 > 0 else np.nan,
                "F20": 100.0 * (d20["A"] + d20["B"]) / tot20 if tot20 > 0 else np.nan,
                "P20": 100.0 * (d20["B"] + d20["C"]) / se20 if se20 > 0 else np.nan,
                "Q20": 100.0 * d20["B"] / se20 if se20 > 0 else np.nan,
            })
    return pd.DataFrame(records)


def load_vind28() -> pd.DataFrame:
    wb = openpyxl.load_workbook(RAW / "socialstyrelsen_2026_6_10349.xlsx", read_only=True, data_only=True)
    ws = wb["DATA"]
    recs = []
    for i, r in enumerate(ws.iter_rows(values_only=True)):
        if i == 0:
            continue
        if r[3] == "VIND28":
            kkod = str(r[1]).strip()
            if len(kkod) == 4 and kkod.isdigit():
                yr = int(r[5])
                raw_val = r[6]
                if raw_val == "Ja":
                    val = 1.0
                    is_bin = True
                elif raw_val == "Nej":
                    val = 0.0
                    is_bin = True
                elif isinstance(raw_val, (int, float)):
                    # Stockholm (0180) and Goteborg (1480) report percentage (0..100)
                    val = float(raw_val) / 100.0
                    is_bin = False
                else:
                    val = np.nan
                    is_bin = True
                recs.append({"code": kkod, "name_soc": str(r[2]), "year": yr, "val": val, "raw": str(raw_val), "is_bin": is_bin})
    wb.close()
    df_v = pd.DataFrame(recs)
    # Deduplicate (e.g., Malmo 1280 appears with identical aggregate/municipality rows); keep municipality binary first
    df_v = df_v.sort_values(["code", "year", "is_bin"], ascending=[True, True, False]).drop_duplicates(["code", "year"], keep="first")
    return df_v


def twfe_cluster_reg(df: pd.DataFrame, y_col: str, x_col: str, w_col: str | None = None,
                     group_col: str = "code", time_col: str = "year",
                     extra_controls: list[str] | None = None,
                     metro_time_fe: bool = False):
    """Exact TWFE (unit + year FE) with CR1 municipality-clustered SE and t(G-1) p-value/CI."""
    cols = [y_col, x_col, group_col, time_col]
    if w_col:
        cols.append(w_col)
    if extra_controls:
        cols.extend(extra_controls)
    if metro_time_fe:
        cols.append("metro")
    sub = df[cols].dropna().copy()
    # Keep groups with >= 2 obs? Note: singletons do not contribute to within FE; statsmodels absorbs them cleanly.
    # Let's check whether the original paper keeps all obs (N=126, G=43) when running dummy FE.
    G = sub[group_col].nunique()
    N = len(sub)
    if metro_time_fe:
        sub["mt"] = sub["metro"].astype(str) + "_" + sub[time_col].astype(str)
        fe_terms = f"C({group_col}) + C(mt)"
    else:
        fe_terms = f"C({group_col}) + C({time_col})"
    rhs = x_col
    if extra_controls:
        rhs += " + " + " + ".join(extra_controls)
    formula = f"{y_col} ~ {rhs} + {fe_terms}"
    if w_col is None:
        mod = smf.ols(formula, data=sub).fit()
        ess = float(N)
    else:
        w = sub[w_col].values
        mod = smf.wls(formula, data=sub, weights=w).fit()
        ess = float((w.sum() ** 2) / np.sum(w ** 2))
    # CR1 clustered covariance with exact small-sample dof correction matching Cameron & Miller (2015) / fixest / pyfixest
    # Wait: statsmodels cov_type='cluster' uses G/(G-1) * (N-1)/(N-K). Let's verify against paper's exact CI!
    rob = mod.get_robustcov_results(cov_type="cluster", groups=sub[group_col].values, use_correction=True)
    idx = list(mod.params.index).index(x_col)
    b = float(rob.params[idx])
    se = float(rob.bse[idx])
    # Wait: in FE models, statsmodels counts absorbed unit FE parameters in K for (N-1)/(N-K).
    # Let's also compute standard CR1 with df_resid = N - K vs df_resid = N - G - T + 1;
    # statsmodels OLS with C(code) already has K = k_reg + G + (T-1) so (N-1)/(N-K) is identical to Stata xtreg/reghdfe!
    df_t = G - 1
    t_val = b / se if se > 0 else np.nan
    p_val = float(2.0 * stats.t.sf(abs(t_val), df=df_t))
    t_crit = float(stats.t.ppf(0.975, df=df_t))
    ci_lo = b - t_crit * se
    ci_hi = b + t_crit * se
    return {
        "N": N, "G": G, "coef": b, "se": se, "ci_lo": ci_lo, "ci_hi": ci_hi,
        "p": p_val, "ess": ess
    }


def cross_section_ols(df: pd.DataFrame, y_col: str, x_col: str, metro_fe: bool = True, w_col: str | None = None):
    cols = [y_col, x_col] + (["metro"] if metro_fe else []) + ([w_col] if w_col else [])
    sub = df[cols].dropna().copy()
    formula = f"{y_col} ~ {x_col}" + (" + C(metro)" if metro_fe else "")
    if w_col is None:
        mod = smf.ols(formula, data=sub).fit(cov_type="HC3")
    else:
        mod = smf.wls(formula, data=sub, weights=sub[w_col].values).fit(cov_type="HC3")
    b = float(mod.params[x_col])
    se = float(mod.bse[x_col])
    df_r = int(mod.df_resid)
    p = float(2.0 * stats.t.sf(abs(b / se), df=df_r))
    tc = float(stats.t.ppf(0.975, df=df_r))
    return {"N": len(sub), "coef": b, "se": se, "ci_lo": b - tc * se, "ci_hi": b + tc * se, "p": p}


def logit_clustered(df: pd.DataFrame, y_col: str, x_cols: list[str], cluster_col: str = "county",
                    fractional: bool = False, weights_col: str | None = None):
    """Binary or Papke-Wooldridge fractional logit with county-clustered sandwich SE and t(G-1) CI, plus AME with delta-method CI."""
    cols = [y_col, cluster_col] + x_cols + ([weights_col] if weights_col else [])
    sub = df[cols].dropna().copy()
    X = sm.add_constant(sub[x_cols].astype(float))
    y = sub[y_col].astype(float)
    G = sub[cluster_col].nunique()
    N = len(sub)

    if fractional or weights_col is not None:
        w = sub[weights_col].values if weights_col else None
        # Normalize weights to mean 1 so log-likelihood scale stays well-behaved
        if w is not None:
            w = w / np.mean(w)
        glm = sm.GLM(y, X, family=sm.families.Binomial(), freq_weights=w)
        res = glm.fit(cov_type="cluster", cov_kwds={"groups": sub[cluster_col].values, "use_correction": True})
        aic = float(res.aic) if weights_col is None and not fractional else np.nan
    else:
        glm = sm.GLM(y, X, family=sm.families.Binomial())
        res = glm.fit(cov_type="cluster", cov_kwds={"groups": sub[cluster_col].values, "use_correction": True})
        aic = float(res.aic)

    params = res.params.values
    cov = res.cov_params().values
    t_crit = float(stats.t.ppf(0.975, df=G - 1))

    # Predicted probabilities & AME (average marginal effect) with delta-method SE
    eta = X.values @ params
    p_hat = 1.0 / (1.0 + np.exp(-eta))
    dp_deta = p_hat * (1.0 - p_hat)
    w_ame = (sub[weights_col].values / np.sum(sub[weights_col].values)) if weights_col else np.full(N, 1.0 / N)

    out = {"N": N, "G": G, "aic": aic, "vars": {}}
    X_mat = X.values
    for j, name in enumerate(X.columns):
        if name == "const":
            continue
        b = float(params[j])
        se = float(np.sqrt(cov[j, j]))
        p_val = float(2.0 * stats.t.sf(abs(b / se), df=G - 1))
        or_val = float(np.exp(b))
        or_lo = float(np.exp(b - t_crit * se))
        or_hi = float(np.exp(b + t_crit * se))

        # AME_j = sum_i w_i * dp_deta_i * b_j
        ame = float(np.sum(w_ame * dp_deta) * b) * 100.0  # in percentage points
        # Gradient of AME_j w.r.t. params:
        # d(AME_j)/d(beta_k) = sum_i w_i * [ dp_deta_i * I(k==j) + b_j * dp_deta_i * (1 - 2 p_i) * X_ik ]
        d2p = dp_deta * (1.0 - 2.0 * p_hat)
        grad = np.sum((w_ame * b * d2p)[:, None] * X_mat, axis=0)
        grad[j] += np.sum(w_ame * dp_deta)
        se_ame = float(np.sqrt(max(0.0, grad @ cov @ grad))) * 100.0
        p_ame = float(2.0 * stats.t.sf(abs(ame / se_ame), df=G - 1)) if se_ame > 0 else np.nan
        ame_lo = ame - t_crit * se_ame
        ame_hi = ame + t_crit * se_ame

        out["vars"][name] = {
            "coef": b, "se": se, "p": p_val,
            "or": or_val, "or_lo": or_lo, "or_hi": or_hi,
            "ame": ame, "ame_se": se_ame, "ame_lo": ame_lo, "ame_hi": ame_hi, "ame_p": p_ame,
        }
    return out


def bh_adjust(pvals: list[float]) -> list[float]:
    m = len(pvals)
    order = np.argsort(pvals)
    adj = np.empty(m, dtype=float)
    prev = 1.0
    for rank_idx in range(m - 1, -1, -1):
        i = order[rank_idx]
        rank = rank_idx + 1
        val = min(prev, pvals[i] * m / rank)
        adj[i] = val
        prev = val
    return [float(x) for x in adj]


def main():
    munis_list = json.loads((RAW / "kolada_municipalities.json").read_text(encoding="utf-8"))
    muni_df = pd.DataFrame([{"code": m["id"], "name": m["title"], "county": m["id"][:2]} for m in munis_list])
    m2metro = load_scb_storstadsomraden()
    muni_df["metro"] = muni_df["code"].map(m2metro)
    muni_df["is_metro"] = muni_df["metro"].notna().astype(int)

    scb = load_scb_tab4824()
    u33401 = load_kolada_clean("U33401")
    u33402 = load_kolada_clean("U33402")
    n02926 = load_kolada_clean("N02926").rename(columns={"N02926": "M"})
    n30223 = load_kolada_clean("N30223")
    u33816 = load_kolada_clean("U33816")
    n00905 = load_kolada_clean("N00905")
    n02280 = load_kolada_clean("N02280")
    n01455 = load_kolada_clean("N01455")
    n01951 = load_kolada_clean("N01951")
    n33016 = load_kolada_clean("N33016")
    n30005 = load_kolada_clean("N30005")
    n03067 = load_kolada_clean("N03067")
    n03010 = load_kolada_clean("N03010")
    vind = load_vind28()

    results = {}

    # =========================================================================
    # SECTION A: BASELINE REPLICATION AUDIT (CASE 1)
    # =========================================================================
    panel = scb.merge(muni_df, on="code", how="right")
    panel = panel.merge(u33401, on=["code", "year"], how="left")
    panel = panel.merge(u33402, on=["code", "year"], how="left")
    panel = panel.merge(n02926, on=["code", "year"], how="left")
    panel = panel.merge(n30223, on=["code", "year"], how="left")
    panel = panel.merge(u33816, on=["code", "year"], how="left")

    # Add lagged (t-1) SCB & M variables for Critique 3b (2021-2023 -> 2022-2024)
    scb_lag = scb.copy()
    scb_lag["year"] = scb_lag["year"] + 1
    scb_lag = scb_lag.rename(columns={
        "F17": "F17_lag1", "P17": "P17_lag1", "Q17": "Q17_lag1",
        "F20": "F20_lag1", "P20": "P20_lag1", "Q20": "Q20_lag1",
        "pop20": "pop20_lag1"
    })
    m_lag = n02926.copy()
    m_lag["year"] = m_lag["year"] + 1
    m_lag = m_lag.rename(columns={"M": "M_lag1"})

    panel = panel.merge(scb_lag[["code", "year", "F17_lag1", "P17_lag1", "Q17_lag1", "F20_lag1", "P20_lag1", "Q20_lag1", "pop20_lag1"]], on=["code", "year"], how="left")
    panel = panel.merge(m_lag[["code", "year", "M_lag1"]], on=["code", "year"], how="left")
    panel["sqrt_pop20"] = np.sqrt(panel["pop20"])
    panel["skew_diff"] = panel["U33401"] - panel["U33402"]
    panel["over120_mean"] = (panel["U33401"] > 120.0).astype(float)
    panel.loc[panel["U33401"].isna(), "over120_mean"] = np.nan
    panel["excess120_mean"] = np.maximum(0.0, panel["U33401"] - 120.0)
    panel.loc[panel["U33401"].isna(), "excess120_mean"] = np.nan
    panel["over120_med"] = (panel["U33402"] > 120.0).astype(float)
    panel.loc[panel["U33402"].isna(), "over120_med"] = np.nan

    # 2024 cross-section & 2015 baseline cross-section (Critique 5: verify BH .419!)
    cs24 = panel[panel["year"] == 2024].copy()
    b15 = scb[scb["year"] == 2015][["code", "F17", "P17", "Q17"]].rename(columns={"F17": "F17_15", "P17": "P17_15", "Q17": "Q17_15"})
    m15 = n02926[n02926["year"] == 2015][["code", "M"]].rename(columns={"M": "M_15"})
    cs24 = cs24.merge(b15, on="code", how="left").merge(m15, on="code", how="left")

    metro_cs24 = cs24[cs24["is_metro"] == 1].copy()
    cs_tests = {}
    raw_ps = []
    keys_order = ["M_15", "F17_15", "P17_15", "Q17_15", "M", "F17", "P17", "Q17"]
    for k in keys_order:
        r = cross_section_ols(metro_cs24, "U33401", k, metro_fe=True)
        cs_tests[k] = r
        raw_ps.append(r["p"])
    bhs = bh_adjust(raw_ps)
    for k, bh in zip(keys_order, bhs):
        cs_tests[k]["bh"] = bh
    results["case1_cross_section_8tests"] = cs_tests

    # Baseline Metro 2022-2024 TWFE & Pop20 WLS
    p2224 = panel[panel["year"].isin([2022, 2023, 2024])].copy()
    p2224_metro = p2224[p2224["is_metro"] == 1].copy()
    p2224_nonmetro = p2224[p2224["is_metro"] == 0].copy()

    results["baseline_check"] = {
        "metro_2024_mean": float(metro_cs24["U33401"].mean()),
        "metro_2024_sd": float(metro_cs24["U33401"].std(ddof=1)),
        "metro_2024_n": int(metro_cs24["U33401"].notna().sum()),
        "metro_twfe_Q17_unw": twfe_cluster_reg(p2224_metro, "U33401", "Q17"),
        "metro_twfe_Q17_wls": twfe_cluster_reg(p2224_metro, "U33401", "Q17", w_col="pop20"),
        "metro_twfe_Q17_med_unw": twfe_cluster_reg(p2224_metro, "U33402", "Q17"),
        "metro_twfe_Q17_med_wls": twfe_cluster_reg(p2224_metro, "U33402", "Q17", w_col="pop20"),
        "nat_twfe_Q17_unw": twfe_cluster_reg(p2224, "U33401", "Q17"),
        "nat_twfe_Q17_wls": twfe_cluster_reg(p2224, "U33401", "Q17", w_col="pop20"),
        "nat_twfe_Q17_med_wls": twfe_cluster_reg(p2224, "U33402", "Q17", w_col="pop20"),
    }

    # =========================================================================
    # CRITIQUE 1 (CASE 1): NONPARAMETRIC SELECTION BOUNDS FOR MISSING U33401
    # =========================================================================
    # In 2024 metro (51 munis: 44 obs, 7 missing) and national (290: 195 obs, 95 missing)
    obs_m = metro_cs24["U33401"].dropna()
    p10_m, p90_m = float(np.percentile(obs_m, 10)), float(np.percentile(obs_m, 90))
    min_m, max_m = float(obs_m.min()), float(obs_m.max())
    mean_m, sd_m = float(obs_m.mean()), float(obs_m.std(ddof=1))

    # Build linear programming / extreme-assignment Manski bounds for cross-sectional slope of U33401 on Q17 (metro FE)
    # Using FWL: b = sum(q_tilde * y) / sum(q_tilde^2). Since missing y_i in [L, U],
    # max slope assigns U to missing i with q_tilde_i > 0 and L to missing i with q_tilde_i < 0!
    def cs_manski_bounds(df_all: pd.DataFrame, x_col: str, y_col: str, low_val: float, high_val: float,
                         metro_fe: bool = True, w_col: str | None = None):
        d = df_all.copy()
        if metro_fe:
            # demean x within metro (or weighted demean if w_col)
            if w_col is None:
                x_res = d[x_col] - d.groupby("metro")[x_col].transform("mean")
            else:
                def wd(g):
                    return g[x_col] - np.average(g[x_col], weights=g[w_col])
                x_res = d.groupby("metro", group_keys=False).apply(wd, include_groups=False)
        else:
            if w_col is None:
                x_res = d[x_col] - d[x_col].mean()
            else:
                x_res = d[x_col] - np.average(d[x_col], weights=d[w_col])
        d["x_res"] = x_res
        miss = d[y_col].isna()
        d_hi = d.copy()
        d_hi.loc[miss, y_col] = np.where(d_hi.loc[miss, "x_res"] >= 0, high_val, low_val)
        d_lo = d.copy()
        d_lo.loc[miss, y_col] = np.where(d_lo.loc[miss, "x_res"] >= 0, low_val, high_val)
        r_lo = cross_section_ols(d_lo, y_col, x_col, metro_fe=metro_fe, w_col=w_col)
        r_hi = cross_section_ols(d_hi, y_col, x_col, metro_fe=metro_fe, w_col=w_col)
        return {"lo": r_lo["coef"], "hi": r_hi["coef"], "lo_p": r_lo["p"], "hi_p": r_hi["p"]}

    # Also test realistic asymmetric MNAR stress: all missing munis delayed at 120d (statutory limit) or +1SD/+2SD above mean
    def cs_mnar_stress(df_all: pd.DataFrame, x_col: str, y_col: str, impute_val: float, metro_fe: bool = True, w_col: str | None = None):
        d = df_all.copy()
        d.loc[d[y_col].isna(), y_col] = impute_val
        return cross_section_ols(d, y_col, x_col, metro_fe=metro_fe, w_col=w_col)

    obs_n = cs24["U33401"].dropna()
    p10_n, p90_n = float(np.percentile(obs_n, 10)), float(np.percentile(obs_n, 90))
    min_n, max_n = float(obs_n.min()), float(obs_n.max())

    results["critique1_case1_bounds"] = {
        "metro_obs_stats": {"min": min_m, "p10": p10_m, "mean": mean_m, "p90": p90_m, "max": max_m, "sd": sd_m},
        "metro_missing_list": metro_cs24[metro_cs24["U33401"].isna()][["code", "name", "metro", "M", "Q17", "pop20"]].to_dict("records"),
        "metro_manski_p10_p90_unw": cs_manski_bounds(metro_cs24, "Q17", "U33401", p10_m, p90_m, metro_fe=True),
        "metro_manski_minmax_unw": cs_manski_bounds(metro_cs24, "Q17", "U33401", min_m, max_m, metro_fe=True),
        "metro_manski_p10_p90_wls": cs_manski_bounds(metro_cs24, "Q17", "U33401", p10_m, p90_m, metro_fe=True, w_col="pop20"),
        "metro_manski_minmax_wls": cs_manski_bounds(metro_cs24, "Q17", "U33401", min_m, max_m, metro_fe=True, w_col="pop20"),
        "metro_stress_allmiss_120d_unw": cs_mnar_stress(metro_cs24, "Q17", "U33401", 120.0, metro_fe=True),
        "metro_stress_allmiss_120d_wls": cs_mnar_stress(metro_cs24, "Q17", "U33401", 120.0, metro_fe=True, w_col="pop20"),
        "metro_stress_allmiss_max137d_unw": cs_mnar_stress(metro_cs24, "Q17", "U33401", max_m, metro_fe=True),
        "metro_stress_allmiss_max137d_wls": cs_mnar_stress(metro_cs24, "Q17", "U33401", max_m, metro_fe=True, w_col="pop20"),
        "nat_manski_p10_p90_unw": cs_manski_bounds(cs24, "Q17", "U33401", p10_n, p90_n, metro_fe=False),
        "nat_manski_p10_p90_wls": cs_manski_bounds(cs24, "Q17", "U33401", p10_n, p90_n, metro_fe=False, w_col="pop20"),
        "nat_stress_allmiss_120d_wls": cs_mnar_stress(cs24, "Q17", "U33401", 120.0, metro_fe=False, w_col="pop20"),
    }

    # =========================================================================
    # CRITIQUE 2: MEDIAN (U33402) VS MEAN (U33401) WLS DIVERGENCE DECOMPOSITION
    # =========================================================================
    sthlm = p2224_metro[p2224_metro["code"] == "0180"][["year", "U33401", "U33402", "skew_diff", "Q17", "pop20"]].sort_values("year")
    top3 = ["0139", "0192", "1407"]  # Upplands-Bro, Nynashamn, Ockero
    # LOO on Median Pop20 WLS across 43 metro reporting munis
    med_codes = sorted(p2224_metro.dropna(subset=["U33402", "Q17"])["code"].unique())
    med_loo = []
    for c in med_codes:
        r = twfe_cluster_reg(p2224_metro[p2224_metro["code"] != c], "U33402", "Q17", w_col="pop20")
        nm = muni_df.loc[muni_df["code"] == c, "name"].values[0]
        med_loo.append({"code": c, "name": nm, "coef": r["coef"], "p": r["p"], "ci_lo": r["ci_lo"], "ci_hi": r["ci_hi"]})
    med_loo_df = pd.DataFrame(med_loo)

    # Also compute FWL numerator shares for Median (unweighted & Pop20 WLS)
    def fwl_shares(df_in: pd.DataFrame, y_col: str, x_col: str, w_col: str | None = None):
        sub = df_in[["code", "name", "year", y_col, x_col] + ([w_col] if w_col else [])].dropna().copy()
        w = sub[w_col].values if w_col else np.ones(len(sub))
        # Partialling out code FE and year FE using WLS
        D = pd.get_dummies(sub[["code", "year"]].astype(str), drop_first=True, dtype=float)
        D = sm.add_constant(D)
        x_res = sm.WLS(sub[x_col].values, D.values, weights=w).fit().resid
        y_res = sm.WLS(sub[y_col].values, D.values, weights=w).fit().resid
        sub["num_i"] = w * x_res * y_res
        sub["den_i"] = w * (x_res ** 2)
        g = sub.groupby(["code", "name"], as_index=False)[["num_i", "den_i"]].sum()
        g["num_share_pct"] = 100.0 * g["num_i"] / g["num_i"].sum()
        g["den_share_pct"] = 100.0 * g["den_i"] / g["den_i"].sum()
        return g.sort_values("num_share_pct", ascending=False).head(8).to_dict("records")

    results["critique2_median_vs_mean"] = {
        "stockholm_trajectory": sthlm.to_dict("records"),
        "metro_med_unw": twfe_cluster_reg(p2224_metro, "U33402", "Q17"),
        "metro_med_wls": twfe_cluster_reg(p2224_metro, "U33402", "Q17", w_col="pop20"),
        "metro_med_sqrtwls": twfe_cluster_reg(p2224_metro, "U33402", "Q17", w_col="sqrt_pop20"),
        "metro_med_wls_no_sthlm": twfe_cluster_reg(p2224_metro[p2224_metro["code"] != "0180"], "U33402", "Q17", w_col="pop20"),
        "metro_med_unw_no_top3": twfe_cluster_reg(p2224_metro[~p2224_metro["code"].isin(top3)], "U33402", "Q17"),
        "metro_med_wls_no_top3": twfe_cluster_reg(p2224_metro[~p2224_metro["code"].isin(top3)], "U33402", "Q17", w_col="pop20"),
        "metro_med_wls_loo_summary": {
            "n_munis": len(med_loo_df),
            "median_coef": float(med_loo_df["coef"].median()),
            "min_coef": float(med_loo_df["coef"].min()),
            "max_coef": float(med_loo_df["coef"].max()),
            "n_sig_05": int((med_loo_df["p"] < 0.05).sum()),
            "most_influential_3": med_loo_df.sort_values("coef").head(3).to_dict("records"),
        },
        "metro_med_wls_fwl_top8": fwl_shares(p2224_metro, "U33402", "Q17", w_col="pop20"),
        "metro_mean_wls_fwl_top8": fwl_shares(p2224_metro, "U33401", "Q17", w_col="pop20"),
        "metro_skew_unw": twfe_cluster_reg(p2224_metro, "skew_diff", "Q17"),
        "metro_skew_wls": twfe_cluster_reg(p2224_metro, "skew_diff", "Q17", w_col="pop20"),
        "nat_skew_wls": twfe_cluster_reg(p2224, "skew_diff", "Q17", w_col="pop20"),
        "nat_med_wls_no_sthlm": twfe_cluster_reg(p2224[p2224["code"] != "0180"], "U33402", "Q17", w_col="pop20"),
        "nat_med_sqrtwls": twfe_cluster_reg(p2224, "U33402", "Q17", w_col="sqrt_pop20"),
        "nonmetro_med_wls": twfe_cluster_reg(p2224_nonmetro, "U33402", "Q17", w_col="pop20"),
    }

    # =========================================================================
    # CRITIQUE 3b: CASE 1 FULL 3-YEAR LAGGED (t-1 END-OF-YEAR: 2021-2023 -> 2022-2024 H1)
    # =========================================================================
    results["critique3b_lagged_tminus1_panel"] = {
        "metro_mean_Q17_lag1_unw": twfe_cluster_reg(p2224_metro, "U33401", "Q17_lag1"),
        "metro_mean_Q17_lag1_wls": twfe_cluster_reg(p2224_metro, "U33401", "Q17_lag1", w_col="pop20_lag1"),
        "metro_mean_Q17_lag1_sqrtwls": twfe_cluster_reg(p2224_metro.assign(sq=np.sqrt(p2224_metro["pop20_lag1"])), "U33401", "Q17_lag1", w_col="sq"),
        "metro_mean_Q17_lag1_no_top3": twfe_cluster_reg(p2224_metro[~p2224_metro["code"].isin(top3)], "U33401", "Q17_lag1"),
        "metro_mean_F17_lag1_unw": twfe_cluster_reg(p2224_metro, "U33401", "F17_lag1"),
        "metro_mean_F17_lag1_wls": twfe_cluster_reg(p2224_metro, "U33401", "F17_lag1", w_col="pop20_lag1"),
        "metro_mean_M_lag1_unw": twfe_cluster_reg(p2224_metro, "U33401", "M_lag1"),
        "metro_med_Q17_lag1_unw": twfe_cluster_reg(p2224_metro, "U33402", "Q17_lag1"),
        "metro_med_Q17_lag1_wls": twfe_cluster_reg(p2224_metro, "U33402", "Q17_lag1", w_col="pop20_lag1"),
        "nat_mean_Q17_lag1_unw": twfe_cluster_reg(p2224, "U33401", "Q17_lag1"),
        "nat_mean_Q17_lag1_wls": twfe_cluster_reg(p2224, "U33401", "Q17_lag1", w_col="pop20_lag1"),
        "nat_med_Q17_lag1_unw": twfe_cluster_reg(p2224, "U33402", "Q17_lag1"),
        "nat_med_Q17_lag1_wls": twfe_cluster_reg(p2224, "U33402", "Q17_lag1", w_col="pop20_lag1"),
    }

    # =========================================================================
    # CRITIQUE 4a: STATUTORY 4-MONTH (120-DAY) THRESHOLD ANALYSIS (CASE 1)
    # =========================================================================
    results["critique4a_statutory_120day"] = {
        "metro_2024_over120_count": int((metro_cs24["U33401"] > 120.0).sum()),
        "metro_2024_over120_munis": metro_cs24[metro_cs24["U33401"] > 120.0][["code", "name", "U33401", "U33402", "Q17"]].to_dict("records"),
        "nat_2024_over120_count": int((cs24["U33401"] > 120.0).sum()),
        "nat_2024_over120_pct": float(100.0 * (cs24["U33401"] > 120.0).sum() / cs24["U33401"].notna().sum()),
        "metro_cs24_over120_Q17": cross_section_ols(metro_cs24, "over120_mean", "Q17", metro_fe=True),
        "nat_cs24_over120_Q17": cross_section_ols(cs24, "over120_mean", "Q17", metro_fe=False),
        "metro_twfe_over120_unw": twfe_cluster_reg(p2224_metro, "over120_mean", "Q17"),
        "metro_twfe_over120_wls": twfe_cluster_reg(p2224_metro, "over120_mean", "Q17", w_col="pop20"),
        "nat_twfe_over120_unw": twfe_cluster_reg(p2224, "over120_mean", "Q17"),
        "nat_twfe_over120_wls": twfe_cluster_reg(p2224, "over120_mean", "Q17", w_col="pop20"),
        "metro_twfe_excess120_unw": twfe_cluster_reg(p2224_metro, "excess120_mean", "Q17"),
        "metro_twfe_excess120_wls": twfe_cluster_reg(p2224_metro, "excess120_mean", "Q17", w_col="pop20"),
        "nat_twfe_excess120_wls": twfe_cluster_reg(p2224, "excess120_mean", "Q17", w_col="pop20"),
    }

    # =========================================================================
    # SECTION B: CASE 2 (VIND28) MASTER DATASET & REPLICATION
    # =========================================================================
    vpiv = vind.pivot(index="code", columns="year", values="val")
    vpiv.columns = [f"V{c}" for c in vpiv.columns]
    vpiv = vpiv.reset_index()

    c2 = muni_df.merge(vpiv, on="code", how="left")
    # Merge 2015 & 2024 covariates
    def add_col(df_base, df_src, yr, col_in, col_out):
        s = df_src[df_src["year"] == yr][["code", col_in]].rename(columns={col_in: col_out})
        return df_base.merge(s, on="code", how="left")

    c2 = add_col(c2, n02926, 2015, "M", "M15")
    c2 = add_col(c2, n02926, 2024, "M", "M24")
    c2 = add_col(c2, n02926, 2025, "M", "M25")
    c2 = add_col(c2, n01951, 2015, "N01951", "pop15")
    c2 = add_col(c2, n01951, 2024, "N01951", "pop24")
    c2 = add_col(c2, n00905, 2015, "N00905", "inc15")
    c2 = add_col(c2, n00905, 2024, "N00905", "inc24")
    c2 = add_col(c2, n01455, 2015, "N01455", "pov15")
    c2 = add_col(c2, n01455, 2024, "N01455", "pov24")
    c2 = add_col(c2, n02280, 2024, "N02280", "unemp24")
    c2 = add_col(c2, n33016, 2024, "N33016", "cw_spend24")
    c2 = add_col(c2, n30005, 2024, "N30005", "ifo_spend24")
    c2 = add_col(c2, n03067, 2024, "N03067", "op_cost24")
    c2 = add_col(c2, n03010, 2024, "N03010", "tax_rev24")
    # Merge SCB child background shares (2015 & 2024) for Critique 4b!
    c2 = add_col(c2, scb, 2015, "F17", "F17_15")
    c2 = add_col(c2, scb, 2015, "Q17", "Q17_15")
    c2 = add_col(c2, scb, 2015, "F20", "F20_15")
    c2 = add_col(c2, scb, 2015, "Q20", "Q20_15")
    c2 = add_col(c2, scb, 2024, "F17", "F17_24")
    c2 = add_col(c2, scb, 2024, "Q17", "Q17_24")
    c2 = add_col(c2, scb, 2024, "F20", "F20_24")
    c2 = add_col(c2, scb, 2024, "Q20", "Q20_24")
    c2 = add_col(c2, scb, 2024, "pop20", "child_pop24")

    # Scaled regression variables matching paper Table 4
    c2["M15_5"] = c2["M15"] / 5.0
    c2["M24_5"] = c2["M24"] / 5.0
    c2["F17_15_5"] = c2["F17_15"] / 5.0
    c2["Q17_15_5"] = c2["Q17_15"] / 5.0
    c2["F17_24_5"] = c2["F17_24"] / 5.0
    c2["Q17_24_5"] = c2["Q17_24"] / 5.0
    c2["F20_24_5"] = c2["F20_24"] / 5.0
    c2["Q20_24_5"] = c2["Q20_24"] / 5.0
    c2["ln_pop15"] = np.log(c2["pop15"])
    c2["ln_pop24"] = np.log(c2["pop24"])
    c2["inc15_50k"] = c2["inc15"] / 50000.0
    c2["inc24_50k"] = c2["inc24"] / 50000.0
    c2["cw_spend24_1k"] = c2["cw_spend24"] / 1000.0
    c2["ifo_spend24_1k"] = c2["ifo_spend24"] / 1000.0
    c2["op_cost24_10k"] = c2["op_cost24"] / 10000.0
    c2["tax_rev24_10k"] = c2["tax_rev24"] / 10000.0

    # High-share cutoff (75th percentile of 2015 M across 290 munis)
    p75 = float(np.percentile(c2["M15"], 75))
    c2["high_share"] = (c2["M15"] >= p75).astype(int)

    c2_bin = c2[~c2["code"].isin(["0180", "1480"])].copy()
    # Identify 191-panel vs 190-panel (Critique 5: exact missing 1 municipality in 2024!)
    yrs_191 = ["V2018", "V2019", "V2020", "V2021", "V2022", "V2023", "V2025", "V2026"]
    p191 = c2_bin.dropna(subset=yrs_191).copy()
    p190 = p191.dropna(subset=["V2024"]).copy()
    diff_muni = p191[p191["V2024"].isna()][["code", "name", "high_share", "M15", "V2023", "V2025", "V2026"]]

    results["critique5_191_vs_190"] = {
        "p75_cutoff": p75,
        "n_191": len(p191),
        "n_190": len(p190),
        "missing_2024_muni": diff_muni.to_dict("records"),
    }

    # =========================================================================
    # CRITIQUE 1 (CASE 2): INCLUSIVE FRACTIONAL LOGIT (INCLUDING STOCKHOLM & GOTEBORG)
    # =========================================================================
    x_l3 = ["M15_5", "ln_pop24", "inc24_50k", "unemp24", "pov24", "cw_spend24_1k", "op_cost24_10k", "tax_rev24_10k"]
    x_base15 = ["M15_5", "ln_pop15", "inc15_50k", "pov15"]
    x_contemp24 = ["M24_5", "ln_pop24", "inc24_50k", "unemp24", "pov24", "cw_spend24_1k", "op_cost24_10k", "tax_rev24_10k"]

    # Check binary N=274 baseline vs inclusive N=276 (including Stockholm 0180 & Goteborg 1480!)
    # Also check population-weighted (pop24 and child_pop24) fractional logit across all 276 valid munis!
    c2_incl = c2.copy()
    # Threshold sensitivity: code Stockholm & Goteborg as binary at >=50% vs >=75%
    c2_thr50 = c2.copy()
    c2_thr50.loc[c2_thr50["code"].isin(["0180", "1480"]), "V2026"] = (c2_thr50.loc[c2_thr50["code"].isin(["0180", "1480"]), "V2026"] >= 0.5).astype(float)
    c2_thr50.loc[c2_thr50["code"].isin(["0180", "1480"]), "V2025"] = (c2_thr50.loc[c2_thr50["code"].isin(["0180", "1480"]), "V2025"] >= 0.5).astype(float)
    c2_thr75 = c2.copy()
    c2_thr75.loc[c2_thr75["code"].isin(["0180", "1480"]), "V2026"] = (c2_thr75.loc[c2_thr75["code"].isin(["0180", "1480"]), "V2026"] >= 0.75).astype(float)
    c2_thr75.loc[c2_thr75["code"].isin(["0180", "1480"]), "V2025"] = (c2_thr75.loc[c2_thr75["code"].isin(["0180", "1480"]), "V2025"] >= 0.75).astype(float)

    results["critique1_case2_inclusive"] = {
        "sthlm_gbg_values": c2[c2["code"].isin(["0180", "1480"])][["code", "name", "M15", "M24", "pop24", "child_pop24", "V2023", "V2024", "V2025", "V2026"]].to_dict("records"),
        "bin274_L1_2026": logit_clustered(c2_bin, "V2026", ["M15_5"]),
        "bin274_LBase15_2026": logit_clustered(c2_bin, "V2026", x_base15),
        "bin274_LContemp24_2026": logit_clustered(c2_bin, "V2026", x_contemp24),
        "bin274_L3_2026": logit_clustered(c2_bin, "V2026", x_l3),
        "bin274_LBase15_2025": logit_clustered(c2_bin, "V2025", x_base15),
        "bin274_LContemp24_2025": logit_clustered(c2_bin, "V2025", x_contemp24),
        "bin274_L3_2025": logit_clustered(c2_bin, "V2025", x_l3),
        # Fractional logit including Stockholm & Goteborg (N=276)
        "incl276_frac_LBase15_2026": logit_clustered(c2_incl, "V2026", x_base15, fractional=True),
        "incl276_frac_LContemp24_2026": logit_clustered(c2_incl, "V2026", x_contemp24, fractional=True),
        "incl276_frac_L3_2026": logit_clustered(c2_incl, "V2026", x_l3, fractional=True),
        "incl276_frac_L3_2025": logit_clustered(c2_incl, "V2025", x_l3, fractional=True),
        "incl276_frac_childpopW_LBase15_2026": logit_clustered(c2_incl, "V2026", x_base15, fractional=True, weights_col="child_pop24"),
        "incl276_frac_childpopW_LContemp24_2026": logit_clustered(c2_incl, "V2026", x_contemp24, fractional=True, weights_col="child_pop24"),
        "incl276_frac_childpopW_L3_2026": logit_clustered(c2_incl, "V2026", x_l3, fractional=True, weights_col="child_pop24"),
        "incl276_frac_childpopW_L3_2025": logit_clustered(c2_incl, "V2025", x_l3, fractional=True, weights_col="child_pop24"),
        "incl276_thr50_L3_2026": logit_clustered(c2_thr50, "V2026", x_l3),
        "incl276_thr75_L3_2026": logit_clustered(c2_thr75, "V2026", x_l3),
    }

    # =========================================================================
    # CRITIQUE 3c: VIND28 24-MONTH CYCLE EXPIRATION VS MEASUREMENT NOISE AUDIT
    # =========================================================================
    # Linked 2024-2025-2026 binary sample
    p2426 = c2_bin.dropna(subset=["V2024", "V2025", "V2026"]).copy()
    # Partition 2025 compliant (V2025 == 1) into:
    #   Newly compliant in 2025 (V2024 == 0, V2025 == 1): CANNOT expire by 24-month rule in Feb-Mar 2026!
    #   Continuously compliant (V2024 == 1, V2025 == 1): CAN expire by 24-month rule in 2026!
    new25 = p2426[(p2426["V2024"] == 0) & (p2426["V2025"] == 1)]
    cont25 = p2426[(p2426["V2024"] == 1) & (p2426["V2025"] == 1)]
    new25_exit = int((new25["V2026"] == 0).sum())
    cont25_exit = int((cont25["V2026"] == 0).sum())
    # Fisher exact test comparing exit rates
    _, fisher_p = stats.fisher_exact([[new25_exit, len(new25) - new25_exit], [cont25_exit, len(cont25) - cont25_exit]])

    # Also check by high_share group!
    by_grp = {}
    for gval, gname in [(1, "high_share"), (0, "comparison")]:
        gn = new25[new25["high_share"] == gval]
        gc = cont25[cont25["high_share"] == gval]
        by_grp[gname] = {
            "new25_n": len(gn), "new25_exit_n": int((gn["V2026"] == 0).sum()),
            "new25_exit_pct": float(100.0 * (gn["V2026"] == 0).mean()) if len(gn) else np.nan,
            "cont25_n": len(gc), "cont25_exit_n": int((gc["V2026"] == 0).sum()),
            "cont25_exit_pct": float(100.0 * (gc["V2026"] == 0).mean()) if len(gc) else np.nan,
        }

    # Multi-year volatility in 2020-2026 (7 waves, 6 adjacent transitions) among complete 2020-2026 binary munis
    yrs_2026 = ["V2020", "V2021", "V2022", "V2023", "V2024", "V2025", "V2026"]
    p2026 = c2_bin.dropna(subset=yrs_2026).copy()
    mat = p2026[yrs_2026].values
    flips = np.sum(np.abs(np.diff(mat, axis=1)), axis=1)
    # Count "impossible 1-year spikes" (0 -> 1 -> 0 across any consecutive 3 years in 2020-2026, impossible under literal 24-month validity!)
    spikes_010 = 0
    total_01_events = 0
    for t in range(1, mat.shape[1] - 1):
        is_01 = (mat[:, t - 1] == 0) & (mat[:, t] == 1)
        total_01_events += int(np.sum(is_01))
        spikes_010 += int(np.sum(is_01 & (mat[:, t + 1] == 0)))

    # 2024 -> 2026 direct transition rates
    c2426_all = c2_bin.dropna(subset=["V2024", "V2026"]).copy()
    ret_2426 = float(100.0 * c2426_all.loc[c2426_all["V2024"] == 1, "V2026"].mean())
    adopt_2426 = float(100.0 * c2426_all.loc[c2426_all["V2024"] == 0, "V2026"].mean())

    results["critique3c_vind28_noise_audit"] = {
        "n_linked_24_25_26": len(p2426),
        "new25_0_to_1_n": len(new25),
        "new25_0_1_0_exit_n": new25_exit,
        "new25_0_1_0_exit_pct": float(100.0 * new25_exit / len(new25)),
        "cont25_1_to_1_n": len(cont25),
        "cont25_1_1_0_exit_n": cont25_exit,
        "cont25_1_1_0_exit_pct": float(100.0 * cont25_exit / len(cont25)),
        "fisher_exact_p": float(fisher_p),
        "by_group": by_grp,
        "n_complete_2020_2026": len(p2026),
        "mean_flips_6transitions": float(np.mean(flips)),
        "pct_ge2_flips": float(100.0 * np.mean(flips >= 2)),
        "pct_ge3_flips": float(100.0 * np.mean(flips >= 3)),
        "total_01_events_2020_2025": total_01_events,
        "spikes_010_count": spikes_010,
        "spikes_010_rate_pct": float(100.0 * spikes_010 / total_01_events) if total_01_events else np.nan,
        "direct_2024_2026_retention_pct": ret_2426,
        "direct_2024_2026_adoption_pct": adopt_2426,
    }

    # =========================================================================
    # CRITIQUE 4b: CASE 2 LOGITS WITH CASE 1 CHILD MIGRANT-BACKGROUND SHARES (F, Q)
    # =========================================================================
    ctrl24 = ["ln_pop24", "inc24_50k", "unemp24", "pov24", "cw_spend24_1k", "op_cost24_10k", "tax_rev24_10k"]
    ctrl15 = ["ln_pop15", "inc15_50k", "pov15"]
    c4b = {}
    for ycol in ["V2026", "V2025"]:
        for xvar, ctrls, tag in [
            ("F17_15_5", ctrl15, "F17_15_Base15"),
            ("Q17_15_5", ctrl15, "Q17_15_Base15"),
            ("F17_24_5", ctrl24, "F17_24_Full24"),
            ("Q17_24_5", ctrl24, "Q17_24_Full24"),
            ("F20_24_5", ctrl24, "F20_24_Full24"),
            ("Q20_24_5", ctrl24, "Q20_24_Full24"),
        ]:
            c4b[f"{ycol}_{tag}_bin274"] = logit_clustered(c2_bin, ycol, [xvar] + ctrls)
            c4b[f"{ycol}_{tag}_incl276_frac"] = logit_clustered(c2_incl, ycol, [xvar] + ctrls, fractional=True)
    results["critique4b_case2_child_shares"] = c4b

    # Save full JSON
    out_path = RES / "enhanced_audit_results.json"
    out_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print("ALL ENHANCED ANALYSES COMPLETED. SAVED:", out_path)

    # Print crisp executive summary of key numbers
    print("\n=== 0. BASELINE REPLICATION CHECK ===")
    bc = results["baseline_check"]
    print(f"Metro 2024 U33401 mean={bc['metro_2024_mean']:.2f}, sd={bc['metro_2024_sd']:.2f}, n={bc['metro_2024_n']}")
    for k in ["metro_twfe_Q17_unw", "metro_twfe_Q17_wls", "metro_twfe_Q17_med_unw", "metro_twfe_Q17_med_wls", "nat_twfe_Q17_unw", "nat_twfe_Q17_wls", "nat_twfe_Q17_med_wls"]:
        r = bc[k]
        print(f"  {k:24s}: b={r['coef']:+.2f} [{r['ci_lo']:+.2f}, {r['ci_hi']:+.2f}], p={r['p']:.4f} (N={r['N']}/G={r['G']}, ESS={r['ess']:.1f})")

    print("\n=== 1. CRITIQUE 1: CASE 1 MNAR BOUNDS & CASE 2 INCLUSIVE FRACTIONAL LOGIT ===")
    c1 = results["critique1_case1_bounds"]
    for k in ["metro_manski_p10_p90_unw", "metro_manski_minmax_unw", "metro_manski_p10_p90_wls", "metro_manski_minmax_wls", "nat_manski_p10_p90_wls"]:
        print(f"  {k:28s}: [{c1[k]['lo']:+.3f}, {c1[k]['hi']:+.3f}]")
    for k in ["metro_stress_allmiss_120d_unw", "metro_stress_allmiss_120d_wls", "metro_stress_allmiss_max137d_wls", "nat_stress_allmiss_120d_wls"]:
        r = c1[k]
        print(f"  {k:34s}: b={r['coef']:+.3f} [{r['ci_lo']:+.3f}, {r['ci_hi']:+.3f}], p={r['p']:.4f}")
    c1_2 = results["critique1_case2_inclusive"]
    for k in ["bin274_LBase15_2026", "bin274_LContemp24_2026", "bin274_L3_2026", "incl276_frac_LBase15_2026", "incl276_frac_LContemp24_2026", "incl276_frac_L3_2026", "incl276_frac_childpopW_LBase15_2026", "incl276_frac_childpopW_LContemp24_2026", "incl276_frac_childpopW_L3_2026", "incl276_frac_L3_2025", "incl276_frac_childpopW_L3_2025"]:
        r = c1_2[k]
        vname = "M24_5" if "Contemp24" in k else "M15_5"
        v = r["vars"][vname]
        print(f"  {k:38s}: N={r['N']} OR={v['or']:.3f} [{v['or_lo']:.3f},{v['or_hi']:.3f}] p={v['p']:.3f} | AME={v['ame']:+.2f} [{v['ame_lo']:+.2f},{v['ame_hi']:+.2f}] p={v['ame_p']:.3f}")

    print("\n=== 2. CRITIQUE 2: MEDIAN VS MEAN WLS DECOMPOSITION ===")
    c2m = results["critique2_median_vs_mean"]
    print("  Stockholm trajectory:", c2m["stockholm_trajectory"])
    for k in ["metro_med_wls", "metro_med_wls_no_sthlm", "metro_med_unw_no_top3", "metro_med_wls_no_top3", "metro_skew_unw", "metro_skew_wls", "nat_skew_wls", "nat_med_wls_no_sthlm", "nat_med_sqrtwls"]:
        r = c2m[k]
        print(f"  {k:25s}: b={r['coef']:+.2f} [{r['ci_lo']:+.2f}, {r['ci_hi']:+.2f}], p={r['p']:.4f}")
    print("  Median WLS LOO summary:", c2m["metro_med_wls_loo_summary"])

    print("\n=== 3. CRITIQUE 3b: FULL 3-YEAR LAGGED (t-1: 2021-2023 -> 2022-2024 H1) ===")
    c3b = results["critique3b_lagged_tminus1_panel"]
    for k, r in c3b.items():
        print(f"  {k:30s}: b={r['coef']:+.2f} [{r['ci_lo']:+.2f}, {r['ci_hi']:+.2f}], p={r['p']:.4f} (N={r['N']}/G={r['G']})")

    print("\n=== 4. CRITIQUE 3c: VIND28 24-MONTH EXPIRATION VS NOISE AUDIT ===")
    c3c = results["critique3c_vind28_noise_audit"]
    print(json.dumps(c3c, ensure_ascii=False, indent=2))

    print("\n=== 5. CRITIQUE 4a: STATUTORY 120-DAY THRESHOLD ===")
    c4a = results["critique4a_statutory_120day"]
    print(f"  Metro 2024 >120d: {c4a['metro_2024_over120_count']}/44, National 2024 >120d: {c4a['nat_2024_over120_count']}/195 ({c4a['nat_2024_over120_pct']:.1f}%)")
    for k in ["metro_cs24_over120_Q17", "nat_cs24_over120_Q17", "metro_twfe_over120_unw", "metro_twfe_over120_wls", "nat_twfe_over120_wls", "metro_twfe_excess120_wls", "nat_twfe_excess120_wls"]:
        r = c4a[k]
        print(f"  {k:28s}: b={r['coef']:+.4f} [{r['ci_lo']:+.4f}, {r['ci_hi']:+.4f}], p={r['p']:.4f}")

    print("\n=== 6. CRITIQUE 4b: CASE 2 WITH CHILD SHARES (F, Q) ===")
    for k in ["V2026_F17_15_Base15_bin274", "V2026_Q17_15_Base15_bin274", "V2026_F17_24_Full24_bin274", "V2026_Q17_24_Full24_bin274", "V2026_Q20_24_Full24_incl276_frac", "V2025_Q17_24_Full24_bin274"]:
        r = results["critique4b_case2_child_shares"][k]
        vname = [vn for vn in r["vars"].keys() if vn.startswith(("F", "Q"))][0]
        v = r["vars"][vname]
        print(f"  {k:34s}: OR={v['or']:.3f} [{v['or_lo']:.3f},{v['or_hi']:.3f}] p={v['p']:.3f} | AME={v['ame']:+.2f} p={v['ame_p']:.3f}")

    print("\n=== 7. CRITIQUE 5: 2015 CROSS-SECTION BH & 191 vs 190 ===")
    for k, r in results["case1_cross_section_8tests"].items():
        print(f"  CS24 {k:8s}: b={r['coef']:+.3f} [{r['ci_lo']:+.3f}, {r['ci_hi']:+.3f}] p={r['p']:.3f} BH={r['bh']:.3f}")
    print("  191 vs 190 missing 2024 muni:", results["critique5_191_vs_190"]["missing_2024_muni"])


if __name__ == "__main__":
    main()

import warnings
warnings.filterwarnings('ignore')
from pathlib import Path
import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy.stats import t as tdist
from scipy.special import expit
from statsmodels.stats.outliers_influence import variance_inflation_factor

BASE = Path(r"C:\Users\PRO\.gemini\antigravity\brain\9d6ae787-273c-4524-95c2-c8afc5a34009\scratch\sweden_pkg")
d = pd.read_csv(BASE / "sweden_pdf_revision/national_290_extended.csv", dtype={"code": str, "county_code": str})
kp = pd.read_csv(BASE / "sweden_atlas/Kolada_panel.csv", dtype={"code": str})
mp = pd.read_csv(BASE / "sweden_atlas/Metro51_panel.csv", dtype={"code": str})
vp = pd.read_csv(BASE / "sweden_atlas/VIND_panel.csv", dtype={"code": str})

print("=== 0. DATA COVERAGE CHECK ===")
print("National 290 rows:", len(d))
print("Non-null F2024/P2024/Q2024 in national_290:", d[['F2024','P2024','Q2024']].notna().sum().to_dict())
print("VIND_panel status values by year:")
print(pd.crosstab(vp['year'], vp['status'], margins=True))

print("\n=== 1. B01: U33401 REPORTING SELECTION (SMD & IPW) ===")
d['logpop'] = np.log(d['N01951_2025'])
d['income50k'] = d['N00905_2024'] / 50000.0
d['child1000'] = d['N33016_2025'] / 1000.0
d['net10000'] = d['N03067_2025'] / 10000.0
d['tax10000'] = d['N03010_2025'] / 10000.0
d['is_metro'] = d['metro'].isin(['Stockholm', 'Göteborg', 'Malmö']).astype(int)

# 2024 reporting SMD (National 290 & Metro 51)
for scope_name, sub in [('National 290', d), ('Metro 51', d[d['is_metro']==1])]:
    rep = sub['U2024'].notna()
    print(f"\n[{scope_name}] U2024 reported={rep.sum()}, missing={(~rep).sum()}")
    for col in ['M2024', 'SCB2015', 'logpop', 'income2015', 'poverty2015', 'N00905_2024', 'N33016_2025']:
        a = sub.loc[rep, col].dropna()
        b = sub.loc[~rep, col].dropna()
        sd_pool = np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2)
        smd = (a.mean() - b.mean()) / sd_pool if sd_pool > 0 else np.nan
        print(f"  {col:12s}: rep={a.mean():10.2f}, miss={b.mean():10.2f}, SMD={smd:+.3f}")

# Panel reporting probability model & IPW for National M TWFE (2022-2025)
k22 = kp[kp['year'].between(2022, 2025)].merge(
    d[['code','county_code','SCB2015','income2015','poverty2015','logpop','is_metro']], on='code', how='left'
)
k22['rep'] = k22['U33401_days'].notna().astype(int)
rep_mod = smf.logit('rep ~ SCB2015 + income2015 + poverty2015 + logpop + is_metro + C(year)', data=k22).fit(disp=False)
k22['p_rep'] = rep_mod.predict(k22)
k22['ipw'] = np.where(k22['rep']==1, 1.0 / k22['p_rep'], np.nan)
obs_k = k22[k22['rep']==1].copy()
# Keep municipalities with >=2 obs for TWFE
counts = obs_k.groupby('code')['year'].transform('count')
obs_k2 = obs_k[counts >= 2].copy()
w = obs_k2['ipw']
ess = (w.sum()**2) / (w**2).sum()
print(f"\nNational M reporting logit: p_rep range [{k22['p_rep'].min():.3f}, {k22['p_rep'].max():.3f}], IPW range [{w.min():.2f}, {w.max():.2f}], ESS={ess:.1f}/{len(obs_k2)}")

# Helper: TWFE with optional weights and municipality cluster SE (CR1, t(G-1))
def run_twfe(df, ycol, xcols, wcol=None):
    # Demean/WLS with entity + year dummies
    sub = df.dropna(subset=[ycol] + xcols + ([wcol] if wcol else [])).copy()
    cnt = sub.groupby('code')['year'].transform('count')
    sub = sub[cnt >= 2].copy()
    f = f"{ycol} ~ " + " + ".join(xcols) + " + C(code) + C(year)"
    if wcol is None:
        fit = smf.ols(f, data=sub).fit(cov_type='cluster', cov_kwds={'groups': sub['code'], 'use_correction': True})
    else:
        fit = smf.wls(f, data=sub, weights=sub[wcol]).fit(cov_type='cluster', cov_kwds={'groups': sub['code'], 'use_correction': True})
    G = sub['code'].nunique()
    crit = tdist.ppf(0.975, G - 1)
    out = {}
    for x in xcols:
        b = fit.params[x]; se = fit.bse[x]
        p = 2 * tdist.sf(abs(b / se), G - 1)
        out[x] = (b, se, b - crit*se, b + crit*se, p, int(fit.nobs), G)
    return out

res_nat_unw = run_twfe(k22, 'U33401_days', ['N02926_pct'])
res_nat_ipw = run_twfe(k22, 'U33401_days', ['N02926_pct'], wcol='ipw')
print("National M TWFE (2022-25) Unweighted:", res_nat_unw['N02926_pct'])
print("National M TWFE (2022-25) IPW       :", res_nat_ipw['N02926_pct'])

# B02: National M restricted to 2022-2024 + Formal Metro x M interaction
k22_24 = k22[k22['year'].between(2022, 2024)].copy()
k22['M_x_metro'] = k22['N02926_pct'] * k22['is_metro']
k22_24['M_x_metro'] = k22_24['N02926_pct'] * k22_24['is_metro']
print("\n=== 2. B02: FORMAL METRO x M INTERACTION & 2022-24 WINDOW ===")
print("National M (2022-24) TWFE:", run_twfe(k22_24, 'U33401_days', ['N02926_pct'])['N02926_pct'])
print("Metro M (2022-24) TWFE   :", run_twfe(k22_24[k22_24['is_metro']==1], 'U33401_days', ['N02926_pct'])['N02926_pct'])
inter_22_25 = run_twfe(k22, 'U33401_days', ['N02926_pct', 'M_x_metro'])
inter_22_24 = run_twfe(k22_24, 'U33401_days', ['N02926_pct', 'M_x_metro'])
print("Interaction (2022-25) non-metro M:", inter_22_25['N02926_pct'])
print("Interaction (2022-25) M x Metro  :", inter_22_25['M_x_metro'])
print("Interaction (2022-24) non-metro M:", inter_22_24['N02926_pct'])
print("Interaction (2022-24) M x Metro  :", inter_22_24['M_x_metro'])

# IPW for Metro 51 Q TWFE (2022-2024)
m22 = mp[mp['year'].between(2022, 2024)].merge(
    d[['code','SCB2015','income2015','poverty2015','logpop']], on='code', how='left'
)
m22['rep'] = m22['U33401_days'].notna().astype(int)
m_rep_mod = smf.logit('rep ~ SCB2015 + income2015 + logpop + C(year)', data=m22).fit(disp=False)
m22['p_rep'] = m_rep_mod.predict(m22)
m22['ipw'] = np.where(m22['rep']==1, 1.0 / m22['p_rep'], np.nan)
mw = m22.loc[m22['rep']==1, 'ipw']
mess = (mw.sum()**2)/(mw**2).sum()
print(f"\nMetro Q reporting logit: p_rep [{m22['p_rep'].min():.3f}, {m22['p_rep'].max():.3f}], IPW [{mw.min():.2f}, {mw.max():.2f}], ESS={mess:.1f}/{len(mw)}")
print("Metro Q TWFE (2022-24) Unweighted:", run_twfe(m22, 'U33401_days', ['Q_pct'])['Q_pct'])
print("Metro Q TWFE (2022-24) IPW       :", run_twfe(m22, 'U33401_days', ['Q_pct'], wcol='ipw')['Q_pct'])

# B03: Full 43 LOO & top-5 municipal detail
print("\n=== 3. B03: FULL 43 LOO & TOP-5 INFLUENTIAL MUNICIPALITIES ===")
m_obs = m22.dropna(subset=['U33401_days','Q_pct']).copy()
m_obs = m_obs[m_obs.groupby('code')['year'].transform('count') >= 2].copy()
# FWL residualization
fit_q = smf.ols('Q_pct ~ C(code) + C(year)', data=m_obs).fit()
fit_u = smf.ols('U33401_days ~ C(code) + C(year)', data=m_obs).fit()
m_obs['q_tilde'] = fit_q.resid
m_obs['u_tilde'] = fit_u.resid
tot_num = (m_obs['q_tilde'] * m_obs['u_tilde']).sum()
tot_den = (m_obs['q_tilde'] ** 2).sum()
print(f"FWL check: num/den = {tot_num/tot_den:.4f}, within-SD of Q = {m_obs['q_tilde'].std(ddof=1):.4f}")
loo_rows = []
for code, grp in m_obs.groupby('code'):
    r = run_twfe(m_obs[m_obs['code'] != code], 'U33401_days', ['Q_pct'])['Q_pct']
    num_share = 100 * (grp['q_tilde'] * grp['u_tilde']).sum() / tot_num
    den_share = 100 * (grp['q_tilde'] ** 2).sum() / tot_den
    loo_rows.append(dict(code=code, name=grp['name'].iloc[0], beta_loo=r[0], p_loo=r[4], num_share=num_share, den_share=den_share))
loo_df = pd.DataFrame(loo_rows).sort_values('beta_loo')
print("LOO min/median/max:", loo_df['beta_loo'].min(), loo_df['beta_loo'].median(), loo_df['beta_loo'].max())
print("Count of LOO with p < 0.05:", (loo_df['p_loo'] < 0.05).sum(), "of", len(loo_df))
print("Lowest 6 LOO:")
print(loo_df.head(6).round(3).to_string(index=False))
print("Highest 3 LOO:")
print(loo_df.tail(3).round(3).to_string(index=False))
print("\nTop 5 municipalities year-by-year U33401 & Q:")
top5 = ['Öckerö', 'Nynäshamn', 'Upplands-Bro', 'Staffanstorp', 'Burlöv']
print(mp[mp['name'].isin(top5) & mp['year'].between(2022, 2024)][['name','year','U33401_days','Q_pct']].pivot(index='name', columns='year').round(2))

print("\n=== 4. C02: CONTINUOUS BASELINE FOREIGN SHARE x YEAR TWFE (2023-2026) ===")
vlong = d[d['binary_unit']==1].melt(
    id_vars=['code','county_code','SCB2015','high2015','long191','linked263'],
    value_vars=['V2023','V2024','V2025','V2026'],
    var_name='yr_str', value_name='vind'
)
vlong['year'] = vlong['yr_str'].str[1:].astype(int)
vlong['x5'] = vlong['SCB2015'] / 5.0
for sname, sub in [('190 common (2023-26)', vlong[(vlong['long191']==1) & (~vlong['code'].isin(vlong.loc[(vlong['year']==2024)&(vlong['vind'].isna()),'code']))]),
                   ('288 all available (2023-26)', vlong.dropna(subset=['vind']))]:
    sub = sub.dropna(subset=['vind']).copy()
    for yr in [2024, 2025, 2026]:
        sub[f'x5_{yr}'] = sub['x5'] * (sub['year'] == yr).astype(int)
    fit = smf.ols('vind ~ x5_2024 + x5_2025 + x5_2026 + C(code) + C(year)', data=sub).fit(
        cov_type='cluster', cov_kwds={'groups': sub['county_code'], 'use_correction': True}
    )
    G = sub['county_code'].nunique(); crit = tdist.ppf(0.975, G-1)
    print(f"\n[{sname}] N={int(fit.nobs)}, munis={sub['code'].nunique()}, counties={G} (pp per 5pp SCB2015, ref=2023):")
    for yr in [2024, 2025, 2026]:
        b = 100*fit.params[f'x5_{yr}']; se = 100*fit.bse[f'x5_{yr}']
        p = 2*tdist.sf(abs(b/se), G-1)
        print(f"  {yr} vs 2023: {b:+.2f} pp, 95% CI [{b-crit*se:+.2f}, {b+crit*se:+.2f}], p={p:.3f}")

print("\n=== 5. C03: LONG191 SELECTION SMD & L7/L8/L9 SAMPLE VS CONTROL DECOMPOSITION ===")
d288 = d[d['binary_unit']==1].copy()
inc = d288['long191'] == 1
print(f"Long191 included={inc.sum()}, excluded={(~inc).sum()}")
for col in ['SCB2015', 'income2015', 'poverty2015', 'logpop', 'N00905_2024', 'N33016_2025', 'V2026']:
    a = d288.loc[inc, col].dropna(); b = d288.loc[~inc, col].dropna()
    sd = np.sqrt((a.var(ddof=1)+b.var(ddof=1))/2)
    print(f"  {col:12s}: inc={a.mean():10.2f}, exc={b.mean():10.2f}, SMD={(a.mean()-b.mean())/sd:+.3f}")

# Separate sample vs V2025 control across 274, 263, 191
d['foreign5'] = d['SCB2015']/5
soc = 'logpop + income50k + N02280_2024 + N01455_2024'
fin = 'child1000 + net10000 + tax10000'
full = f'foreign5 + {soc} + {fin}'
for lbl, fml, sub in [
    ('274 no V2025 (L3)', f'V2026 ~ {full}', d),
    ('263 no V2025 (L7)', f'V2026 ~ {full}', d[d['linked263']==1]),
    ('263 + V2025  (L8)', f'V2026 ~ {full} + V2025', d[d['linked263']==1]),
    ('191 no V2025 (L9)', f'V2026 ~ {full}', d[d['long191']==1]),
    ('191 + V2025  (L9b)', f'V2026 ~ {full} + V2025', d[d['long191']==1]),
]:
    m = smf.logit(fml, data=sub, missing='drop')
    idx = m.data.row_labels; grp = sub.loc[idx, 'county_code']; G = grp.nunique(); crit = tdist.ppf(0.975, G-1)
    fit = m.fit(disp=False, cov_type='cluster', cov_kwds={'groups': grp, 'use_correction': True})
    b = fit.params['foreign5']; se = fit.bse['foreign5']; p = 2*tdist.sf(abs(b/se), G-1)
    bc = fit.params['child1000']; sec = fit.bse['child1000']; pc = 2*tdist.sf(abs(bc/sec), G-1)
    print(f"  {lbl:20s}: N={int(fit.nobs):3d} | foreign5 OR={np.exp(b):.3f} [{np.exp(b-crit*se):.3f},{np.exp(b+crit*se):.3f}] p={p:.3f} | child OR={np.exp(bc):.3f} p={pc:.3f}")

print("\n=== 6. C05: PERCENTILE SENSITIVITY OF 2025->2026 MANSKI BOUNDS (288 MUNIS) ===")
for q in [50, 60, 70, 75, 80]:
    thr = np.percentile(d['SCB2015'], q)  # national 290 percentile
    h = (d288['SCB2015'] >= thr).astype(int)
    res_yr = {}
    for yr in [2025, 2026]:
        col = f'V{yr}'
        lo = {}; hi = {}
        for g in [0, 1]:
            s = d288.loc[h==g, col]
            N = len(s); A = (s==1).sum(); M = s.isna().sum()
            lo[g] = 100*A/N; hi[g] = 100*(A+M)/N
        res_yr[yr] = (lo[1]-hi[0], hi[1]-lo[0])
    L25, U25 = res_yr[2025]; L26, U26 = res_yr[2026]
    dL, dU = L26 - U25, U26 - L25
    print(f"  P{q} (thr={thr:.3f}%, N_high={(h==1).sum()}): G25=[{L25:+.2f},{U25:+.2f}], G26=[{L26:+.2f},{U26:+.2f}], dG25->26=[{dL:+.2f},{dU:+.2f}]")

print("\n=== 7. C06: FISCAL SPECIFICATIONS (A-E) + BASELINE COVARIATES + VIF ===")
d['child_share'] = d['child_share_net_cost_pct']
d['income2015_50'] = d['income2015'] / 50.0
fis_specs = [
    ('(A) Child welfare only', f'V2026 ~ foreign5 + {soc} + child1000', 'child1000'),
    ('(B) Child + Tax rev', f'V2026 ~ foreign5 + {soc} + child1000 + tax10000', 'child1000'),
    ('(C) Child + Net op cost', f'V2026 ~ foreign5 + {soc} + child1000 + net10000', 'child1000'),
    ('(L3) Child + Net + Tax', f'V2026 ~ foreign5 + {soc} + child1000 + net10000 + tax10000', 'child1000'),
    ('(D) Child share of net cost (%)', f'V2026 ~ foreign5 + {soc} + child_share', 'child_share'),
    ('(Base) 2015 covariates only', 'V2026 ~ foreign5 + income2015_50 + poverty2015', None),
]
for lbl, fml, fvar in fis_specs:
    m = smf.logit(fml, data=d, missing='drop')
    idx = m.data.row_labels; grp = d.loc[idx, 'county_code']; G = grp.nunique(); crit = tdist.ppf(0.975, G-1)
    fit = m.fit(disp=False, cov_type='cluster', cov_kwds={'groups': grp, 'use_correction': True})
    bf = fit.params['foreign5']; sef = fit.bse['foreign5']; pf = 2*tdist.sf(abs(bf/sef), G-1)
    s_str = f"foreign5 OR={np.exp(bf):.3f} [{np.exp(bf-crit*sef):.3f},{np.exp(bf+crit*sef):.3f}] p={pf:.3f}"
    if fvar:
        bc = fit.params[fvar]; sec = fit.bse[fvar]; pc = 2*tdist.sf(abs(bc/sec), G-1)
        s_str += f" | {fvar} OR={np.exp(bc):.3f} [{np.exp(bc-crit*sec):.3f},{np.exp(bc+crit*sec):.3f}] p={pc:.3f}"
    print(f"  {lbl:32s}: {s_str} | AIC={fit.aic:.2f}")

# VIF for L3 predictors
X_l3 = d.dropna(subset=['V2026'])[['foreign5','logpop','income50k','N02280_2024','N01455_2024','child1000','net10000','tax10000']]
X_l3_c = sm.add_constant(X_l3)
vifs = {col: variance_inflation_factor(X_l3_c.values, i+1) for i, col in enumerate(X_l3.columns)}
print("L3 VIFs:", {k: round(v, 2) for k, v in vifs.items()})

print("\n=== 8. C07: INTEGRATED STATE-INTERACTION LOGIT FORMAL TEST (263 LINKED) ===")
d263 = d[d['linked263']==1].copy()
int_fml = 'V2026 ~ V2025 * (foreign5 + child1000 + logpop + income50k)'
m_int = smf.logit(int_fml, data=d263)
grp = d263['county_code']; G = grp.nunique(); crit = tdist.ppf(0.975, G-1)
fit_int = m_int.fit(disp=False, cov_type='cluster', cov_kwds={'groups': grp, 'use_correction': True})
for term in ['foreign5', 'V2025:foreign5', 'child1000', 'V2025:child1000']:
    b = fit_int.params[term]; se = fit_int.bse[term]; p = 2*tdist.sf(abs(b/se), G-1)
    print(f"  {term:18s}: coef={b:+.3f}, SE={se:.3f}, OR={np.exp(b):.3f}, 95% CI [{b-crit*se:+.3f},{b+crit*se:+.3f}], p={p:.3f}")

# Standardized probability contrast for +1000 SEK child spending and +5pp foreign5 under s=0 vs s=1
from patsy import dmatrix
from statsmodels.tools.numdiff import approx_fprime
rhs = 'V2025 * (foreign5 + child1000 + logpop + income50k)'
def pred_mean(b_vec, df_mod):
    X = np.asarray(dmatrix(rhs, df_mod))
    return 100.0 * expit(X @ b_vec).mean()
b_vec = fit_int.params.to_numpy(); cov_int = fit_int.cov_params().to_numpy()
for var, delta, label in [('foreign5', 1.0, '+5pp foreign'), ('child1000', 1.0, '+1000 SEK child')]:
    def diff_fn(bv):
        d0 = pred_mean(bv, d263.assign(V2025=0, **{var: d263[var]+delta})) - pred_mean(bv, d263.assign(V2025=0))
        d1 = pred_mean(bv, d263.assign(V2025=1, **{var: d263[var]+delta})) - pred_mean(bv, d263.assign(V2025=1))
        return d1 - d0
    d0_val = pred_mean(b_vec, d263.assign(V2025=0, **{var: d263[var]+delta})) - pred_mean(b_vec, d263.assign(V2025=0))
    d1_val = pred_mean(b_vec, d263.assign(V2025=1, **{var: d263[var]+delta})) - pred_mean(b_vec, d263.assign(V2025=1))
    est = diff_fn(b_vec); g = approx_fprime(b_vec, diff_fn); se = np.sqrt(g @ cov_int @ g); p = 2*tdist.sf(abs(est/se), G-1)
    print(f"  Std prob effect ({label}): s=0: {d0_val:+.2f}pp, s=1: {d1_val:+.2f}pp, diff(s1-s0)={est:+.2f}pp [{est-crit*se:+.2f},{est+crit*se:+.2f}], p={p:.3f}")

print("\n=== 9. D01: LEAVE-ONE-COUNTY-OUT FOR L3 (21 COUNTIES) ===")
loco_f, loco_c = [], []
for cty in sorted(d['county_code'].unique()):
    sub = d[d['county_code'] != cty]
    m = smf.logit(f'V2026 ~ {full}', data=sub, missing='drop')
    idx = m.data.row_labels; grp = sub.loc[idx, 'county_code']
    fit = m.fit(disp=False, cov_type='cluster', cov_kwds={'groups': grp, 'use_correction': True})
    loco_f.append(np.exp(fit.params['foreign5']))
    loco_c.append(np.exp(fit.params['child1000']))
print(f"L3 LOCO foreign5 OR range : [{min(loco_f):.3f}, {max(loco_f):.3f}]")
print(f"L3 LOCO child1000 OR range: [{min(loco_c):.3f}, {max(loco_c):.3f}]")
print("County cluster sizes (N=274): min=", d.dropna(subset=['V2026']).groupby('county_code').size().min(),
      "median=", d.dropna(subset=['V2026']).groupby('county_code').size().median(),
      "max=", d.dropna(subset=['V2026']).groupby('county_code').size().max())

print("\n=== 10. D02: SPATIAL AUTOCORRELATION OF REGRESSION RESIDUALS (3/5/8-NN) ===")
def haversine_matrix(lat, lon):
    R = 6371.0
    lat_r = np.radians(lat); lon_r = np.radians(lon)
    dlat = lat_r[:, None] - lat_r[None, :]
    dlon = lon_r[:, None] - lon_r[None, :]
    a = np.sin(dlat/2)**2 + np.cos(lat_r[:,None])*np.cos(lat_r[None,:])*np.sin(dlon/2)**2
    return 2*R*np.arcsin(np.sqrt(a))

def moran_knn(vals, lat, lon, k=5, nperm=999, seed=20261128):
    D = haversine_matrix(lat, lon)
    n = len(vals)
    np.fill_diagonal(D, np.inf)
    W = np.zeros((n, n))
    for i in range(n):
        nn = np.argsort(D[i])[:k]
        W[i, nn] = 1.0 / k
    z = vals - vals.mean()
    denom = np.sum(z**2)
    I = (n / W.sum()) * (z @ (W @ z)) / denom
    rng = np.random.default_rng(seed)
    ge = 0
    for _ in range(nperm):
        zp = rng.permutation(z)
        Ip = (n / W.sum()) * (zp @ (W @ zp)) / denom
        if abs(Ip) >= abs(I):
            ge += 1
    pval = (ge + 1) / (nperm + 1)
    return I, pval

# L3 Pearson residuals (N=274)
d274 = d.dropna(subset=['V2026']).copy()
m_l3 = smf.logit(f'V2026 ~ {full}', data=d274).fit(disp=False)
p_hat = m_l3.predict(d274)
d274['l3_pearson_resid'] = (d274['V2026'] - p_hat) / np.sqrt(p_hat * (1 - p_hat))
d274['l3_raw_resid'] = d274['V2026'] - p_hat

# U2024 cross-sectional OLS residuals (Metro 44 & National 195)
m44 = d[(d['is_metro']==1) & (d['U2024'].notna())].copy()
m44['u_resid'] = smf.ols('U2024 ~ Q2024 + C(metro)', data=m44).fit().resid
n195 = d[d['U2024'].notna()].copy()
n195['u_resid'] = smf.ols('U2024 ~ M2024', data=n195).fit().resid

for name, df_s, col in [
    ('V2026 raw (N=274)', d274, 'V2026'),
    ('L3 Pearson resid (N=274)', d274, 'l3_pearson_resid'),
    ('U2024 National OLS resid (N=195)', n195, 'u_resid'),
    ('U2024 Metro Q OLS resid (N=44)', m44, 'u_resid'),
]:
    parts = []
    for k in [3, 5, 8]:
        I, pv = moran_knn(df_s[col].to_numpy(), df_s['lat'].to_numpy(), df_s['lon'].to_numpy(), k=k)
        parts.append(f"{k}-NN: I={I:+.3f} (p={pv:.3f})")
    print(f"  {name:34s}: " + " | ".join(parts))

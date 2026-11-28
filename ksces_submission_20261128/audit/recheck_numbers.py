"""Finite audit of the two numerical discrepancies; no causal identification claim."""
from pathlib import Path
import importlib.util, json, sys
import numpy as np, pandas as pd
from scipy.stats import t
import statsmodels.formula.api as smf

PROJECT=Path(__file__).resolve().parents[1]
BASE=PROJECT/'audit/public_repo/sweden-child-protection'
REP=BASE/'integrated_latex_20261118/reproduction'
OUT=PROJECT/'audit/runs/recheck-001'
OUT.mkdir(parents=True,exist_ok=True)

def cluster_fit(formula,data,term):
    model=smf.ols(formula,data)
    result=model.fit(cov_type='cluster',cov_kwds={'groups':data.municipality_code,'use_correction':True},use_t=True)
    X=model.exog; e=result.resid.to_numpy(); G=data.municipality_code.nunique(); n,k=X.shape
    bread=np.linalg.inv(X.T@X)
    scores=np.vstack([X[data.municipality_code.eq(code)].T@e[data.municipality_code.eq(code)] for code in data.municipality_code.unique()])
    cr0=bread@scores.T@scores@bread
    correction=G/(G-1)*(n-1)/(n-k)
    np.testing.assert_allclose(result.cov_params(),cr0*correction,atol=1e-7,rtol=1e-7)
    j=model.exog_names.index(term)
    ci=result.conf_int().loc[term]
    record=dict(n=n,k=k,groups=G,beta=float(result.params[term]),se=float(result.bse[term]),lo=float(ci.iloc[0]),hi=float(ci.iloc[1]),p=float(result.pvalues[term]),cr1_correction=correction,cr0_variance=float(cr0[j,j]),formula=formula)
    return result,record

d=pd.read_csv(BASE/'data/metro_51_panel.csv',dtype={'municipality_code':str})
d=d[d.year.le(2024)].dropna(subset=['U33401_days']).copy()
counts=d.groupby('municipality_code').size()
d=d[d.municipality_code.isin(counts[counts.eq(3)].index)].copy()
assert len(d)==120 and d.municipality_code.nunique()==40
d['q']=100*d.two_foreign_parents_among_Sweden_born
d['q_bar']=d.groupby('municipality_code').q.transform('mean')
d['q_within']=d.q-d.q_bar
fe,fer=cluster_fit('U33401_days ~ q + C(municipality_code) + C(year)',d,'q')
hy,hyw=cluster_fit('U33401_days ~ q_within + q_bar + C(year) + C(metro)',d,'q_within')
hyb={k:float(v) for k,v in zip(['beta','se'],[hy.params['q_bar'],hy.bse['q_bar']])}
hyb.update(lo=float(hy.conf_int().loc['q_bar'].iloc[0]),hi=float(hy.conf_int().loc['q_bar'].iloc[1]),p=float(hy.pvalues['q_bar']))
np.testing.assert_allclose(fer['beta'],hyw['beta'],atol=1e-9)
np.testing.assert_allclose(fer['cr0_variance'],hyw['cr0_variance'],atol=1e-8)
ratio=fer['se']/hyw['se']
np.testing.assert_allclose(ratio,np.sqrt((120-hyw['k'])/(120-fer['k'])),atol=1e-8)
print('WITHIN',json.dumps({'TWFE':fer,'hybrid_within':hyw,'hybrid_between':hyb,'se_ratio':ratio}),flush=True)

# Import the public, documented reconstruction without changing its source.
sys.path.insert(0,str(REP))
spec=importlib.util.spec_from_file_location('public_dml_analysis',REP/'analysis.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
module.P=OUT
(OUT/'results').mkdir(exist_ok=True)
b=pd.read_csv(REP/'data/municipality_analysis_wide.csv',dtype={'code':str,'county':str})
a=b[b.long_panel].copy()
assert len(a)==191 and a.high_foreign_2015.sum()==51 and a.county.nunique()==21
archived=pd.read_csv(REP/'results/dml_main.csv')
rows=[];phis=[]
for pre,post in [(2023,2025),(2023,2026),(2025,2026)]:
    row=module.fit(a,pre,post,save=True)
    old=archived[archived.period.eq(f'{post}-{pre}')].iloc[0]
    np.testing.assert_allclose([row[k] for k in ['estimate_pp','se_pp','lo_pp','hi_pp']],old[['estimate_pp','se_pp','lo_pp','hi_pp']].to_numpy(float),atol=1e-8,rtol=0)
    oof=pd.read_csv(OUT/'results'/f'oof_{post}_{pre}.csv',dtype={'code':str,'county':str})
    # Independent score and clustered-SE recomputation from saved held-out predictions.
    exposure=oof.high_foreign_2015.to_numpy(float);delta=oof.delta_y.to_numpy(float)
    prop=oof.ps_clipped.to_numpy(float);g0=oof.g0_oof.to_numpy(float)
    w=(1-exposure)*prop/(1-prop);residual=delta-g0
    theta=np.sum(exposure*residual)/exposure.sum()-np.sum(w*residual)/w.sum()
    phi=-exposure/exposure.mean()*theta+(exposure/exposure.mean()-w/w.mean())*residual
    assert abs(phi.mean())<1e-12
    sums=pd.Series(phi).groupby(oof.county.to_numpy()).sum().to_numpy()
    se=np.sqrt(21/20*(sums@sums)/191**2)
    np.testing.assert_allclose([100*theta,100*se],[row['estimate_pp'],row['se_pp']],atol=1e-9)
    # Constant nuisance predictions reduce to the observed group-change contrast.
    dy=a['y'+str(post)].to_numpy()-a['y'+str(pre)].to_numpy();h=a.high_foreign_2015.to_numpy()
    simple=dy[h==1].mean()-dy[h==0].mean()
    constant,_,_=module.score(h,dy,np.full(191,h.mean()),np.full(191,dy[h==0].mean()),a.county)
    np.testing.assert_allclose(simple*100,constant['estimate_pp'],atol=1e-10)
    rows.append(row);phis.append(phi)
    print('DML',json.dumps(row),flush=True)

average_theta=(rows[0]['estimate_pp']+rows[1]['estimate_pp'])/200
average_phi=(phis[0]+phis[1])/2
average=module.infer(average_phi,a.county,average_theta)
average.update(definition='Equal-weight average of the 2025-2023 and 2026-2023 estimates; average influence function; not a newly tuned fit')
print('AVERAGE',json.dumps(average),flush=True)

# Recalculate the already-published fold-only diagnostic from its stored held-out scores.
oof_all=pd.read_csv(REP/'results/second_audit_oof.csv',dtype={'code':str,'county':str})
models=pd.read_csv(REP/'results/second_audit_models.csv')
fold_rows=models[models.family.eq('fold_only')]
assert len(fold_rows)==30
for _,r in fold_rows.iterrows():
    o=oof_all[(oof_all.setting==r.setting)&(oof_all.period==r.period)]
    assert len(o)==191
    sums=o.groupby('county').influence.sum().to_numpy()
    se=np.sqrt(21/20*(sums@sums)/191**2)*100
    np.testing.assert_allclose(se,r.se_pp,atol=1e-8)
summary=[]
for period,g in fold_rows.groupby('period'):
    summary.append(dict(period=period,n=len(g),minimum_pp=float(g.estimate_pp.min()),maximum_pp=float(g.estimate_pp.max()),p_below_05=int((g.p_value<.05).sum()),retrained_in_this_run=False,archived_oof_inference_recomputed=True))

results=dict(repository='duomo77/2ndbrainforsocialscience',commit='68b90a341d4ec91bdf26cd0ed9759bfc45170573',
 assertion_tested='Public DML reconstruction matches archived results; FE and hybrid CI difference equals CR1 parameter-count correction on the same 120 rows',
 within=dict(TWFE=fer,hybrid_within=hyw,hybrid_between=hyb,se_ratio=ratio),dml=rows,dml_average=average,fold_only_diagnostic=summary,
 legacy=dict(mean_of_reported_18_10_and_minus8_36=(18.10-8.36)/2,reported_average=4.70,original_legacy_code_located=False),
 checks=['120 rows / 40 municipalities','191 rows / 51 high / 21 counties','Matrix sandwich equals statsmodels','Identical within coefficient and CR0 variance','SE ratio equals sqrt((N-K_hybrid)/(N-K_FE))','Public code retraining agrees with archived DML estimates and SEs to 1e-8 pp','Held-out score and clustered variance independently recomputed','Constant nuisances reduce to simple contrast','Average estimator uses common-row average influence functions'],
 non_claims=['No exact reproduction of the legacy 18.10/-8.36/-26.46 estimates','No causal treatment-effect identification','2026-11-26 national fiscal-logit code/data absent from examined public tree','No universal robustness statement from 10 archived fold allocations'])
(OUT/'results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
pd.DataFrame(rows).to_csv(OUT/'dml_recomputed.csv',index=False)
pd.DataFrame([dict(model='TWFE',**fer),dict(model='hybrid_within',**hyw)]).to_csv(OUT/'within_comparison.csv',index=False)

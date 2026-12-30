"""Sensitivity only. Refit the same three targets, score 2021–25 and replay two existing rules."""
import os,sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ["OMP_WAIT_POLICY"]="PASSIVE"
if __name__=="__main__" and hasattr(os,"sched_setaffinity"):
    os.sched_setaffinity(0,sorted(os.sched_getaffinity(0))[:2])
from evidence.repairs import (ROOT,D,R,K,HERE,digest,require,apply_fundamentals,save)
import json
import subprocess
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
from lab import targets as t
from lab.learn import inputs
from campaign.train import sample

CAM=ROOT/'campaign'
from campaign.bridge import signature,verify
from hashlib import sha256


def cache_paths():
    state=verify()
    # launch.cjs hashes insertion-ordered compact JSON. Training uses Python's
    # sorted representation. Both names are regenerated from this campaign.
    key=sha256(json.dumps(state,separators=(',',':')).encode()).hexdigest()
    annual=CAM/'cache'/key/'annual.json'
    cache=CAM/'cache'/signature(state)
    require(annual.exists() and (cache/'checksums.json').exists(),
            'Rebuild the campaign cache first with node campaign/launch.cjs 50')
    require(digest(annual)==annual.with_suffix('.json.sha256').read_text().strip(),
            'Annual data changed')
    return annual,cache,state


TRIAL=CAM/'runs'/'research-01'/'trial-04.json'
SCORES=['raw_prob','beat_prob','upside','downside','score']
POLICIES=['original','corrected','confirmed']


def start():
    ANNUAL,CACHE,state=cache_paths()
    check=json.loads((CACHE/'checksums.json').read_text())
    require(check['state']==state==json.loads(ANNUAL.read_text())['state'],'Different research snapshots')
    for key in ('x','z'):
        require(digest(CACHE/f'{key}.parquet')==check[key],'Feature cache changed')
    manifest=json.loads((R/'manifest.json').read_text())
    require(digest(t.PROTOCOL)==manifest['protocol_sha256'],'Protocol changed')
    require(digest(D/'fundamentals.csv.gz')==manifest['sources']['fundamentals.csv.gz'],'Accounting data changed')
    x,z=[pd.read_parquet(CACHE/f'{k}.parquet') for k in ('x','z')]
    pd.testing.assert_frame_equal(z,pd.read_parquet(R/'outcomes.parquet'),check_exact=True)
    require(list(x)==t.FEATURES and x.index.equals(z.index),'Feature mismatch')
    # Drop post-test cohorts before inspecting any financial features or fitting.
    keep=z.date.lt('2025-01')
    x,z=x.loc[keep].copy(),z.loc[keep].copy()
    raw=z[K].merge(pd.read_csv(D/'fundamentals.csv.gz'),on=K,how='left',validate='1:1')
    raw.index=z.index
    require(raw.cik.notna().all() and raw[K].equals(z[K]),'Raw financial alignment failed')
    published=pd.read_parquet(R/'rolling.parquet').query('2021<=year<=2025')
    return x,z,raw,published


def rerank(x,raw,policy):
    # Reuse other cached columns exactly. The two news columns supply the missingness
    # API required by inputs(). Their outputs are discarded, leaving news unchanged.
    f=raw if policy=='original' else apply_fundamentals(raw,policy)
    timed=f.filing_date.notna()
    require((pd.to_datetime(f.loc[timed,'date'])-pd.to_datetime(f.loc[timed,'filing_date'])).dt.days.ge(2).all(),
            'Unreleased financial statement')
    cols=[k for k in x if k.startswith(('f_','v_'))]
    ranked=inputs(f.assign(n_tone=np.nan,n_market_tone=np.nan))[cols]
    if policy=='original':
        pd.testing.assert_frame_equal(x[cols],ranked,check_exact=True)
    updated=x.copy()
    updated.loc[:,cols]=ranked
    return updated,updated[cols].ne(x[cols]).any(axis=1)


def refit(x,z,changed,policy,reference):
    prior=pd.DataFrame()
    forecasts=[]
    folds=[]
    for year in range(2017,2026):
        day=z.loc[z.date.str.startswith(f'{year-1}-12'),'date'].unique().item()
        valid,risk=sample(z,day,'base')
        test=z.date.eq(day)
        tr,te=x.loc[valid],x.loc[test]
        if year<2021:
            # Earlier out-of-sample predictions are needed only for Platt calibration.
            cls=t.LGBMClassifier(objective='binary',**t.P['lightgbm']).fit(tr,z.loc[valid,'beat'])
            raw=cls.predict_proba(te)[:,1]
        else:
            fit=t.fit(x,z,day,prior)
            summary=fit['summary']
            require(summary['calibration_years']==list(range(year-4,year-1)),'Calibration drift')
            require(summary['terminal_rows']==valid.sum() and summary['risk_rows']==risk.sum(),'Mask drift')
            # All selection metadata and issuer/industry constraints are fixed.
            meta=reference[reference.year==year].set_index('ticker').loc[z.loc[test,'ticker']].reset_index()
            meta.index=te.index
            require(meta[K].equals(z.loc[test,K]),'Metadata alignment')
            pred=t.predict(meta.rename(columns={'sector':'historical_sector'}),te,fit)
            if policy=='original':
                np.testing.assert_allclose(pred[SCORES],meta[SCORES],rtol=0,atol=1e-12)
                np.testing.assert_equal(pred.selected_rank.to_numpy(),meta.selected_rank.to_numpy())
            raw=pred.raw_prob.to_numpy()
            forecasts.append(pred[K+SCORES].assign(year=year,policy=policy))
            folds.append(dict(policy=policy,year=year,cutoff=day,known=summary['available'],
                through=summary['through'],n=int(valid.sum()),risk_rows=int(risk.sum()),
                calibration=summary['calibration_years'],changed_training=int((changed&valid).sum()),
                changed_signal=int((changed&test).sum())))
            print(policy,year,folds[-1]['changed_training'],'affected training rows',flush=True)
        prior=pd.concat([prior,z.loc[test,['date','end','available','beat']].assign(
            year=year,raw_prob=raw)],ignore_index=True)
    return pd.concat(forecasts,ignore_index=True),folds


def replay(pred,policy):
    # Same floating-point serialization as campaign.bridge.export.
    ANNUAL,_,_=cache_paths()
    payload=pred.to_json(orient='records',double_precision=15)
    run=subprocess.run(['node',str(HERE/'refit.cjs'),str(ANNUAL),str(TRIAL),policy],
                       input=payload,text=True,check=True,stdout=subprocess.PIPE)
    result=json.loads(run.stdout)
    if policy=='original':
        # Check published order and fees per target along with all daily observations.
        p=pd.read_csv(R/'picks.csv')
        nav=pd.read_csv(R/'daily.csv')
        for rule in ('blend','chance','upper','defense'):
            item=result[rule]
            item['old_ledger_end']=float(nav[rule].iloc[len(item['nav'])-1])
            if rule=='blend':
                np.testing.assert_allclose(item['nav'],nav[rule].iloc[:len(item['nav'])],rtol=0,atol=1e-6)
            for fold in item['years']:
                selected=p[(p.model==rule)&(p.year==fold['year'])].sort_values('order')
                require(list(selected.ticker)==[r['ticker'] for r in fold['picks']],'Historical orders changed')
    return result


def main():
    x,z,raw,reference=start()
    history={}
    folds=[]
    scores=[]
    for policy in POLICIES:
        matrix,changed=rerank(x,raw,policy)
        pred,details=refit(matrix,z,changed,policy,reference)
        history[policy]=replay(pred,policy)
        print('Verified',policy,{r:round(d['total'],5) for r,d in history[policy].items()},flush=True)
        folds.extend(details)
        scores.append(pred)
        save(pd.DataFrame(folds),'refit_cohorts.csv')
        save(pd.concat(scores,ignore_index=True),'refit_scores.csv.gz')
        (HERE/'refit_replay.json').write_text(json.dumps(history,allow_nan=False,separators=(',',':')))
    from evidence.refit_report import report
    report(history)


if __name__=='__main__':
    with threadpool_limits(limits=1,user_api='blas'):
        main()

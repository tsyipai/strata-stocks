"""Data coverage by cohort and a deliberately extreme missing-label diagnostic."""
from lab.walk import OUT,D,KEYS,PERIOD,PROTOCOL,prices,build_panel,training_mask
from lab.learn import inputs,model
from lab.replay import choose,factors
import numpy as np
import json
import pandas as pd

def attrition(labels,signal):
    """Used only for diagnostics. Index exit information never reaches the predictor."""
    mask=training_mask(labels,signal)
    roster=pd.read_csv(D/'members.csv',keep_default_na=False)
    inc=roster.merge(pd.read_csv(D/'intervals.csv',keep_default_na=False),
        on=['ticker','start_date'],validate='m:1')
    qualified=labels[mask].merge(inc[['ticker','date','end_date']],on=KEYS,validate='1:1')
    expired=(qualified.end_date!='')&(qualified.end_date<=qualified.end)
    groups=[]
    for name,g in [('left',qualified[expired]),('stayed',qualified[~expired])]:
        groups.append(dict(group=name,records=len(g),missing=int(g.target.isna().sum()),
                           rate=float(g.target.isna().mean())))
    return groups

def sensitivity(z,p,x,signal,protocol):
    """For each year refit just the LightGBM constituent under 3 label policies."""
    history=training_mask(z,signal)
    tr=z.loc[history]
    g=p[p.date==signal][['date','ticker','entry','sector','cik']].copy()
    live=x.loc[g.index]
    scenarios={'known':tr.target}
    for case,extreme in [('low',-np.inf),('high',np.inf)]:
        scenarios[case]=tr.observed_return.fillna(extreme).groupby(tr.date).rank(pct=True)-.5
    orders={}
    for case,labels in scenarios.items():
        y=labels.dropna()
        reg=model('lgb',protocol['params'])
        reg.fit(x.loc[y.index],y.to_numpy('float32'))
        g[case]=pd.Series(reg.predict(live),index=live.index).rank(pct=True)
        orders[case]=choose(g,case).ticker.tolist()
    return g[['date','ticker','known','low','high']],dict(
        low_overlap=len(set(orders['low'])&set(orders['known'])),
        high_overlap=len(set(orders['high'])&set(orders['known'])),
        low_correlation=g.known.corr(g.low),high_correlation=g.known.corr(g.high))

def main():
    protocol=json.loads(PROTOCOL.read_text())
    p,z,m=build_panel(*prices())
    x=inputs(p)
    pd.testing.assert_frame_equal(z,pd.read_parquet(OUT/'labels.parquet'))
    summaries,scored,details=[],[],[]
    for year in PERIOD:
        day=p.loc[p.date.str.startswith(str(year-1)+'-12'),'date'].unique().item()
        scores,missing=sensitivity(z,p,x,day,protocol)
        cohorts=attrition(z,day)
        summary=dict(year=year,**missing,**{c['group']+'_'+f:c[f] for c in cohorts for f in ['records','missing','rate']})
        summaries.append(summary)
        scored.append(scores)
        g=p[p.date==day]
        detail=g[['date','entry','ticker','name','sector','cik','filing_date','accession','news_date']].join(factors(g))
        details.append(detail)
        print(year,summary,flush=True)
    pd.DataFrame(summaries).to_csv(OUT/'quality.csv',index=False)
    pd.concat(scored).to_csv(OUT/'missing_scenarios.csv',index=False)
    pd.concat(details).to_csv(OUT/'details.csv',index=False)
if __name__=='__main__':main()

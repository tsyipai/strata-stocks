"""Evaluate frozen annual predictions. No training or model selection."""
import json
import numpy as np
import pandas as pd
from lab.ledger import reconstruct
from lab.target_data import OUT,KEYS
from lab.targets import P,select,fit_mask,sources,PROTOCOL
from lab.walk import R,D,digest,training_mask
from lab.replay import stats
from lab.quality import attrition

OPTIONS={
 'blend':('Combined','Rolling model','Half the score comes from the chance of beating SPY. Optimistic return and smaller expected drawdown each count for a quarter.'),
 'frozen':('Fixed fit','Control','The same blend keeps its December 2020 model and calibration. It scores each new roster without retraining.'),
 'chance':('Beat SPY','Single forecast','Ranks stocks by their estimated probability of beating SPY over the next year.'),
 'upper':('Upside','Single forecast','Ranks stocks by the predicted 80th percentile of their one-year return. Higher values indicate more potential upside.'),
 'defense':('Lower risk','Single forecast','Favors the smallest predicted peak-to-trough losses over one year.')}
BENCH={'spy':'SPY','qqq':'QQQ','previous':'Earlier refit','leaders':'Prior top 10',
       'AAPL':'Apple','MSFT':'Microsoft','NVDA':'Nvidia'}
LO,HI=P['first_test'],P['last_test']

def coverage(z,cut):
    old=pd.read_parquet(R/'walk/labels.parquet')
    old_used=old[training_mask(old,cut)]
    new=z[fit_mask(z,cut)].copy()
    common=old_used.merge(new,on=KEYS,validate='1:1',suffixes=('_old',''))
    was=common.target.isna()
    got=was&common.total.notna()
    details=common.loc[got,KEYS+['entry','end','status_old','status','total','missing_sessions','loss']]
    details.to_csv(OUT/'recovered.csv',index=False)
    return dict(before=int(old_used.target.isna().sum()),after=int(new.total.isna().sum()),
                old_n=len(old_used),new_n=len(new),common=len(common),recovered=int(got.sum()),
                lost=int((~was&common.total.isna()).sum()),
                old_exit=attrition(old,cut),new_exit=attrition(new.assign(target=new.total),cut),
                with_full_path=int(new.loss.notna().sum()))

def scores(group):
    t=group.dropna(subset=['total','beat'])
    d=group.dropna(subset=['loss'])
    q=P['thresholds']['upside_quantile']
    def brier(p):return float(((t.beat-p)**2).mean())
    def pinball(p):
        e=t.total-p
        return float(np.maximum(q*e,(q-1)*e).mean())
    def rmse(p):return float(np.sqrt(((d.loss-p)**2).mean()))
    if len(t)==0 or len(d)==0:raise ValueError('No measured forecast outcomes')
    return dict(candidates=len(group),measured=len(t),paths=len(d),
        brier=brier(t.beat_prob),raw_brier=brier(t.raw_prob),prior_brier=brier(t.beat_base),
        pinball=pinball(t.upside),prior_pinball=pinball(t.upside_base),
        rmse=rmse(d.downside),prior_rmse=rmse(d.downside_base),
        realized_beats=float(t.beat.mean()),predicted_beats=float(t.beat_prob.mean()),
        below_upper=float((t.total<=t.upside).mean()),predicted_loss=float(d.downside.mean()),
        realized_loss=float(d.loss.mean()))


def assess(frame,z,fits):
    baseline=pd.DataFrame(fits)[['year','beat_base','upside_base','downside_base']]
    a=frame[frame.year<=HI].merge(z,on=KEYS+['entry'],validate='1:1').merge(baseline,on='year',validate='m:1')
    if len(a)!=(frame.year<=HI).sum():raise ValueError('Missing evaluation rows')
    test=a[a.year>=LO]
    report=[dict(period=str(year),**scores(g)) for year,g in a.groupby('year')]
    for label,g in [('2016–2020',a[a.year<LO]),('2021–2025',test)]:
        report.append(dict(period=label,**scores(g)))
    pd.DataFrame(report).to_csv(OUT/'validation.csv',index=False)
    a.to_csv(OUT/'forecasts.csv',index=False)
    bins=[]
    for rank,g in test.dropna(subset=['beat']).groupby(pd.qcut(test.beat_prob,5,labels=False)):
        bins.append(dict(quintile=int(rank)+1,n=len(g),estimated=g.beat_prob.mean(),observed=g.beat.mean()))
    pd.DataFrame(bins).to_csv(OUT/'calibration.csv',index=False)
    return report,bins

def portfolios(frame,control):
    rows=[]
    for key in OPTIONS:
        source=control if key=='frozen' else frame[frame.year>=LO]
        for year,g in source.groupby('year'):
            g=g.assign(safety=-g.downside)
            col={'chance':'beat_prob','upper':'upside','defense':'safety'}.get(key,'score')
            ranks=select(g,col)
            if col=='score' and not ranks.equals(g.selected_rank):raise ValueError('Changed decision')
            chosen=g.loc[ranks.notna()].copy()
            chosen['order']=ranks.dropna().astype(int)
            rows.append(chosen.assign(model=key,weight=1/P['size'],signal=chosen.date,trade=chosen.entry).sort_values('order'))
    return pd.concat(rows,ignore_index=True).drop(columns=['safety','selected_rank'])

def account(orders,z,quotes):
    market,marks,events=quotes
    for item in orders.itertuples():
        if pd.isna(market.at[item.entry,item.ticker]):
            raise ValueError('Untradeable economic mark for '+item.ticker)
    ledger,annual,nav=reconstruct(marks,orders,bps=P['trade_cost_bps'],settlements=events)
    ledger.to_csv(OUT/'ledger.csv',index=False)
    annual.to_csv(OUT/'accounts.csv',index=False)
    held=ledger[ledger.selected].copy()
    held['ret']=held.ending/held.invested-1
    picks=orders.merge(held[['year','model','ticker','ret','end','fee','status','missing_days']],
                       on=['year','model','ticker'],validate='1:1')
    picks=picks.merge(z[KEYS+['total','loss','spy']],on=KEYS,how='left',validate='m:1')
    valid=picks.total.notna()
    if not np.allclose(picks.loc[valid,'total'],picks.loc[valid,'ret']):raise ValueError('Payout mismatch')
    picks.to_csv(OUT/'picks.csv',index=False)
    ratios={k:{} for k in OPTIONS}
    for cost in [0,25,50]:
        _,_,changed=reconstruct(marks,orders,bps=cost,settlements=events)
        r=changed/nav
        for name in r:
            y=r[name].iloc[1:].groupby(r.index[1:].str[:4])
            if (y.max()-y.min()).max()>1.e-10:raise ValueError('Intra-year fee scaling changed')
            ratios[name][cost]=y.first().to_dict()

    ref=pd.read_csv(R/'walk/daily.csv',index_col='date').rename(columns={'previous':'legacy','annual':'previous'})
    if not ref.index.equals(nav.index):raise ValueError('Different benchmark calendar')
    nav=nav.join(ref[list(BENCH)])
    for t in ['SPY','QQQ','AAPL','MSFT','NVDA']:
        price=market.loc[nav.index,t]
        if not np.allclose(nav.get(t.lower(),nav.get(t)),1e4*price/price.iloc[0],atol=.01):
            raise ValueError('Benchmark discrepancy '+t)
    nav.to_csv(OUT/'daily.csv',index_label='date')
    complete=nav.loc[:f'{HI}-12-31']
    summary=pd.DataFrame({k:stats(complete[k]) for k in nav}).T
    summary.to_csv(OUT/'summary.csv',index_label='model')
    print(summary[['total','drawdown','ending']].round(4))
    print(picks.groupby(['model','status']).size())
    return nav,picks,ratios

def paper():
    from lab import target_paper as live
    if not (live.DEST/'manifest.json').exists():return {}
    status=live.check()
    state=live.manifest()
    obj=dict(sealed=state['sealed'],digest=state['sha256'],entry=state['entry'],signal=state['signal'])
    if status['status']=='recorded':
        record=live.decision(state)
        obj.update(recorded=record['recorded'],picks=record['picks'],recordHash=record['sha256'])
        latest=live.history(record)
        if latest:obj.update({k:latest[k] for k in ['asof','returns','values','events']})
    return obj

def publish(nav,picks,ratios,meta):
    models=[]
    for key,(name,group,description) in OPTIONS.items():
        holdings={}
        for year,g in picks[picks.model==key].groupby('year'):
            keep=['ticker','name','sector','score','issuer_id','security_id','signal','entry',
                  'classification_date','filing_date','news_date','beat_prob','upside','downside',
                  'loss','spy','ret','status']
            rows=json.loads(g[keep].to_json(orient='records'))
            for row in rows:
                row['factors']={f:row[f] for f in keep[4:] if f!='ret'}
            holdings[int(year)]=rows
        models.append(dict(id=key,name=name,group=group,description=description,curve=nav[key].tolist(),
                           ratios=ratios[key],picks=holdings))
    for key,name in BENCH.items():
        group='Stock' if key.isupper() else 'Benchmark'
        models.append(dict(id=key,name=name,group=group,curve=nav[key].tolist()))
    path=D.parent.parent/'web/targets.json'
    body=json.dumps(dict(dates=nav.index.tolist(),models=models,meta=meta),allow_nan=False,separators=(',',':'))
    path.write_text(body)

def main():
    manifest=json.loads((OUT/'manifest.json').read_text())
    fits=manifest['fits']
    if manifest['sources']!=sources() or manifest['protocol_sha256']!=digest(PROTOCOL):
        raise ValueError('Training inputs or rules changed')
    for name,expected in manifest['artifacts'].items():
        if digest(OUT/name)!=expected:raise ValueError('Changed evaluation inputs')
    for fold in fits:
        if fold['model_sha256']!=digest(OUT/f"model-{fold['year']}.joblib"):raise ValueError('Changed model')
    frame=pd.read_parquet(OUT/'rolling.parquet')
    control=pd.read_parquet(OUT/'fixed.parquet')
    z=pd.read_parquet(OUT/'outcomes.parquet')
    orders=portfolios(frame,control)
    checks=coverage(z,next(r for r in fits if r['year']==LO)['cutoff'])
    from lab.valuation import audited
    quotes,observed,extra=audited(frame)
    (OUT/'valuation_sources.json').write_text(json.dumps(extra,indent=2))
    quality,bins=assess(frame,observed,fits)
    print(checks,quality[-1])
    nav,picks,ratios=account(orders,observed,quotes)
    start=(pd.Timestamp(nav.index[-1])-pd.DateOffset(years=5)).date().isoformat()
    first=nav.loc[:start].index[-1]
    trailing=pd.DataFrame({k:stats(nav.loc[first:,k]) for k in nav}).T
    trailing.assign(start=first,end=nav.index[-1]).to_csv(OUT/'trailing.csv',index_label='model')
    picks[(picks.model=='blend')&(picks.year<=HI)].to_csv(OUT/'combined.csv',index=False)
    meta=dict(trailing=first,targets=True,test='2021–2025',fits=fits,coverage=checks,validation=quality,calibration=bins,paper=paper())
    publish(nav,picks,ratios,meta)

if __name__=='__main__':main()


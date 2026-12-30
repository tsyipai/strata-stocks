"""Read-only bridge from Strata to an isolated research run. Use Python -B."""
from pathlib import Path
from hashlib import sha256
import json, sys
import numpy as np
import pandas as pd
from lab import target_paper
from lab.targets import OUT, PROTOCOL, sources
from lab.walk import digest, D, R
from lab.ledger import _marks
from lab.valuation import audited

ROOT=Path(__file__).resolve().parent
SEAL='492028de37c7ed401199e13256672f23d140ee06853f924d8087b864e4c71564'
YEARS=range(2021,2026)

def need(ok,message):
    if not ok: raise ValueError(message)

def signature(files):
    return sha256(json.dumps(files,sort_keys=True).encode()).hexdigest()

def verify():
    paper=target_paper.manifest()
    need(paper['sha256']==SEAL,'Unexpected paper manifest')
    target_paper.check()
    report=json.loads((OUT/'manifest.json').read_text())
    need(report['sources']==sources() and report['protocol_sha256']==digest(PROTOCOL),'Source drift')
    for name,h in report['artifacts'].items():
        need(digest(OUT/name)==h,'Historical artifact drift '+name)
    files=[OUT/'manifest.json',OUT/'daily.csv',OUT/'combined.csv',OUT/'valuation_sources.json']
    for name,h in json.loads(files[-1].read_text()).items():
        f=D/'valuation'/name
        need(digest(f)==h,'Valuation input drift')
        files.append(f)
    scripts=[*ROOT.glob('*.py'),*ROOT.glob('*.cjs'),ROOT/'plan.json',D.parent/'valuation.py',D.parent/'ledger.py']
    hashes=lambda paths:signature({str(p.relative_to(ROOT.parent)):digest(p) for p in paths})
    return dict(seal=SEAL,dataset=hashes(files),code=hashes(scripts))

def ranks(v):
    return v.where(np.isfinite(v)).rank(pct=True).fillna(.5)

def enrich(rows,px,day,panel):
    g=rows.set_index('ticker').sort_index().copy()
    tail=px.loc[:day,g.index].tail(253)
    need(len(tail)==253 and tail.index[-1]==day and (tail>0).all().all(),'Invalid price window')
    ret=tail.pct_change(fill_method=None).iloc[1:]
    g['mom']=ranks(tail.iloc[-22]/tail.iloc[0]-1)
    g['volatility']=ret.tail(126).std()*np.sqrt(252)
    g['lowvol']=ranks(-g.volatility)
    g['months_up']=ranks((ret.add(1).groupby(np.arange(252)//21).prod()>1).sum())
    rev=tail.iloc[-1]/tail.iloc[-22]-1
    g['reversal']=(-rev).groupby(g.sector).rank(pct=True).fillna(.5)
    for src,key in [('f_roa','roa'),('v_book_float','book'),('f_sales_yoy','growth'),('n_tone','tone')]:
        g[key]=ranks(panel.loc[g.index,src])
    top=g.reset_index().sort_values(['score','ticker'],ascending=[False,True]).ticker.head(60)
    co=ret[top].corr()
    need(np.isfinite(co).all().all(),'Missing daily correlations')
    g['correlations']=[co[k].to_dict() if k in co else {} for k in g.index]
    spy=px.loc[:day,'SPY'].tail(200)
    return g.reset_index(),bool(spy.iloc[-1]>spy.mean()),bool(spy.pct_change().tail(63).std()*np.sqrt(252)>.25)

def tape_for(g,marks,entry,end,events,known):
    tape={}
    interval=marks.loc[entry:end,g.ticker]
    active=events[(events.effective>entry)&(events.effective<=end)]
    from lab.identity import identity
    # Resolve the successor at conversion time. Share classes can change,
    # and the successor need not belong to the initial index roster.
    successor_events=active.loc[active.action=='stock',['effective','successor']].copy()
    successor_events.columns=['date','ticker']
    mapping=identity(successor_events.reset_index(drop=True)) if len(successor_events) else successor_events
    security={(r.date,r.ticker):r.security_id for r in mapping.itertuples()}
    for item in g.itertuples():
        t=item.ticker
        v,status,_=_marks(interval[t],t)
        filled=v is not None
        path=v/v[0] if filled else np.ones(len(interval))
        successor=item.security_id
        fixed=0.
        for event in active[active.ticker==t].itertuples():
            need(filled and end<event.stop_before,'Ambiguous acquired holding')
            if event.action=='cash':
                successor=None
            else:
                successor=security[event.effective,event.successor]
                if getattr(event,'cash_component',0)>0:
                    fixed=event.cash_component*event.reference_adjusted/event.last_raw/v[0]
            status='cash settlement' if successor is None else 'shares of '+event.successor
        truth=known.at[t,'total']
        if pd.notna(truth):need(np.isclose(path[-1]-1,truth,rtol=1.e-7,atol=1.e-7),'Return disagreement '+t)
        tape[t]=dict(path=path.tolist(),security=item.security_id,successor=successor,filled=filled,
                     cashRatio=float(fixed),unresolved=bool(filled and pd.isna(truth) and 'write off' not in status),status=status)
    return tape

def training_data(state,panel=None,z=None):
    """Versioned local feature cache. No orders or model parameters."""
    from lab.targets import matrix
    from lab.target_data import data
    import tempfile,os
    cache=ROOT/'cache'/signature(state)
    manifest=cache/'checksums.json'
    if manifest.is_file():
        checks=json.loads(manifest.read_text())
        need(checks['state']==state,'Cached data drift')
        for key in ('x','z'):
            need(checks[key]==digest(cache/(key+'.parquet')),'Bad cached column file')
        return pd.read_parquet(cache/'x.parquet'),pd.read_parquet(cache/'z.parquet')
    if panel is None:panel,z,_,_=data()
    x=matrix(panel)
    need(x.index.equals(z.index) and panel[['ticker','date']].equals(z[['ticker','date']]),'Input ordering')
    need(verify()==state,'Drift while preparing data')
    cache.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache.parent) as tmp:
        folder=Path(tmp)/'tables'
        folder.mkdir()
        checks={'state':state}
        for name,frame in [('x',x),('z',z)]:
            path=folder/(name+'.parquet')
            frame.to_parquet(path)
            checks[name]=digest(path)
        (folder/'checksums.json').write_text(json.dumps(checks,sort_keys=True))
        os.rename(folder,cache)
    return x,z

def export():
    from lab.target_data import data
    before=verify()
    panel,z,_,_=data()
    training_data(before,panel,z)
    a=pd.read_parquet(OUT/'rolling.parquet')
    a=a[a.year.isin(YEARS)].copy()
    need(len(a)==2483 and a.year.nunique()==5,'Candidate drift')
    (market,marks,events),labels,_=audited(a)
    fits={r['year']:r for r in json.loads((OUT/'manifest.json').read_text())['fits']}
    daily=pd.read_csv(OUT/'daily.csv',index_col='date')
    result=[]
    for year in YEARS:
        group=a[a.year==year].copy()
        day=group.date.unique().item()
        entry=group.entry.unique().item()
        end=labels.loc[labels.date==day,'end'].unique().item()
        known=fits[year]['available']
        need(known<day<entry<end and market.index[market.index.get_loc(day)+1]==entry,'Chronology')
        for field in ('classification_date','filing_date','news_date'):
            need(group[field].dropna().le(day).all(),'Future information')
        past=panel[panel.date==day].set_index('ticker')
        need(set(group.ticker)==set(past.index),'Roster mismatch')
        g,trend,highvol=enrich(group,market,day,past)
        tape=tape_for(g,marks,entry,end,events,labels[labels.date==day].set_index('ticker'))
        rel=daily.loc[end]/daily.loc[entry]-1
        info=dict(year=year,signal=day,entry=entry,end=end,known=known,spy=rel.spy,qqq=rel.qqq,legacy=rel.previous)
        features=['ticker','issuer_id','security_id','sector','score','date','raw_prob','beat_prob','upside','downside',
                  'mom','volatility','lowvol','months_up','reversal','roa','book','growth','tone','correlations']
        rows=json.loads(g[features].to_json(orient='records',double_precision=15))
        basefit=dict(cutoff=day,known=known,through=fits[year]['through'],n=fits[year]['terminal_rows'],
                     calibration=fits[year]['calibration_years'],risk_rows=fits[year]['risk_rows'])
        result.append(dict(info=info,baseFit=basefit,signal=dict(year=year,rows=rows,trend=trend,highvol=highvol),
            tape=tape,sessions=daily.loc[entry:end].index.tolist(),baseline=daily.loc[entry:end,'blend'].tolist()))
    need(verify()==before,'Project changed during export')
    return dict(state=before,years=result)

if __name__=='__main__':
    handler={'verify':verify,'export':export}[sys.argv[1]]
    print(json.dumps(handler(),allow_nan=False,separators=(',',':')))

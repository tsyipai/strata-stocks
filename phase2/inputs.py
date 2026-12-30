"""Dated features and strictly separated, multi-horizon outcome clocks."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from lab.walk import D,digest
from lab.identity import identity
from lab.target_data import series
from lab.price_review import DISPUTED
from campaign.bridge import verify
from evidence.repairs import apply_fundamentals

HERE=Path(__file__).resolve().parent
LAST='2025-12-31'
K=['date','ticker']


def panel():
    a=pd.read_csv(D/'members.csv',usecols=K+['entry','start_date'])
    a=a[a.date.str[:7].between('2009-12','2025-11')].reset_index(drop=True)
    intervals=pd.read_csv(D/'intervals.csv',keep_default_na=False)
    roster=a.merge(intervals[['ticker','start_date','end_date']],on=['ticker','start_date'],validate='m:1',how='left')
    assert (roster.start_date<=roster.date).all() and ((roster.end_date=='')|(roster.date<roster.end_date)).all()
    a=identity(a).rename(columns={'issuer_id':'issuer','security_id':'security','historical_sector':'sector'})
    keep=K+['entry','issuer','security','sector','classification_date','start_date']
    fin=apply_fundamentals(pd.read_csv(D/'fundamentals.csv.gz'),'confirmed')
    news=pd.read_csv(D/'news.csv.gz')
    macro=pd.read_csv(D/'vintages.csv')
    a=a[keep].merge(fin,on=K,how='left',validate='1:1').merge(news,on=K,how='left',validate='1:1')
    a=a.merge(macro,on='date',how='left',validate='m:1')
    for col in ['filing_date','classification_date','news_date']:
        lag=(pd.to_datetime(a.date)-pd.to_datetime(a[col])).dt.days
        assert lag.dropna().ge(2).all(),col
    # Avoid attributing cluster mentions from before the security entered the sample.
    mask=a.news_date.isna()|(a.news_date<a.start_date)
    a.loc[mask,'n_tone']=np.nan
    for col in ['payroll','cpi','production','unemployment']:
        assert a[col+'_screen'].le(a.date).all()
    assert not a.duplicated(K).any()
    return a


def features(group,prices):
    assert len(prices)==253 and group.date.eq(prices.index[-1]).all()
    p=prices[group.ticker]
    p=p.loc[:,p.gt(0).all()]
    q=group.set_index('ticker').loc[p.columns].copy()
    r=p.pct_change(fill_method=None).iloc[1:]
    spy=prices.SPY
    m=spy.pct_change(fill_method=None).iloc[1:]
    for n in (5,21,63,126,252):
        q['ret'+str(n)]=p.iloc[-1]/p.iloc[-1-n]-1
    for n in (21,63,126):
        q['vol'+str(n)]=r.tail(n).std()*np.sqrt(252)
    for n in (50,100,200):
        q['ma'+str(n)]=p.iloc[-1]/p.tail(n).mean()-1
    q['cross']=p.tail(50).mean()/p.tail(200).mean()-1
    q['mom']=p.iloc[-22]/p.iloc[0]-1
    q['peak']=p.iloc[-1]/p.max()-1
    q['pull']=p.iloc[-1]/p.tail(63).max()-1
    q['breakout']=p.iloc[-1]/p.iloc[:-1].max()-1
    q['worst']=(p/p.cummax()-1).min()
    q['beta']=r.corrwith(m)*r.std()/m.std()
    q['downvol']=r.clip(upper=0).pow(2).mean()**.5*np.sqrt(252)
    q['positive']=r.gt(0).mean()
    q['rel63']=q.ret63-(spy.iat[-1]/spy.iat[-64]-1)
    q['indmom']=q.mom-q.groupby('sector').mom.transform('median')
    q['ind21']=q.ret21-q.groupby('sector').ret21.transform('median')
    fixed=['mom','ret5','ret21','ret63','ret126','ret252','vol21','vol63','vol126','ma50','ma100',
        'ma200','cross','peak','pull','worst','beta','downvol','positive','n_tone','indmom','ind21']
    fcols=[c for c in q if c.startswith(('f_','v_'))]
    ranks=q[fixed+fcols].replace([np.inf,-np.inf],np.nan).rank(pct=True).fillna(.5)
    q=q.join(ranks.add_prefix('x_'))
    for c in ('f_sales_yoy','f_roa','v_book_float','n_tone'):
        q['x_missing_'+c]=q[c].isna().astype(float)
    q['x_market']=spy.iat[-1]/spy.tail(200).mean()-1
    q['x_mvol']=m.tail(63).std()*np.sqrt(252)
    q['x_breadth']=float((q.ma200>0).mean())
    q['x_spy63']=spy.iat[-1]/spy.iat[-64]-1
    q['x_spydd']=spy.iat[-1]/spy.max()-1
    q['x_vix']=prices['^VIX'].ffill().iat[-1]/100
    q['x_spread']=(prices['^TNX'].ffill().iat[-1]-prices['^IRX'].ffill().iat[-1])/100
    for c in ['cpi','production','payroll','unemployment']:
        q['x_'+c]=q[c]
    assert np.isfinite(q.filter(regex='^x_').to_numpy()).all()
    return q.reset_index(names='ticker')


def labels(q,market,marks,deals,ends,idx):
    entry=q.entry.unique().item()
    for n in (1,3,6,12):
        suf=str(n)
        if idx+n>=len(ends):
            for c in ['ret','spy','end','known']:q['y_'+c+suf]=None
            continue
        end=ends[idx+n]
        start=market.loc[entry,q.ticker].to_numpy()
        tape=marks.loc[entry:end,q.ticker]
        final=tape.iloc[-1].to_numpy()
        missing=tape.isna().sum().to_numpy()
        ok=np.isfinite(start)&(start>0)&np.isfinite(final)
        known=np.array([end]*len(q),dtype=object)
        settled=np.zeros(len(q),dtype=bool)
        for j,t in enumerate(q.ticker):
            for e in deals.get(t,[]):
                if e.effective<=entry<e.stop_before or entry<e.effective<=end and end>=e.stop_before:ok[j]=False
                if entry<e.effective<=end<e.stop_before:
                    known[j]=max(end,e.filed)
                    settled[j]=True
            if any(entry<=d<=end for d in DISPUTED.get(t,())):ok[j]=False
        ok &= (settled|(missing<=2))&(known<=LAST)
        q['y_ret'+suf]=np.where(ok,final/start-1,np.nan)
        q['y_spy'+suf]=market.at[end,'SPY']/market.at[entry,'SPY']-1
        q['y_end'+suf]=end
        q['y_known'+suf]=np.where(ok,known,None)
    return q


def main():
    seal=verify()
    raw=panel()
    market,marks,events,_=series()
    market=market.loc[:LAST]
    marks=marks.loc[:LAST]
    deals={t:list(g.itertuples()) for t,g in events.groupby('ticker')}
    ends=sorted(raw.entry.unique())+[LAST]
    assert len(ends)==193
    parts=[]
    for i,(d,g) in enumerate(raw.groupby('date')):
        loc=market.index.get_loc(d)
        assert g.entry.eq(ends[i]).all() and ends[i]==market.index[loc+1] and market.index[loc+2][:7]!=d[:7]
        q=features(g,market.iloc[loc-252:loc+1])
        q=q[~q.issuer.str.startswith('UNKNOWN:')].copy()
        parts.append(labels(q,market,marks,deals,ends,i))
    a=pd.concat(parts,ignore_index=True)
    fit=a[a.date>='2010-12']
    assert len(fit)==88090 and fit.date.nunique()==180 and not a.duplicated(K).any()
    assert verify()==seal
    coverage=a.assign(rows=1).groupby('date')[['rows','f_sales_yoy','f_roa','v_book_float','n_tone',
              'y_ret1','y_ret3','y_ret6','y_ret12']].count()
    coverage.to_csv(HERE/'coverage.csv')
    tmp=HERE/'inputs.tmp'
    a.to_parquet(tmp,index=False,compression='zstd')
    tmp.replace(HERE/'inputs.parquet')
    print(a.shape,len(fit),a.filter(regex='^x_').shape,coverage.sum().to_dict())
    print('Data',digest(HERE/'inputs.parquet'))


if __name__=='__main__':main()


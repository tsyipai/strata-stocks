"""Monthly signal inputs, outcomes kept separately. No cash returns as predictors."""
from .common import np,pd,read,require

def data():
    tape=read('market/daily.csv').loc['1960':]
    ind=read('breadth/daily.csv')
    macro=read('context/observations.csv')
    require(tape.index.equals(ind.index) and ind.shape[1]==12,'Industry calendar')
    return tape,ind,macro

def features(tape,ind,macro):
    dates=tape.index
    end=pd.Series(dates,index=dates.to_period('M')).groupby(level=0).last()
    months=pd.period_range('1963-01','2025-12',freq='M',name='month')
    pos=dates.get_indexer(end.loc[months-1])
    require((pos>300).all(),'Calendar history')
    signals=dates[pos-1]
    f=pd.DataFrame({'signal':signals,'execution':dates[pos],'industryAsOf':dates[pos-22]},index=months)
    p=(1+tape.market).cumprod()
    sectors=(1+ind).cumprod()
    for n in [10,21,42,63,84,105,126,168,189,200,210,252]:
        f[f'ma{n}']=(p/p.rolling(n).mean()-1).loc[signals].values
        f[f'gain{n}']=p.pct_change(n,fill_method=None).loc[signals].values
        f[f'vol{n}']=(tape.market.rolling(n).std()*np.sqrt(252)).loc[signals].values
    f['dd']=(p/p.rolling(252).max()-1).loc[signals].values
    for n in [63,126,189,252]:
        # Industry proxies use an extra month of delay to allow for slower availability.
        sector_returns=sectors.pct_change(n,fill_method=None).shift(21).loc[signals]
        require(sector_returns.notna().all().all(),'Industry history')
        f['breadth'+str(n)]=sector_returns.gt(0).mean(axis=1).values
    f['pressure']=f.vol21/f.vol126
    f['slope']=f.ma200-f.ma200.shift(3)
    f['shock']=tape.market.rolling(63).min().loc[signals].values
    rates={'term':macro.DGS10-macro.DTB3,'credit':macro.DBAA-macro.DAAA,
           'vix':macro.VIX.loc['2003-10-01':]}
    for key,s in rates.items():
        r=s.dropna()
        right=pd.DataFrame({'asof':r.index,'value':r.values})
        left=pd.DataFrame({'cutoff':signals-pd.Timedelta(days=7)})
        lookup=pd.merge_asof(left,right,left_on='cutoff',right_on='asof',tolerance=pd.Timedelta(days=14))
        f[key]=lookup.value.values
        f[key+'AsOf']=lookup['asof'].values
    f['creditMove']=f.credit-f.credit.shift(3)
    return f

def outcomes(tape,f):
    # Only realized daily paths after execution. Exclude truncated horizons.
    end=pd.Series(tape.index,index=tape.index.to_period('M')).groupby(level=0).last()
    result=[]
    for month,at in f.execution.items():
        known=end.get(month+2,pd.NaT)
        if pd.isna(known):
            result.append((np.nan,pd.NaT,np.nan))
            continue
        path=(1+tape.loc[at:known,'market'].iloc[1:]).cumprod()
        result.append((float(path.min()<=.9),known,path.min()-1))
    return pd.DataFrame(result,index=f.index,columns=['event','known','minimum'])

def eligibility(y,cutoff,limit):
    return y.index[(y.known<cutoff)&y.event.notna()][-limit:]

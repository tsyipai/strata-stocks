"""Exploratory checks after the main test. These cannot change the selected trial."""
from .common import HERE,OUT,np,pd,require,read,put,digest
from .engine import simulate,stats
import json

def proxy(px):
    # Rebuild only the finalist and the two exploratory recovery rules from SPY.
    trading=px.index
    ends=pd.Series(trading,index=trading.to_period('M')).groupby(level=0).last()
    mo=pd.period_range('2009-01','2025-12',freq='M')
    pos=trading.get_indexer(ends.loc[mo-1])-1
    require(pos.min()>=126,'SPY history')
    r=px.pct_change(fill_method=None)
    vol=r.rolling(21).std()*np.sqrt(252)
    exit_signal=px.pct_change(21,fill_method=None)<=-.06
    regain=(px.pct_change(63,fill_method=None)>0)&(vol<r.rolling(126).std()*np.sqrt(252))
    off=False
    flags=[]
    for i in pos:
        if exit_signal.iloc[i]: off=True
        elif regain.iloc[i]: off=False
        flags.append(off)
    above=px>=px.rolling(252).mean()
    blended=.2*np.where(above,1.,.7)+.8*np.clip(.08/vol,.5,1.)
    return pd.DataFrame({139:np.where(flags,.2,1.),140:np.where(flags,.6,1.),
                         277:blended.iloc[pos].to_numpy()},index=mo).loc['2011':]

def save_proxy():
    f=HERE.parent/'lab/data/quotes.parquet'
    src=json.loads((HERE/'reference.json').read_text())['source']
    require(digest(f)==src['lab/data/quotes.parquet'],'Unexpected price source')
    px=pd.read_parquet(f,columns=['SPY']).SPY.dropna().loc[:'2025-12-31']
    put(HERE/'spy.csv',px.rename_axis('date').reset_index())

def run():
    weights=pd.read_csv(OUT/'weights.csv',index_col='month')
    weights.index=pd.PeriodIndex(weights.index,freq='M')
    weights.columns=weights.columns.astype(int)
    spy=read('spy.csv').SPY
    ref=read('reference.csv')
    market=read('market/daily.csv').loc['2011':]
    np.testing.assert_allclose(spy.pct_change(fill_method=None).loc[ref.index],ref.spy,rtol=0,atol=2e-12)
    current=weights.loc['2011':,[139,140,277]]
    scenarios={'original':current,'equalAverage':current*0.+current.mean(),
               'SPYsignal':proxy(spy),'oneMonthLate':weights.shift(1).loc['2011':,current.columns]}
    records=[]
    for key in ['market','spy','J']:
        tape=market if key=='market' else market.assign(market=ref[key])
        for description,x in scenarios.items():
            result=stats(simulate(tape,x),x.columns)
            result['sleeve']=key
            result['variant']=description
            result['changedMonths']=((current-x).abs()>1e-8).sum().values
            records.append(result)
    out=pd.concat(records,ignore_index=True)
    put(HERE/'diagnostics.csv',out)
    print(out[['sleeve','id','variant','cagr','drawdown','sharpe','changedMonths']].round(4).to_string(index=False))
if __name__=='__main__': run()

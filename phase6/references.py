"""Reduce existing verified Strata and SPY histories to a portable two-column tape."""
import json
from .common import HERE,read,require,digest,put,np,pd

def build():
    root=HERE.parent
    trial=root/'phase4/runs/trial-076.json'
    manifest=root/'phase4/runs/manifest.json'
    quotes=root/'lab/data/quotes.parquet'
    require(digest(trial)==json.loads(manifest.read_bytes())['files'][trial.name],'Changed trial 76')
    rec=json.loads(trial.read_bytes())['output']
    spy=pd.read_parquet(quotes,columns=['SPY']).SPY.dropna().loc['2010-12-31':'2025-12-31']
    nav=pd.Series(rec['nav'],index=spy.index)
    require(len(rec['reviews'])==180 and rec['summary']['unresolved']==0 and rec['summary']['unfilled']==0,'Unresolved original returns')
    for row in rec['reviews']:
        require(np.isclose(nav.at[row['entry']],row['opening'],rtol=1e-12) and
                np.isclose(nav.at[row['end']],row['closing'],rtol=1e-12),'Review boundary')
    x=pd.DataFrame({'spy':spy,'J':nav}).pct_change(fill_method=None).iloc[1:]
    require(pd.to_datetime(x.index).equals(read('market/daily.csv').loc['2011':].index),'Missing SPY or J session')
    for r in rec['annual']:
        require(abs((1+x.J[x.index.str[:4]==str(r['year'])]).prod()-1-r['net'])<1e-10,'Annual return')
    put(HERE/'reference.csv',x.rename_axis('date').reset_index())
    put(HERE/'reference.json',dict(source={str(p.relative_to(root)):digest(p) for p in [trial,manifest,quotes]},
          output=digest(HERE/'reference.csv'),rows=len(x),annual=rec['annual'],trial=76))
if __name__=='__main__': build()

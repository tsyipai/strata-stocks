"""Read-only follow-up on the same dated 15 years. No policy fitting."""
import numpy as np
import pandas as pd
from .plan import BASE,ROOT

def blocks():
    data=pd.read_csv(BASE/'annual.csv')
    t=pd.read_csv(BASE/'summary.csv').set_index('id')
    c=pd.read_csv(BASE/'controls.csv').set_index('control')
    rows=[]
    for key,q in data.groupby('id'):
        assert q.year.to_list()==list(range(2011,2026))
        for start,end in [(2011,2015),(2016,2020),(2021,2025),(2011,2025)]:
            a=q[q.year.between(start,end)]
            def annual(col):return np.prod(1+a[col])**(1/len(a))-1
            x=t.loc[key]
            if start==2021:
                assert abs((1+annual('net'))**5-1-x.recent)<1e-10
                assert abs((1+annual('control'))**5-1-c.loc[x.control,'recent'])<1e-10
            if len(a)==15:assert abs(x.cagr-annual('net'))<1e-10
            rows.append(dict(id=key,group=x.group,first=start,last=end,control=x.control,
                cagr=annual('net'),controlCagr=annual('control'),spy=annual('spy'),qqq=annual('qqq'),
                gap=annual('net')-annual('control'),winYears=(a.net>a.spy).sum(),stress=annual('stress')))
    by_year=pd.DataFrame(rows)
    assert len(by_year)==1000
    by_year.to_csv(BASE/'periods.csv',index=False)
    family=by_year.groupby(['group','first','last'],sort=False).agg(trials=('id','size'),
        beatControl=('gap',lambda x:sum(x>0)),medianGap=('gap','median'),medianCagr=('cagr','median'))
    family.to_csv(BASE/'group-comparison.csv')
    x=pd.read_parquet(ROOT/'phase2/inputs.parquet',columns=['date','n_tone','ticker','news_date'])
    x=x[(x.date>='2010-12')&x.date.str.slice(5,7).eq('12')]
    annual=x.groupby('date').agg(eligible=('ticker','size'),covered=('n_tone','count'),
                                  oldest=('news_date','min'),latest=('news_date','max'))
    annual['share']=annual.covered/annual.eligible
    assert len(annual)==15
    annual.to_csv(BASE/'news-coverage.csv')

if __name__=='__main__':blocks()

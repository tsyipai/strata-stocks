"""Post-hoc sensitivity of trial 17. Run python -B -m checks.sales_growth.
Reads only local archives, writes only to checks/.
"""
import gzip
import json
from datetime import date
from collections import defaultdict
import numpy as np
import pandas as pd
from checks.verify_campaign import DATA, ARCHIVE, ROOT, REGISTRY, check, close, verify_seal
from evidence.repairs import apply_fundamentals
from lab.fundamentals import FLOW
from lab.ledger import reconstruct
from lab.valuation import audited

HERE=ROOT/'checks'
E=ROOT/'evidence'
K=['date','ticker']
V='f_sales_yoy'


def select(frame):
    result=[]
    for year,g in frame.groupby('year'):
        issuers=set()
        sectors=defaultdict(int)
        for row in g.sort_values(['score','ticker'],ascending=[False,True]).itertuples():
            if row.issuer_id in issuers or row.issuer_id.startswith('UNKNOWN:') or sectors[row.sector]>=2:
                continue
            issuers.add(row.issuer_id)
            sectors[row.sector]+=1
            result.append(row.Index)
            if len(issuers)==12:break
    check(len(result)==60,'Incomplete portfolio')
    return frame.loc[result].reset_index(drop=True)


def inspect_facts(held):
    subs=pd.read_csv(DATA/'identity_events.csv.gz').set_index('classification_accession')
    histories={}
    need=set(held.cik)
    with gzip.open(DATA/'fund_accessions.jsonl.gz','rt') as f:
        for line in f:
            cik,_,rows=json.loads(line)
            if cik in need:histories[cik]=rows
    observations=[]
    for rec in held.itertuples():
        decision=date.fromisoformat(rec.date)
        elapsed=lambda day:(decision-date.fromisoformat(day)).days
        # Replay the compressed CompanyFacts USD records to the decision cutoff.
        known=defaultdict(dict)
        for filed,acc,_,facts in histories[rec.cik]:
            if elapsed(filed)<2:continue
            for end,n,code,priority,value in facts:
                known[end][n,code]=(value,acc,filed,priority)
        end=date.fromisoformat(rec.period_end)
        def window(q):
            target=round(q*365.25/4)
            dist=lambda d: abs((end-date.fromisoformat(d)).days-target)
            key=min(known,key=dist)
            return (known[key],key) if dist(key)<=17 else ({},None)
        def quarter(q):
            state,day=window(q)
            if (1,'sales') in state:
                return day,[state[1,'sales']]
            n=next(d for d in [4,3,2] if (d,'sales') in state)
            return day,[state[n,'sales'],window(q+1)[0][n-1,'sales']]
        cur,now=quarter(0)
        prior,then=quarter(4)
        measure=lambda values:values[0][0]-sum(v[0] for v in values[1:])
        current,previous=map(measure,[now,then])
        growth=current/previous-1
        check(np.isclose(growth,rec.f_sales_yoy,rtol=5.1e-8,atol=0.),'Ratio mismatch '+rec.ticker)
        fields=now+then
        records={acc:stamp for _,acc,stamp,_ in fields}
        records[rec.accession]=rec.filing_date
        clocks=[]
        for acc,stamp in records.items():
            row=subs.loc[acc]
            check(row.issuer_id==rec.issuer_id,'Issuer mismatch')
            clocks.append(max(row.accepted,row.filed,stamp))
        lag=min(map(elapsed,clocks))
        check(lag>=2,'Late sales operand')
        tags=sorted(set(FLOW['sales'][f[-1]] for f in fields))
        observations.append(dict(year=rec.year,ticker=rec.ticker,signal=rec.date,issuer_id=rec.issuer_id,
            latest_clock=max(clocks),lag_days=lag,period_end=cur,prior_end=prior,
            current_usd=current,prior_usd=previous,growth_fraction=growth,
            current_sources='|'.join(f[1] for f in now),prior_sources='|'.join(f[1] for f in then),
            tags='|'.join(tags),mixed_tags=len(tags)>1,derived_quarter=len(fields)>2))
    return pd.DataFrame(observations)

def main():
    verify_seal()
    trial=json.loads((REGISTRY/'trial-17.json').read_text())
    original=pd.concat([pd.DataFrame(f['picks']).assign(date=f['signal']) for f in trial['output']['folds']],ignore_index=True)
    candidates=pd.read_parquet(ARCHIVE/'rolling.parquet').query('2021<=year<=2025')
    (_,marks,events),_,_=audited(candidates)
    raw=pd.read_csv(DATA/'fundamentals.csv.gz')
    base=candidates[K+['year','entry','issuer_id','sector']].merge(raw,on=K,validate='1:1')
    check(len(base)==2483,'Roster changed')
    audit=pd.read_csv(E/'financial_review.csv')
    affected=original.merge(audit,on=K,validate='1:1')
    universe_review=base[K].merge(audit,on=K,validate='1:1')
    portfolio=[]
    summary=[]
    for version in ['original','corrected','confirmed']:
        a=base.copy() if version=='original' else apply_fundamentals(base,version)
        a['score']=a.groupby('date')[V].rank(pct=True).fillna(.5)
        held=select(a)
        if version=='original':
            reference=held.copy()
            pd.testing.assert_frame_equal(held[K],original[K])
            close(held.score,original.score)
            facts=inspect_facts(held)
            facts.to_csv(HERE/'sales_operands.csv',index=False)
        positions=held.merge(reference[K+[V,'score']],on=K,how='left',suffixes=('','_base'),indicator=True)
        matched=positions._merge=='both'
        original_rows=reference[K+[V,'score']].merge(a[K+[V,'score']],on=K,suffixes=('_base',''))
        different=lambda x,y:int((x.ne(y)&~(x.isna()&y.isna())).sum())
        summary.append(dict(version=version,universe=len(a),missing=int(a[V].isna().sum()),
            changed_values=different(a[V],base[V]),missing_selected=int(held[V].isna().sum()),
            original_values_changed=different(original_rows[V],original_rows[V+'_base']),
            original_scores_changed=different(original_rows.score,original_rows.score_base),
            ordered_picks_changed=int((reference.ticker!=held.ticker).sum()),replacements=int((~matched).sum())))
        portfolio.append(held.copy().assign(model=version,signal=held.date,weight=1/12))
    orders=pd.concat(portfolio,ignore_index=True)
    quotes=marks.loc[:trial['output']['folds'][-1]['end']]
    _,_,nav=reconstruct(quotes,orders,settlements=events)
    close(nav.original,trial['output']['nav'])
    for row in summary:
        row['net_return']=nav[row['version']].iloc[-1]/10000-1
    pd.DataFrame(summary).to_csv(HERE/'sales_sensitivity.csv',index=False)
    check((facts.current_sources==facts.prior_sources).all(),'Current and prior sales came from different accessions')
    check(not facts.derived_quarter.any() and not facts.mixed_tags.any(),'Concept or quarter requires review')
    print('Review overlaps',len(universe_review),'candidate rows,',len(affected),'selected')
    print(pd.DataFrame(summary).to_string(index=False))
    print('Reviewed selected',len(affected),'min/max lag',facts.lag_days.min(),facts.lag_days.max(),
        'mixed tags',facts.mixed_tags.sum(),'derived',facts.derived_quarter.sum())
    print(facts.loc[facts.derived_quarter|facts.mixed_tags,['year','ticker','current_usd','prior_usd','growth_fraction','tags']].to_string(index=False))
    print(facts.sort_values('growth_fraction',ascending=False).head(4)[['year','ticker','current_usd','prior_usd','growth_fraction']])
    print('Top five gross positions', original.nlargest(5,'gross')[['date','ticker','gross']])
    verify_seal()


if __name__=='__main__':
    main()

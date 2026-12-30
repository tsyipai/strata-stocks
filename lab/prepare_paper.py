"""Prepare non-price inputs only. Never generates picks or modifies the historical study."""
from pathlib import Path
import argparse,json
import pandas as pd
from lab.universe import D
from lab.fundamentals import screen,load_events,join_panel
from lab.vintages import snapshots,SERIES
from lab.forward_news import forward_news

OBSERVED='2026-12-27'
SIGNAL='2026-12-30'
ENTRY='2026-12-31'
PAPER=D.parent/'paper'

def roster():
    intervals=pd.read_csv(D/'intervals.csv',keep_default_na=False)
    members=intervals[(intervals.start_date<=OBSERVED)&((intervals.end_date=='')|(intervals.end_date>OBSERVED))]
    current=pd.read_csv(D/'current.csv',keep_default_na=False).set_index('Symbol')
    if sorted(members.ticker)!=sorted(current.index):raise ValueError('Inconsistent roster')
    members=members.rename(columns={'company':'name'}).assign(date=OBSERVED,entry=ENTRY)
    members['sector']=members.ticker.map(current['GICS Sector'])
    return members[['date','ticker','name','sector','entry','start_date']]

def prepare(target,archive,fed):
    target.mkdir(exist_ok=False,parents=True)
    m=roster()
    news=forward_news(m,archive)
    (target/'source.json').write_text(json.dumps(dict(observed=OBSERVED,news=news.attrs['archive']),indent=2))
    news.to_csv(target/'news.csv',index=False)
    obs,_=load_events(D/'fund_accessions.jsonl.gz')
    ids=pd.read_csv(D/'fund_ids.csv',keep_default_na=False)
    fin=join_panel(m.assign(date=SIGNAL),ids,screen(obs[obs.filing_date<='2026-12-25'].copy()))
    fin.assign(date=OBSERVED).to_csv(target/'financials.csv',index=False,float_format='%.8g')
    macro=snapshots(fed,pd.to_datetime([OBSERVED]))
    if macro[list(SERIES.values())].isna().any().any():raise ValueError('Missing economic data')
    macro.to_csv(target/'macro.csv',index=False)
    m.to_csv(target/'roster.csv',index=False)
    print(len(m),'securities,',fin.filing_date.count(),'with financials,',news.n_tone.count(),'with tone')
    print(macro.to_string(index=False))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for name in ('target','gdelt_cache','fed_cache'):parser.add_argument(name,type=Path)
    args=parser.parse_args()
    prepare(args.target,args.gdelt_cache,args.fed_cache)

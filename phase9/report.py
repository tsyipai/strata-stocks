"""Standalone report. Export only aggregate, retrospective statistics."""
import json
import pandas as pd
from .policies import HERE, FAMILIES


def build():
    out = HERE/'results'
    trials = pd.read_csv(HERE/'Trials.csv',index_col='id').fillna('')
    stats = pd.read_csv(out/'annual.csv').query('year>=2021')
    controls = pd.read_csv(out/'controls.csv',index_col='id')
    daily = pd.read_parquet(out/'daily.parquet').loc['2021':]
    yearly = (1+daily).groupby(daily.index.year).prod()-1
    evidence = pd.read_csv(out/'inference.csv').query('control=="SPY"').set_index('id')
    rows = trials.round(7).to_dict('index')
    for key,group in stats.groupby('id'):
        r = rows[key]
        r['yearly'] = yearly[key].round(7).tolist()
        r['empty'] = int(group.unfilled.sum())
        r['uncertain'] = int(group.unresolved.sum())
        r['fees'] = round(group.fees.mean()*10000,2)
        if key in evidence.index:
            r.update({k:round(evidence.at[key,k],6) for k in ['low','high','adjustedP']})
    data = dict(rows=rows,families=FAMILIES,benchmark=controls.round(7).to_dict('index'),
                spy=yearly.SPY.round(7).tolist())
    output=(HERE/'report.html.in').read_text().replace('/*DATA*/',json.dumps(data,separators=(',',':'),
        ensure_ascii=False,allow_nan=False).replace('<',r'\u003c'))
    (HERE/'Results.html').write_text(output)


if __name__=='__main__':
    build()

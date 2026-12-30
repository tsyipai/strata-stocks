"""Audit only. A second quote source never enters ETF selection or portfolio valuation."""
import gzip
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys

import pandas as pd
from frequency.market import Market
from phase3.defensive import observations, load, chain, HERE, SYMBOLS


def secondary(root):
    data=[]
    sources=[]
    for t in SYMBOLS:
        b=(root/(t+'-sa.json')).read_bytes()
        records=pd.DataFrame(json.loads(b)['data']).set_index('t').sort_index()
        sources.append(dict(ticker=t,url=f'https://stockanalysis.com/api/symbol/e/{t}/history?range=Max',
                            sha256=sha256(b).hexdigest()))
        block=records.loc['2021-12-27':'2025-12-31',['c','a']].rename(columns={'c':'close','a':'adjusted'})
        block['ticker']=t
        data.append(block.rename_axis('date').reset_index())
    csv=pd.concat(data).to_csv(index=False).encode()
    meta=dict(sources=sources,capturedUTC='2026-12-28',sha256_csv=sha256(csv).hexdigest())
    if (HERE/'comparison.json').exists():
        assert meta==json.loads((HERE/'comparison.json').read_text())
        assert csv==gzip.decompress((HERE/'comparison.csv.gz').read_bytes())
    else:
        (HERE/'comparison.csv.gz').write_bytes(gzip.compress(csv,mtime=0))
        (HERE/'comparison.json').write_text(json.dumps(meta,indent=2)+'\n')


def audit():
    m=Market()
    a=load()
    cal=m.calendar[(m.calendar>='2010-01-01') & (m.calendar<='2025-12-31')]
    assert a.index.equals(cal)
    csv=gzip.decompress((HERE/'comparison.csv.gz').read_bytes())
    assert json.loads((HERE/'comparison.json').read_text())['sha256_csv']==sha256(csv).hexdigest()
    ref=pd.read_csv(BytesIO(csv))
    obs=observations()
    # Reconstruct returns a second way, checking split units and ex-dividend events.
    totals=[]
    for t in SYMBOLS:
        daily=a[t].pct_change(fill_method=None).iloc[1:]
        raw=obs[obs.ticker==t].set_index('date')
        assert raw.index.equals(cal)
        ref_adj=raw.adjusted.pct_change(fill_method=None).iloc[1:]
        gap=(daily-ref_adj).abs().max()
        assert gap<=3e-6
        # A dollar dividend reinvested at the ex-day close. This sensitivity
        # generally differs slightly from the provider's prior-close convention.
        alternative=(raw.close+raw.distribution)/raw.close.shift()-1
        sensitivity=(1+alternative.iloc[1:]).prod()/(1+daily).prod()-1
        assert abs(sensitivity)<.0001
        if t in ('GLD','TLT'):
            prev=m.px.loc[cal,t].pct_change(fill_method=None).iloc[1:]
            assert prev.notna().all() and (prev-daily).abs().max()<.000003
        second=ref[ref.ticker==t].set_index('date')
        assert second.index.equals(cal[cal>='2021-12-27']) and second[['adjusted','close']].gt(0).all().all()
        common=raw.loc[second.index]
        assert (common.close-second.close).abs().max()<=.0051
        peer=second.adjusted.pct_change(fill_method=None).iloc[1:]
        primary=daily.loc[peer.index]
        err=(primary-peer).abs()*10000
        cumulative=((1+peer).prod()/(1+primary).prod()-1)*10000
        assert err.max()<2.5 and abs(cumulative)<2.5
        totals.append(dict(symbol=t,sessions=len(cal),distributions=(raw.distribution>0).sum(),
                           maxYahooGapBps=gap*10000,exDayReinvestmentGapBps=sensitivity*10000,
                           comparisonDates=len(common),maxComparisonGapBps=err.max(),
                           worstComparisonDate=err.idxmax(),comparisonCompoundGapBps=cumulative))
    # Prefix invariance at each calendar year end, including BIL's reverse split.
    for y in range(2010,2026):
        sub=obs[obs.date<=str(y)+'-12-31']
        def wide(k):
            return sub.pivot(index='date',columns='ticker',values=k).loc[:,list(SYMBOLS)].rename_axis(columns=None)
        early=chain(wide('close'),wide('distribution'))
        pd.testing.assert_frame_equal(early,a.loc[early.index],check_exact=True)
    return pd.DataFrame(totals)


if __name__=='__main__':
    if len(sys.argv)>1:
        secondary(Path(sys.argv[1]))
    report=audit()
    print(report.round(6).to_string(index=False))
    path=HERE/'checks.csv'
    if path.is_file():
        pd.testing.assert_frame_equal(report,pd.read_csv(path),rtol=1e-8,atol=1e-8)
    elif len(sys.argv)>1:
        report.to_csv(path,index=False)


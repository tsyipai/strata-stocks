"""Regenerate trailing correlations for the revised top sixty using signal-day prices."""
import json
import sys
import pandas as pd
from lab.target_data import series

if __name__=='__main__':
    px=series()[0]
    result={}
    for panel in json.loads(sys.argv[1]):
        columns=panel['tickers']
        assert len(set(columns))==60 and panel['day']<'2025-01'
        p=px.loc[:panel['day'],columns].tail(253)
        assert (p>0).all().all() and p.index[-1]==panel['day']
        corr=p.pct_change(fill_method=None).iloc[1:].corr()
        result[panel['day']]=json.loads(corr.to_json(double_precision=15))
    print(json.dumps(result,allow_nan=False))

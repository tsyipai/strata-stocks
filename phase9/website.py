"""Build an allowlisted public research view from the private workspace, read-only."""
import json
from datetime import date
from pathlib import Path
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT.parent / "strata-stocks" / "dashboard"


def status(desk):
    if desk["mandates"] != [
        "467264f6f92cd958eb6dc95dbd4e5ea6ecb56708064d140d3d945f552165e511",
        "b8114c8bf7406de9f4ee845e2e1c45eacbba8ed44049cab2eef75792a3310124",
    ] or [a['id'] for a in desk['accounts']] != list('ABCDEFGHIJ'):
        raise ValueError("Mandate mismatch")
    due = date.fromisoformat(desk['due'])
    out = []
    for a in desk['accounts']:
        if a["verified"] is not True or len(a['holdings']) > 20:
            raise ValueError("Unverified account")
        history = a["history"]
        dates = [date.fromisoformat(h['date']) for h in history]
        if dates != sorted(set(dates)) or any(d > due for d in dates):
            raise ValueError("Invalid mark dates")
        value = float(history[-1]['value']) if history else None
        if value is not None and (not np.isfinite(value) or value < 0):
            raise ValueError("Invalid portfolio mark")
        if a['status'] not in {'complete','live','selected','missed','pending'}:
            raise ValueError("Unrecognized paper state")
        if bool(history) != (a['status'] in {'live','complete'}):
            raise ValueError("Contradictory mark and status")
        out.append([dates[-1].isoformat() if dates else None,
                    round(value/10000-1, 7) if history else None,a["status"]])
    return {"through": due.isoformat(), "accounts": out}


def controls():
    d = pd.read_parquet(ROOT/'phase8/results/J.parquet', columns=['date','Full','139S']).set_index('date')
    d = d.rename(columns={'Full':'J'})
    for filename, col in [('reference','spy'), ('daily','rf')]:
        s = pd.read_csv(ROOT/f'phase8/data/{filename}.csv',parse_dates=['date']).set_index('date')[col]
        d[col.upper()] = s.loc[d.index]
    if len(d)!=3772 or d.isna().any().any() or not d.index.is_unique:
        raise ValueError("Reference data incomplete")
    return d


def series():
    d = controls()
    data = {}
    for n in [1,3,5,10,15]:
        r = d[d.index.year > 2025-n][['139S','J','SPY']]
        nav = (1+r).cumprod()
        loss = nav/nav.cummax().clip(lower=1)-1
        def months(t):
            return t.groupby(t.index.to_period('M')).last().round(7).values.tolist()
        data[n] = dict(growth=months(nav),loss=months(loss),
                       cagr=(nav.iloc[-1]**(1/n)-1).tolist(),drawdown=loss.min().tolist())
    return data


def verified():
    from lab.target_paper import check
    from desk.publish import snapshot
    check()
    return status(snapshot())


def save():
    DEST.mkdir(exist_ok=True)
    out = dict(paper=verified(), periods=series())
    (DEST/'data.js').write_text("const DATA="+json.dumps(out,allow_nan=False,separators=(',',':'))+";\n")


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--paper',action='store_true')
    if parser.parse_args().paper:
        print(json.dumps(verified(),separators=(',',':'),allow_nan=False))
    else:
        save()

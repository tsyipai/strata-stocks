"""Frozen 2027 paper account. No broker connection. Times are New York time."""
import argparse,hashlib,json
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from lab.learn import ALGORITHMS,inputs,score
import numpy as np
import pandas as pd
import joblib
from lab.features import D,assemble_features,enrich,guard
from lab.replay import choose,holding_path
from lab.prepare_paper import PAPER,OBSERVED,SIGNAL,ENTRY
from lab.collect import MACRO,fetch
from lab.quotes import history
from lab.vintages import SERIES
from strategy import trade_cost,SIZE

NY=ZoneInfo('America/New_York')
MODEL=PAPER/'model.joblib'
LOCK=PAPER/'2027.json'
INPUT=PAPER/'inputs'
DIGEST='b0939015c384f794fc3d2bea16aa62cb6b6e0496a49e4c86b0ddd1415d286ee4'

def hash_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def window(now):
    if now.tzinfo is None:raise ValueError('Time zone required')
    if not datetime(2026,12,30,16,15,tzinfo=NY)<=now<datetime(2026,12,31,9,30,tzinfo=NY):
        raise ValueError('Recording is open only Dec 30, 2026 16:15 to Dec 31 09:30 New York time.')

def frozen_predictions(frame):
    if frame.date.nunique()!=1 or frame.ticker.duplicated().any():raise ValueError('Need one observation per ticker')
    if hash_file(MODEL)!=DIGEST:raise ValueError('Frozen model changed')
    bundle=joblib.load(MODEL)
    info=bundle['info']
    guard(frame)
    matrix=inputs(frame)[info['features']]
    if not np.isfinite(matrix.to_numpy()).all():raise ValueError('Invalid model input')
    pred=pd.DataFrame({k:bundle['models'][k].predict(matrix) for k in ALGORITHMS},index=frame.index)
    if pred.isna().any().any():raise ValueError('Prediction failed')
    return frame.join(score(pred,frame.date,info['weights']))

def panel_for(date,px,prospective=False):
    """Reconstruct one decision and its trailing two months. No return labels."""
    if px.index[-1]!=date or not px.index.is_monotonic_increasing or not px.index.is_unique:
        raise ValueError('Expected prices through the exact decision date')
    m=pd.read_csv(D/'members.csv')
    months=sorted(m[m.date<date].date.unique())[-2:]
    if len(months)!=2:raise ValueError('Need preceding observations')
    prior=m[m.date.isin(months)]
    def source(basename,forward_name):
        original=pd.read_csv(D/basename)
        if not prospective:return original[original.date.isin(months+[date])]
        new=pd.read_csv(INPUT/forward_name)
        if set(new.date)!={OBSERVED} or date!=SIGNAL:raise ValueError('Snapshot date mismatch')
        return pd.concat([original[original.date.isin(months)],new.assign(date=date)],ignore_index=True)
    if prospective:
        today=pd.read_csv(INPUT/'roster.csv').assign(date=date)
        old=assemble_features(pd.read_parquet(D/'quotes.parquet'),prior)
        market=pd.concat([old,assemble_features(px,today)],ignore_index=True)
    else:
        market=assemble_features(px,m[m.date.isin(months+[date])])
    fin=source('fundamentals.csv.gz','financials.csv')
    news=source('news.csv.gz','news.csv')
    macro=source('vintages.csv','macro.csv').rename(columns={s:'m_'+s for s in SERIES.values()})
    enriched=enrich(market,fin,news,macro)
    group=enriched[enriched.date==date].reset_index(drop=True)
    if len(group)<450 or group.filter(regex='^m_').isna().any().any():
        raise ValueError('Incomplete market snapshot')
    return group

def refreshed(root,names,through):
    # Each run gets a new cache. No stale file from a previous session can hide a missing quote.
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    run=root/stamp
    directory=run/'yahoo'
    directory.mkdir(parents=True,exist_ok=False)
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(lambda t:fetch('yahoo',t,directory,span='2y'),names))
    quotes=history(run)
    if 'SPY' not in quotes:raise ValueError('SPY calendar missing')
    days=quotes['SPY'].loc[:through].index
    px=pd.DataFrame(quotes).reindex(index=days,columns=names)
    px.to_parquet(run/'close.parquet')
    return px,run

def write_lock(path,record):
    # Single exclusive creation. No overwrites, retrospective fills or automatic retries.
    text=json.dumps(record,indent=2,allow_nan=False)
    with path.open('x') as out:out.write(text)

def record(root):
    if (D.parent/'results/targets/paper/manifest.json').exists():
        raise FileExistsError('2027 reserved for the sealed forecast experiment')
    if LOCK.exists():raise FileExistsError('The 2027 picks are already recorded')
    window(datetime.now(NY))
    names=pd.read_csv(INPUT/'roster.csv').ticker.tolist()
    px,run=refreshed(root,names+MACRO,SIGNAL)
    if list(px.index[-4:])!=['2026-12-24','2026-12-28','2026-12-29',SIGNAL]:
        raise ValueError('Check for stale or missing trading sessions')
    panel=panel_for(SIGNAL,px,prospective=True)
    ranked=frozen_predictions(panel)
    ranked.to_parquet(run/'ranked.parquet',index=False)
    picks=choose(ranked,'ensemble')
    if len(picks)!=SIZE:raise ValueError('Insufficient candidates')
    recorded=datetime.now(timezone.utc)
    window(recorded)
    entry=dict(year=2027,recorded=recorded.isoformat(),signal=SIGNAL,entry=ENTRY,model=DIGEST,
        snapshot=OBSERVED,usable=len(ranked),files={f.name:hash_file(f) for f in
        [*INPUT.glob('*'),run/'close.parquet',run/'ranked.parquet']},
        picks=picks[['ticker','sector','ensemble']].assign(weight=1/SIZE).to_dict('records'))
    write_lock(LOCK,entry)
    print(LOCK,run,picks.ticker.tolist())

def marks(px,entry,names):
    if not names or len(names)>20 or len(names)!=len(set(names)):raise ValueError('Invalid portfolio')
    data=px.loc[entry:]
    if data.empty or data.index[0]!=entry:raise ValueError('No entry close')
    if data[['SPY','QQQ']].isna().any().any():raise ValueError('Incomplete benchmark history')
    # A feed failure is not sufficient evidence of an economic loss or delisting.
    if data[names].isna().all().any():raise ValueError('Missing entire holding history. Reconcile with a dated archive.')
    path,events=holding_path(data,names)
    unfilled={t for t in names if pd.isna(data.at[entry,t])}
    bench=data[['SPY','QQQ']]/data[['SPY','QQQ']].iloc[0]
    nav=path.mean(axis=1)*trade_cost({},names,unfilled=unfilled)
    return bench.assign(paper=nav)*10000,events

def mark(root):
    entry=json.loads(LOCK.read_text())
    window(datetime.fromisoformat(entry['recorded']))
    if entry['entry']!=ENTRY or entry['model']!=DIGEST:raise ValueError('Invalid paper record')
    names=[p['ticker'] for p in entry['picks']]
    now=datetime.now(NY)
    day=pd.Timestamp(now.date())-pd.Timedelta(days=int((now.hour,now.minute)<(16,15)))
    through=min(day.date().isoformat(),'2027-12-31')
    if through<ENTRY:raise ValueError('Entry close still pending')
    px,run=refreshed(root,names+['SPY','QQQ'],through)
    result,events=marks(px,ENTRY,names)
    result.to_csv(run/'paper.csv',index_label='date')
    (run/'exceptions.json').write_text(json.dumps(events,indent=2))
    print(run,result.tail(1),events)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['check','record','mark'])
    parser.add_argument('--cache',type=Path,default=Path('../paper-snapshots'))
    args=parser.parse_args()
    if args.action=='check':
        if hash_file(MODEL)!=DIGEST:raise ValueError('Frozen model changed')
        if LOCK.exists():print(LOCK.read_text())
        elif (D.parent/'results/targets/paper/manifest.json').exists():
            print('Old model verified. 2027 reserved for the sealed forecast experiment.')
        else:print('2027 pending. Frozen model verified. Record after Dec 30, 2026 16:15 and before Dec 31 09:30 ET.')
    elif args.action=='record':record(args.cache)
    else:mark(args.cache)
if __name__=='__main__':main()

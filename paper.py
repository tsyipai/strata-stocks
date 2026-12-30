"""Record the next annual paper basket after the signal close, before the entry close."""
from datetime import datetime, timezone
import json
import numpy as np
import pandas as pd

from prices import DATA
from strategy import SIGNALS, load, orders, snapshot


def plan(px, roster, weights, year):
    upcoming = year-1
    sessions = pd.bdate_range(f'{upcoming}-12-01', f'{upcoming}-12-31')
    christmas = pd.Timestamp(upcoming,12,25)
    holiday = christmas + pd.Timedelta(days={5:-1,6:1}.get(christmas.weekday(),0))
    sessions = sessions.drop(holiday)
    signal, trade = sessions[-2:]
    if px.index[-1] != signal:
        raise ValueError(f'Need prices through {signal.date()} exactly. Last available {px.index[-1].date()}.')
    if not px.index[px.index>=sessions[0]].equals(sessions[:-1]):
        raise ValueError('Check the December market calendar for unscheduled closures')
    s = snapshot(px,roster,year,planned_trade=trade)
    beta = np.array([weights[k] for k in SIGNALS])
    picks, leaders, score = orders(s, beta)
    return dict(year=year,signal=str(signal.date()),trade=str(trade.date()),
                picks=picks,leaders=leaders,weight=1/len(picks),
                scores={k:float(100*(score[k]+.5)) for k in picks})


def main():
    px, dow = load()
    proposed = pd.read_csv(DATA/'next_roster.csv')
    year = int(dow.year.max()+2)
    if year == 2027 and (DATA.parent/'lab/results/targets/paper/manifest.json').exists():
        raise FileExistsError('2027 reserved for the sealed forecast experiment')
    if len(proposed) != 30 or not proposed.year.eq(year-1).all():
        raise ValueError(f'Review next_roster.csv for December {year-1}')
    weights = json.loads((DATA/'frozen.json').read_text())['weights']
    decision = plan(px,proposed,weights,year)
    decision['created'] = datetime.now(timezone.utc).isoformat()
    decision['universe'] = proposed.to_dict('records')
    path = DATA/f'paper-{year}.json'
    with path.open('x') as out:
        json.dump(decision,out,indent=2)
    print(path,decision['picks'])


if __name__=='__main__':
    main()

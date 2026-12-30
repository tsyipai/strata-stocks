"""Build monthly point-in-time membership from dated index snapshots."""
import pandas as pd
from pathlib import Path
D = Path(__file__).resolve().parent/'data'

def make_members():
    intervals = pd.read_csv(D/'intervals.csv',keep_default_na=False)
    changes = pd.read_csv(D/'history.csv',keep_default_na=False).set_index('date')
    current = pd.read_csv(D/'current.csv',keep_default_na=False).set_index('Symbol')
    dates = pd.read_csv(D.parent.parent/'data/adjusted.csv.gz',usecols=['date']).date
    groups = dates.groupby(dates.str.slice(0,7))
    rows=[]
    for month,g in groups:
        if month<'2009-12' or month>=dates.iloc[-1][:7]:continue
        day=g.iloc[-2]
        active=intervals[(intervals.start_date<=day)&((intervals.end_date=='')|(intervals.end_date>day))].copy()
        assert sorted(changes.loc[:day].iloc[-1].tickers.split(','))==sorted(active.ticker)
        active['date']=day
        active['entry']=g.iloc[-1]
        active['name']=active.company
        active['sector']=active.ticker.map(current['GICS Sector']).fillna('Unclassified')
        rows.append(active[['date','ticker','name','sector','entry','start_date']])
    members=pd.concat(rows,ignore_index=True)
    members.to_csv(D/'members.csv',index=False)
    print(len(members),members.ticker.nunique(),members.date.nunique())
if __name__=='__main__':make_members()

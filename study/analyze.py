"""Post-campaign summaries. No fitting and no input to a selection rule."""
import csv
import json
import math
from pathlib import Path
from statistics import mean, stdev
from subprocess import run

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RUN = ROOT/'campaign/runs/research-01'


def write(name, rows):
    with (HERE/name).open('w', newline='') as f:
        out = csv.DictWriter(f, fieldnames=list(rows[0]))
        out.writeheader()
        out.writerows(rows)


def compound(folds, key, omit=None):
    return math.prod(1 + f[key] for f in folds if f['year'] != omit) - 1


def references():
    with (ROOT/'lab/results/targets/daily.csv').open() as f:
        days = [r for r in csv.DictReader(f) if r['date'] <= '2025-12-31']
    assert days[0]['date']=='2020-12-31' and days[-1]['date']=='2025-12-31'
    out = []
    for k in days[0]:
        if k == 'date':
            continue
        values = [float(r[k]) for r in days]
        returns = [b/a-1 for a,b in zip(values, values[1:])]
        high = values[0]
        drawdown = 0.
        for v in values:
            high = max(v,high)
            drawdown = min(drawdown,v/high-1)
        out.append(dict(name=k,total=values[-1]/values[0]-1,closing=values[-1],
                        drawdown=drawdown,volatility=stdev(returns)*math.sqrt(252),
                        sharpe=mean(returns)*math.sqrt(252)/stdev(returns)))
    write('references.csv',out)
    return {r['name']:r for r in out}


def analyze():
    read = lambda p: json.loads((RUN/p).read_text())
    family = read('family.json')
    duplicate = read('duplicates.json')
    assert len(family)==50 and duplicate['distinctPaths']==50 and not duplicate['matches']
    run(['node',str(HERE/'sensitivity.cjs')],check=True)
    concentration = json.loads((HERE/'concentration.json').read_text())['outcomes']
    rows, years, stocks, stability = [], [], [], []
    ref = references()
    spy = ref['spy']
    for i, (s, impact) in enumerate(zip(family, concentration, strict=True),1):
        rec = read(f'trial-{i:02}.json')
        t, o = rec['trial'], rec['output']
        assert i==t['id']==s['id']==impact['id']
        f, sens = o['folds'],o['sensitivity']
        assert all(s[k]==v for k,v in rec['summary'].items())
        assert abs(compound(f,'net')-s['total'])<1e-9
        assert abs(compound(f,'spy')-spy['total'])<1e-8
        common = dict(id=i,rule=t['spec']['rule'],control=t['control'])
        diffs = []
        for j,y in enumerate(f):
            year = y['year']
            a,b = (compound(f,k,year) for k in ['net','spy'])
            diffs.append(a-b)
            stability.append(dict(**common,omitted=year,trial=a,spy=b,difference=a-b))
            info = dict(**common,year=year)
            fit = y.get('fit',{})
            years.append(dict(**info,signal=y['signal'],entry=y['entry'],end=y['end'],
                known=y['known'],training=y['training'],samples=fit.get('n'),
                net=y['net'],stress=y['stress'],spy=y['spy'],qqq=y['qqq'],legacy=y['legacy'],
                momentum=y['simple'],control_return=y['control'],closing=y['closing'],
                turnover=y['turnover'],fees=y['fees'],unresolved=y['unresolved'],
                unresolved_weight=y['exposure'],overlap_with_blend=impact['overlap'][j]))
            for p in y['picks']:
                stocks.append(dict(**info,**{k:p.get(k) for k in (
                    'ticker','issuer','security','sector','weight','score','gross','status','unresolved')}))
        ctrlwins=sum(d>0 for d in s['paired'])
        criteria = {
            '50bps':sens['stress']>spy['total'], 'spy_wins':s['wins']>=4, 'control_wins':ctrlwins>=3,
            'sharpe':o['sharpe']>spy['sharpe'], 'omit_year':min(diffs)>0,
            'resolved':s['missing']==0, 'random':s['total']>=o['randomQuantiles'][2]}
        failed = [k for k,v in criteria.items() if not v]
        largest=impact['largest']
        rows.append(dict(**common,total=s['total'],annualized=(1+s['total'])**.2-1,
            closing=o['nav'][-1],drawdown=o['drawdown'],volatility=o['volatility'],sharpe=o['sharpe'],
            vs_spy=s['excess'],vs_qqq=s['total']-ref['qqq']['total'],wins=s['wins'],control_wins=ctrlwins,
            stress=sens['stress'],min_omit_gap=min(diffs),largest=largest['ticker'],largest_year=largest['year'],
            replace_once=impact['substituteOnce'],replace_each_year=impact['substituteAnnual'],
            missing=s['missing'],write_down=sens['downside'],mark_up=sens['upside'],group=o['randomGroup'],
            random_n=o['randomN'],random_beating_or_tying=o['randomAtLeast'],random_p95=o['randomQuantiles'][2],
            random_tail=s['randomTail'],p=s['p'],holm=s['holm'],p_control=s['controlP'],
            holm_control=s['controlHolm'],flag=not failed,failed_checks=' '.join(failed)))
    for name,table in [('results',rows),('annual',years),('holdings',stocks),('omit_year',stability)]:
        write(name+'.csv', table)
    print(len(rows),'trials,',len(years),'annual portfolios,',len(stocks),'positions')
    print('Beat SPY',sum(r['vs_spy']>0 for r in rows),'QQQ',sum(r['vs_qqq']>0 for r in rows),
          'SPY at 50bps',sum(r['stress']>spy['total'] for r in rows))
    print('Flagged',[r['id'] for r in rows if r['flag']])
    print('SPY after annual substitution',[r['id'] for r in rows if r['replace_each_year']>spy['total']])


if __name__=='__main__':
    analyze()

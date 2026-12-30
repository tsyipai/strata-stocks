"""Tabulate paired result changes across the same five annual decisions."""
from evidence.repairs import pd, np, save, HERE, D, R, ROOT, digest, require
import json


def report(history):
    summaries,annual,picks=[],[],[]
    for policy,results in history.items():
        for rule,details in results.items():
            other=history['original'][rule]
            years=details['years']
            overlap=0
            for f,prior in zip(years,other['years'],strict=True):
                original={p['ticker'] for p in prior['picks']}
                current={p['ticker'] for p in f['picks']}
                require(len(current)==len(original)==12,'Invalid comparison size')
                overlap+=len(original&current)
                annual.append(dict(policy=policy,rule=rule,year=f['year'],net=f['net'],spy=f['spy'],
                    versus_original=f['net']-prior['net'],fees=f['fees'],unresolved=f['unresolved'],
                    retained=len(current&original),added=' '.join(sorted(current-original)),
                    removed=' '.join(sorted(original-current))))
                for order,p in enumerate(f['picks'],1):
                    picks.append(dict(policy=policy,rule=rule,year=f['year'],order=order,**p))
            spy=np.prod([1+f['spy'] for f in years])-1
            summaries.append(dict(policy=policy,rule=rule,net=details['total'],
                annualized=(1+details['total'])**.2-1,spy=spy,
                versus_spy=details['total']-spy,versus_original=details['total']-other['total'],
                ending_usd=details['nav'][-1],max_drawdown=details['drawdown'],
                retained=overlap,replaced=60-overlap,unresolved=sum(f['unresolved'] for f in years),
                net_zero_unresolved=details['unresolved_zero'],net_50bp=details['stress'],
                years_above_spy=sum(f['net']>f['spy'] for f in years)))
    table=pd.DataFrame(summaries)
    save(table,'refit_summary.csv')
    save(pd.DataFrame(annual),'refit_annual.csv')
    save(pd.DataFrame(picks),'refit_trades.csv')
    print(table[['policy','rule','net','versus_original','max_drawdown','retained','unresolved']].to_string(index=False))
    # Same evaluation-only labels for every policy, joined only after all orders are final.
    scores=pd.read_csv(HERE/'refit_scores.csv.gz')
    truth=pd.read_csv(R/'forecasts.csv')[['date','ticker','beat','total','loss']]
    stats=[]
    for policy,g in scores.groupby('policy',sort=False):
        labeled=g.merge(truth,on=['date','ticker'],validate='1:1')
        require(len(labeled)==len(g)==2483,'Scoring keys')
        error=labeled.total-labeled.upside
        stats.append(dict(policy=policy,observed=int(labeled.beat.count()),paths=int(labeled.loss.count()),
                    brier=((labeled.beat_prob-labeled.beat)**2).mean(),
                    upside_pinball=np.maximum(.8*error,-.2*error).mean(),
                    downside_rmse=np.sqrt(((labeled.downside-labeled.loss)**2).mean())))
    save(pd.DataFrame(stats),'refit_error.csv')
    campaign=ROOT/'campaign'
    scripts=[campaign/'sim.cjs',campaign/'runner.cjs',campaign/'allocation.cjs',campaign/'train.py',
             campaign/'runs'/'research-01'/'trial-04.json',D.parent/'targets.py',D.parent/'learn.py',
             D.parent/'target_protocol.json',R/'forecasts.csv',R/'rolling.parquet',
             D/'fundamentals.csv.gz',HERE/'fundamentals_confirmed.csv.gz',HERE/'fundamentals_corrected.csv.gz',
             HERE/'refit.py',HERE/'refit.cjs',HERE/'refit_report.py',HERE/'repairs.py']
    save(pd.DataFrame([dict(file=str(p.relative_to(ROOT)),sha256=digest(p)) for p in scripts]),
         'refit_sources.csv')

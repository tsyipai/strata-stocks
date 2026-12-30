"""Independent campaign audit. Run python -B -m checks.verify_campaign --through 50.
Reads saved orders and Strata observations. Does not train or modify models, call
the campaign runner, or resample the random control portfolios.
"""
import argparse
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import product
import json
import os
from pathlib import Path

for var in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[var]='1'
import numpy as np
import pandas as pd

from lab import target_paper
from lab.ledger import FAILURES
from lab.valuation import audited

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT/'lab/results/targets'
DATA = ROOT/'lab/data'
REGISTRY = ROOT/'campaign/runs/research-01'
SEAL = '492028de37c7ed401199e13256672f23d140ee06853f924d8087b864e4c71564'
YEARS = range(2021,2026)


def check(condition, message):
    if not condition:
        raise ValueError(message)


def close(a,b):
    np.testing.assert_allclose(a,b,rtol=1e-10,atol=5e-9)


def verify_seal():
    check(target_paper.manifest()['sha256']==SEAL,'Original 2027 seal changed')
    target_paper.check()


@lru_cache(None)
def read(file):
    return json.loads(file.read_text())


def sign_test(deltas):
    threshold=sum(deltas)-1.e-12
    return sum(sum(v*s for v,s in zip(deltas,signs))>=threshold
               for signs in product([-1,1], repeat=5))/32


class Audit:
    def __init__(self):
        raw=pd.read_parquet(ARCHIVE/'rolling.parquet')
        panel=raw.loc[raw.year.isin(YEARS)].copy()
        (market,marks,events),labels,_=audited(panel)
        self.market=market
        self.marks=marks
        self.events=events
        self.outcomes=pd.read_parquet(ARCHIVE/'outcomes.parquet')
        self.calendar={}
        self.rows={}
        self.front={}
        self.holdings_checked=0
        self.selection_checks=0
        self.max_error=0.
        self.plan=read(ROOT/'campaign/plan.json')
        keys=['date','ticker']
        self.returns=labels.set_index(keys).total
        for source,fields in [('fundamentals',['f_roa','f_sales_yoy','v_book_float']),('news',['n_tone'])]:
            data=pd.read_csv(DATA/(source+'.csv.gz'),usecols=keys+fields)
            panel=panel.merge(data,on=keys,how='left',validate='1:1')
        for year in YEARS:
            sessions=market.index[market.index.str.startswith(str(year-1)+'-12-')]
            signal,entry=sessions[-2:]
            end=market.index[market.index.str.startswith(str(year)+'-12-')][-1]
            self.calendar[year]=(signal,entry,end)
            day=panel[panel.year==year].set_index('ticker').sort_index().copy()
            check(day.date.eq(signal).all() and day.entry.eq(entry).all(),'Wrong signal or trade dates')
            for c in ('classification_date','news_date','filing_date'):
                check(day[c].dropna().le(signal).all(),f'Future {c}')
            accepted=day.classification_date.dropna()
            sec=accepted[day.loc[accepted.index,'issuer_id'].str.startswith('SEC:')]
            check(pd.to_datetime(sec).le(pd.Timestamp(signal)-pd.Timedelta(days=2)).all(),
                  'Missing SEC industry lag')
            px=market.loc[:signal,day.index].tail(253)
            check(len(px)==253 and (px>0).all().all(),'No full pricing window')
            check(market.loc[entry,day.index].notna().all(),'Entry gap requires explicit cash handling')
            day['mom']=(px.iloc[-22]/px.iloc[0]).rank(pct=True)
            returns=px.pct_change(fill_method=None).iloc[1:]
            day['vol']=returns.tail(126).std()*np.sqrt(252.)
            day['lowvol']=(-day.vol).rank(pct=True)
            day['rev']=(-(px.iloc[-1]/px.iloc[-22])).groupby(day.sector).rank(pct=True)
            day['months_up']=(px.iloc[::21].pct_change(fill_method=None)>0).sum(axis=0).rank(pct=True)
            for col in ('f_roa','f_sales_yoy','v_book_float','n_tone'):
                day[col]=day[col].rank(pct=True).fillna(.5)
            front=day.score.sort_values(ascending=False,kind='stable').index[:60]
            self.front[year]=returns[front].corr()
            self.rows[year]=day

    @lru_cache(None)
    def sample(self,year,mode):
        day=self.calendar[year][0]
        z=self.outcomes
        matured=z.loc[(z.date>='2010-12') & (z.date<day) & (z.end<day) & z.end.notna()]
        dates=np.sort(matured.date.unique())
        if mode!='expanding':
            matured=matured[matured.date>=dates[-108]]
        if mode=='quarterly_sampling':
            matured=matured[matured.date.str[5:7].isin(['03','06','09','12'])]
        if mode=='complete_paths':
            matured=matured[matured.loss.notna()]
        matured=matured[matured.available<day]
        tr=matured.dropna(subset=['total'])
        return dict(known=tr.available.max(),through=tr.end.max(),
                    n=len(tr),risk_rows=int(matured.loss.count()))

    def metadata(self,item,fold):
        i,rule=item['id'],item['spec']['rule']
        y=fold['year']
        clock=self.calendar[y]
        check(tuple(fold[k] for k in ('signal','entry','end'))==clock,'Incorrect trading calendar')
        for symbol in ('SPY','QQQ'):
            p=self.market[symbol]
            close(fold[symbol.lower()],p.at[clock[2]]/p.at[clock[1]]-1.)
        if 11<=i<=20 or i==48:
            check(fold['training']=='rule' and fold['known'] is None,'Rule should be model-free')
            return
        fit=fold['fit']
        mode=rule if rule in ('quarterly_sampling','complete_paths','expanding') else 'base'
        correct=self.sample(y,mode)
        check(fit['cutoff']==clock[0] and fit['known']==fold['known'],'Wrong cutoff')
        for col in ('known','through','n'):
            check(fit[col]==correct[col],f'Unexpected {col} {y}, {rule}')
        if not 31<=i<=40:
            check(fit['risk_rows']==correct['risk_rows'],'Wrong drawdown count')
            check(fit['calibration']==list(range(y-4,y-1)),'Incorrect calibration years')

    def verify_picks(self,item,fold,prior):
        y=fold['year']
        g=self.rows[y]
        cfg=item['spec']
        i=item['id']
        p=pd.DataFrame(fold['picks']).set_index('ticker')
        selected=g.loc[p.index]
        check(len(p)==cfg['size']<=20 and selected.issuer_id.is_unique and
              selected.sector.value_counts().max()<=cfg['cap'],'Invalid position limits')
        for col,record in [('sector','sector'),('issuer_id','issuer'),('security_id','security')]:
            check(selected[col].tolist()==p[record].tolist(),'Identity mismatch '+col)
        sizing={45:'vol',46:'downside'}.get(i)
        if sizing:
            raw=1/selected[sizing].clip(lower=.01)
            close(p.weight,raw/raw.sum())
        else:
            close(p.weight,1/len(p))
        a=g.beat_prob.rank(pct=True)
        b=g.upside.rank(pct=True)
        c=(-g.downside).rank(pct=True)
        benchmark=self.market.SPY.loc[:fold['signal']].tail(200)
        scores={
          1:2*a+b,2:2*a+c,3:b+c,4:g.beat_prob+g.upside-g.downside,
          5:(2*a+b).where(c>.2),6:b.where(a>.5),
          7:pd.concat([a,b,c],axis=1).min(axis=1),8:(2*a+b+c).groupby(g.sector).rank(pct=True),
          9:g.beat_prob*g.upside-g.downside,10:g.raw_prob+g.upside-g.downside,
          11:g.mom,12:g.lowvol,13:g.months_up,14:g.rev,15:g.f_roa,16:g.v_book_float,
          17:g.f_sales_yoy,18:g.f_roa+g.v_book_float,19:g.f_roa+g.mom,20:g.n_tone+g.mom,
          48:g.mom if benchmark.iloc[-1]>benchmark.mean() else g.lowvol,
          49:-g.downside if benchmark.pct_change().tail(63).std()*np.sqrt(252.)>.25 else g.upside}
        if 21<=i<=40:
            cache='alternative' if i>=31 else cfg['rule']
            saved=read(REGISTRY/('fit-'+cache+'.json'))['results'][cfg['rule']][str(y)]
            score=pd.Series(saved['values']).reindex(g.index)
            check(score.notna().all(),'Missing cached forecast')
            close(p.score,score.loc[p.index])
        else:
            score=scores.get(i,g.score)
        candidates=score.dropna().sort_values(ascending=False,kind='stable')
        if i==47:
            keep=[t for t in candidates.head(24).index if t in prior]
            candidates=pd.concat([candidates[keep],candidates.drop(keep)])
        if i==50:
            candidates=candidates.head(60)
        target=[]
        while len(target)<len(p):
            if i==50 and target:
                penalty=self.front[y].loc[candidates.index,target].clip(lower=0).mean(axis=1)*25
                t=(candidates-penalty).idxmax()
            else:
                t=candidates.index[0]
            target.append(t)
            row=g.loc[t]
            candidates=candidates[g.loc[candidates.index,'issuer_id']!=row.issuer_id]
            if g.loc[target,'sector'].eq(row.sector).sum()==cfg['cap']:
                candidates=candidates[g.loc[candidates.index,'sector']!=row.sector]
        check(target==list(p.index),f'Selection mismatch in {y}: expected {target}, obtained {list(p.index)}')
        self.selection_checks+=1
        self.holdings_checked+=len(p)
        return p

    def holdings(self,fold,p):
        """Mark a dollar in each company using adjusted close and audited merger consideration."""
        year=fold['year']
        signal,entry,end=self.calendar[year]
        interval=self.marks.loc[entry:end,p.index].ffill()
        relative=interval.div(self.market.loc[entry,p.index],axis=1)
        successor=dict(p.security)
        fixed=pd.Series(0.,index=p.index)
        missing=[]
        for ticker in p.index:
            gap=pd.isna(self.returns[signal,ticker])
            if ticker in FAILURES and entry<FAILURES[ticker]<=end:
                relative.loc[FAILURES[ticker]:,ticker]=0.
                gap=False
            if gap:
                missing.append(ticker)
        deals=self.events
        matched=deals[(deals.effective>entry)&(deals.effective<=end)&deals.ticker.isin(p.index)]
        for event in matched.itertuples():
            if event.action=='cash':
                successor[event.ticker]=None
            else:
                upcoming=self.rows.get(year+1)
                if upcoming is not None and event.successor in upcoming.index:
                    successor[event.ticker]=upcoming.loc[event.successor,'security_id']
                else:
                    # The exact key cannot affect turnover unless this stock can be repurchased.
                    successor[event.ticker]='successor:'+event.successor
                if pd.notna(event.cash_component) and event.cash_component:
                    fixed.at[event.ticker]=(event.cash_component*event.reference_adjusted /
                                            event.last_raw/self.market.at[entry,event.ticker])
        close(relative.iloc[0],1.)
        close(relative.iloc[-1]-1,p.gross)
        check(set(p.index[p.unresolved])==set(missing),'Missing outcome flags')
        check(fold['unresolved']==len(missing),'Missing outcome count')
        close(fold['exposure'],p.weight.reindex(missing).sum())
        return relative,successor,fixed,missing

    def run_trial(self,number):
        archive=read(REGISTRY/f'trial-{number:02d}.json')
        item=archive['trial']
        check(item==self.plan[number-1],'Plan mismatch')
        output=archive['output']
        summary=archive['summary']
        check([f['year'] for f in output['folds']]==list(YEARS),'Incomplete annual sequence')
        rates=np.array([.001,.005,.001,.001])
        wealth=np.full(len(rates),10000.)
        previous={}
        nav=[10000.]
        prior=[]
        differences=[]
        paired=[]
        for fold in output['folds']:
            self.metadata(item,fold)
            p=self.verify_picks(item,fold,prior)
            prior=p.index
            values,successors,fixed,missing=self.holdings(fold,p)
            # Solve the dollar budget by bisection for base, stress and missing data extremes.
            securities=p.security.tolist()
            old=np.array([previous.pop(sid,np.zeros(4)) for sid in securities])
            exits=sum(previous.values())
            weights=p.weight.to_numpy()[:,None]
            lo,hi=wealth*0.,wealth.copy()
            for _ in range(60):
                net=(hi+lo)/2.
                volume=exits+np.abs(weights*net-old).sum(axis=0)
                feasible=net+rates*volume<=wealth
                lo=np.where(feasible,net,lo)
                hi=np.where(feasible,hi,net)
            invested=weights*lo
            close(wealth[0]-lo[0],fold['fees'])
            close(volume[0]/wealth[0],fold['turnover'])
            curve=values.to_numpy()@invested[:,0]
            nav.extend(curve[1:])
            proceeds=values.iloc[-1].to_numpy()[:,None]*invested
            proceeds[p.index.isin(missing)]*=np.array([1.,1.,0.,1.5])
            previous=defaultdict(lambda: np.zeros(4))
            for j,name in enumerate(p.index):
                if successors[name] is not None:
                    previous[successors[name]]+=proceeds[j]-fixed.at[name]*invested[j]
            terminal=proceeds.sum(axis=0)
            actual=terminal/wealth-1.
            close(actual[:2],[fold['net'],fold['stress']])
            close(terminal[0],fold['closing'])
            differences.append(float(actual[0]-fold['spy']))
            paired.append(float(actual[0]-fold['control']))
            wealth=terminal
        close(nav,output['nav'])
        self.max_error=max(self.max_error,float(np.abs(np.array(nav)-output['nav']).max()))
        r=np.diff(nav)/nav[:-1]
        vol=r.std(ddof=1)*np.sqrt(252.)
        close(vol,output['volatility'])
        close(r.mean()*252./vol,output['sharpe'])
        close((nav/np.maximum.accumulate(nav)-1).min(),output['drawdown'])
        close(wealth/10000.-1,[summary['total']]+[output['sensitivity'][k] for k in ('stress','downside','upside')])
        close(summary['p'],sign_test(differences))
        close(summary['paired'],paired)
        close(summary['controlP'],sign_test(paired))
        check(output['randomN']==10000 and 0<=output['randomAtLeast']<=10000,'Random benchmark size')
        close(summary['randomTail'],(output['randomAtLeast']+1)/10001.)
        return output['folds']

    def check_controls(self,trials):
        daily=pd.read_csv(ARCHIVE/'daily.csv',index_col='date')
        expected={k:[daily.at[end,k]/daily.at[entry,k]-1 for _,entry,end in self.calendar.values()]
                  for k in ('blend','spy','chance','upper','defense','previous')}
        # The archived chance ledger treated FB and META as unrelated symbols.
        # Recompute every rebalance on security IDs, including the ticker change.
        ledger=pd.read_csv(ARCHIVE/'ledger.csv')
        chance=ledger[ledger.model=='chance']
        corrections=[]
        for j,year in enumerate(YEARS):
            rows=chance[chance.year==year].copy()
            target=rows[rows.selected].copy()
            current=self.rows[year]
            ids=current.loc[target.ticker,'security_id']
            check(len(ids)==12 and ids.is_unique,'Invalid chance portfolio')
            old=rows[rows.opening>0]
            carried={} if old.empty else dict(zip(
                self.rows[year-1].loc[old.ticker,'security_id'],old.opening))
            check(len(carried)==len(old),'Double-counted security')
            opening=daily.at[self.calendar[year][1],'chance']
            def terminal(names,prior):
                amount=opening
                for _ in range(16):
                    volume=sum(prior.values())+amount-2*sum(
                        min(amount/12,prior.get(key,0.)) for key in names)
                    amount=opening-.001*volume
                return amount/opening*(target.ending/target.invested).mean()-1
            original=terminal(target.ticker,dict(zip(old.ticker,old.opening)))
            close(original,expected['chance'][j])
            adjusted=terminal(ids,carried)
            if abs(adjusted-original)>1e-10:
                corrections.append(year)
                check(self.rows[year-1].at['FB','security_id']==current.at['META','security_id']
                      and 'FB' in set(old.ticker) and 'META' in set(target.ticker),'Unexpected remap')
            expected['chance'][j]=adjusted
        check(corrections==[2023],'Unexpected ticker turnover changes')
        # The original ticker ledger treats FB and META as unrelated trades.
        # Replay the chance control in security IDs so a rename nets correctly.
        recorded=pd.read_csv(ARCHIVE/'picks.csv')
        chance=recorded[(recorded.model=='chance') & recorded.year.isin(YEARS)]
        previous={}
        expected['chance']=[]
        for year,group in chance.groupby('year',sort=True):
            check(len(group)==12 and group.status.isin(['observed','merger to cash']).all(),
                  'Unexpected chance settlement')
            # Normalize opening wealth to one. Fixed-point dollar budget.
            size=1/12
            for _ in range(12):
                shared=sum(min(size,previous.get(s,0.)) for s in group.security_id)
                size=(1.-.001*(sum(previous.values())+12*size-2*shared))/12
            dollars=size*(1+group.ret)
            expected['chance'].append(dollars.sum()-1.)
            previous={s:q/dollars.sum() for s,q,st in zip(group.security_id,dollars,group.status)
                      if st!='merger to cash'}
        for i,folds in trials.items():
            expected[self.plan[i-1]['spec']['rule']]=[f['net'] for f in folds]
        for i,folds in trials.items():
            close([f['control'] for f in folds],expected[self.plan[i-1]['control']])
            close([f['legacy'] for f in folds],expected['previous'])
            if 'momentum_skip' in expected:
                close([f['simple'] for f in folds],expected['momentum_skip'])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--through',type=int,choices=range(1,51),default=50)
    args=parser.parse_args()
    verify_seal()
    audit=Audit()
    trials={}
    for i in range(1,args.through+1):
        try:
            trials[i]=audit.run_trial(i)
        except Exception as exc:
            raise RuntimeError(f'Failed audit of trial {i}') from exc
    audit.check_controls(trials)
    verify_seal()
    print(json.dumps(dict(trials=len(trials),decisions=audit.selection_checks,
        holdings=audit.holdings_checked,max_daily_error_usd=audit.max_error,seal=SEAL),indent=2))


if __name__=='__main__':
    main()

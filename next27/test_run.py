"""Synthetic clocks and markets, only inside temporary directories. No vendor requests."""
from datetime import datetime, timedelta
from contextlib import contextmanager,ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from unittest.mock import patch
import numpy as np
import pandas as pd

from forward27 import prices,book
from . import account,run,strategy,verify
from collections import Counter


def roster(n=503):
    return pd.DataFrame([dict(ticker=f'Z{i:03}',name=f'Test {i}',issuer=f'Issuer{i//2 if i<6 else i}',
                                security=f'ID{i}',sector=f'Section{i%16}',n_tone=float(i%11) if i%5 else np.nan)
                         for i in range(n)])


def panel(names,start,end):
    ix=prices.sessions(start,end)
    drift=np.linspace(.0001,.001,len(names))
    return pd.DataFrame(100*np.exp(np.arange(len(ix))[:,None]*drift),index=ix,columns=names)


class StrategyTests(unittest.TestCase):
    def test_scoring_and_censoring(self):
        q=roster(7)
        q['mom']=[1.,1.,1.,2.,2.,3.,9.]
        q['ret21']=[.2,.01,.08,.09,.05,.18,.15]
        q['vol21']=q['vol126']=.25
        z=strategy.score(q,.01)
        self.assertEqual(z.H[0],z.momentum[0])
        self.assertEqual(z.I[0],z.H[0])
        self.assertAlmostEqual(z.J[0],2/7)
        self.assertAlmostEqual(z.H[1],z.J[1]+.225*(1/7+1/5-1))
        self.assertAlmostEqual(z.I[1],z.J[1]+.225*(1/7-.5))
        q['n_tone']=-q['n_tone']
        other=strategy.score(q,.01)
        np.testing.assert_equal(z.I.to_numpy(),other.I.to_numpy())
        self.assertNotEqual(z.H[1],other.H[1])
        self.assertEqual(z.J[1],other.J[1])

    def test_clocks(self):
        first,entry=strategy.FIRST,strategy.OPENING
        for d,open_ in [('2026-12-30T16:14:59',False),('2026-12-30T16:15',True),
                        ('2026-12-31T09:29:59',True),('2026-12-31T09:30',False)]:
            self.assertEqual(run.open_window(datetime.fromisoformat(d).replace(tzinfo=run.NY),first,entry),open_)
        self.assertEqual(len(strategy.dates()),12)
        self.assertEqual(strategy.dates()['2027-11-29']['entry'],'2027-11-30')

    def test_panel(self):
        d=roster()
        px=panel(['SPY']+d.ticker.tolist(),'2025-11-20','2026-12-31')
        with patch.object(strategy,'context',return_value=d):
            day=strategy.FIRST
            for bad in [px,px.drop(index=[px.index[-3],px.index[-1]]),px.tail(50)]:
                with self.assertRaises(ValueError):strategy.rank(bad,day)
            px=px.iloc[:-1].copy()
            self.assertEqual(len(strategy.rank(px,day)),503)
            px.iloc[100,1:70]=np.nan
            with self.assertRaises(ValueError):strategy.rank(px,day)

    def test_exit_and_reentry(self):
        a=roster(80)
        a['H']=a['I']=a['J']=a.index/len(a)
        a['momentum']=a.H
        a['toneRank']=a['priceRank']=.5
        a['shock']=a['relative']=False
        a['industry21']=a['market21']=a['ret21']=.01
        a['vol21']=a['vol126']=.24
        with patch.object(strategy,'rank',return_value=a):
            months=iter(strategy.dates())
            def next_month(prior):
                d=next(months)
                return dict(date=d,**strategy.decide(None,d,prior))
            card=next_month(None)
            t=card['targets']['J'][0]['ticker']
            self.assertEqual(t,'Z079')
            a.loc[79,['shock','relative']]=True
            card=next_month(card)
            self.assertEqual(card['paused'],[t])
            self.assertEqual([len(o) for o in card['targets'].values()],[12,12,11])
            sale=next(x for x in strategy.actions(card,'J',{t}) if x['ticker']==t)
            self.assertEqual(sale['action'],'SELL')
            a.loc[79,['shock','relative']]=False
            card=next_month(card)
            self.assertEqual(card['paused'],[t])
            a.loc[79,'relative']=True
            card=next_month(card)
            self.assertFalse(card['paused'])
            self.assertIn(t,[x['ticker'] for x in card['targets']['J']])
            card['targets']['H'][0]=dict(card['targets']['H'][0],security='OUTSIDE')
            with self.assertRaises(ValueError):strategy.verify(card['targets'],card['initial'])

    def test_marking_and_fees(self):
        x=pd.DataFrame(dict(R=[10.,None,11.],S=[10.,9.,9.]),index=['a','b','c'])
        orders=[dict(ticker=t,name=t,weight=.5) for t in x]
        held=account.step(book.empty(),x,'a',orders,.001)
        self.assertAlmostEqual(held['value'],10000/1.001)
        missing=account.step(held,x,'b',[],.001)
        self.assertEqual(len(missing['holdings']),2)
        self.assertAlmostEqual(missing['zeroRecovery'],held['value']*.45)
        liquid=account.step(missing,x,'c',[],.001)
        self.assertEqual(liquid['holdings'],{})
        self.assertAlmostEqual(liquid['value'],held['value']*.999)
        self.assertAlmostEqual(liquid['fees'],held['value']*.002)
        for day,a,b,targets in [('a',book.empty(),held,orders),('b',held,missing,[]),('c',missing,liquid,[])]:
            other=book.step('B',a,x,day,targets)
            self.assertAlmostEqual(b['value'],other['value'])
            self.assertAlmostEqual(b['fees'],other['fees'])


class LedgerTests(unittest.TestCase):
    @contextmanager
    def ledger(self):
        with TemporaryDirectory() as tmp,ExitStack() as context:
            dest=Path(tmp)
            self.now=datetime.fromisoformat('2026-12-28T08:45:00-05:00')
            self.called=0
            d=roster()
            context.enter_context(patch.multiple(run,DEST=dest,PIN=dest/'mandate.json',SNAPSHOT=dest/'snapshot.json',
                now=lambda:self.now,check_frozen=lambda:None,verify_news=lambda:None,terms=lambda:dict(study='test')))
            context.enter_context(patch.multiple(strategy,context=lambda day:d,universe=lambda:list(d.ticker)))
            context.enter_context(patch.object(prices,'fetch',side_effect=self.quotes))
            yield dest

    def quotes(self,names,start,end,folder,**kwargs):
        self.called+=1
        q=folder/'quotes'
        q.mkdir()
        x=panel(names,start,end) if len(names)>100 else pd.DataFrame(100.,index=prices.sessions(start,end),columns=names)
        src=self.now.isoformat()
        x.to_parquet(q/'close.parquet')
        (q/'raw.zip').write_text('fixture')
        manifest=dict(start=start,end=end,started=src,finished=src,names=names,
                      files={p.name:run.digest(p) for p in q.iterdir()},sources={t:dict(received=src) for t in names})
        (q/'manifest.json').write_text(json.dumps(manifest))
        return x

    def test_missing_window_and_clock(self):
        with self.ledger():
            run.seal()
            with self.assertRaises(ValueError):run.seal()
            d=run.audit()
            self.assertEqual(run.view(d)['accounts'][0]['status'],'pending')
            self.assertIsNone(run.select(d))
            self.assertIsNone(run.mark(d))
            self.now=datetime.fromisoformat('2027-01-28T18:00:00-05:00')
            self.assertIsNone(run.select(d))
            self.assertIsNone(run.mark(d))
            self.assertEqual(run.view(d)['accounts'][0]['status'],'missed')
            self.assertEqual(self.called,0)
            self.now=datetime.fromisoformat('2026-12-27T08:45:00-05:00')
            with self.assertRaises(ValueError):run.audit()

    def test_replay_and_mutation(self):
        with self.ledger() as dest:
            run.seal()
            d=run.audit()
            self.now=datetime.fromisoformat('2026-12-30T19:00:00-05:00')
            run.select(d)
            saved=run.audit()
            self.assertIsNone(run.select(saved))
            self.assertEqual(run.view(saved)['accounts'][0]['status'],'selected')
            self.assertTrue(all(a['action']=='BUY' for a in run.view(saved)['accounts'][0]['actions']))
            with self.assertRaises(FileExistsError):run.select(d)
            self.now=datetime.fromisoformat('2027-02-02T19:00:00-05:00')
            run.mark(saved)
            state=run.audit()
            self.assertEqual(state['history'][0]['date'],'2026-12-31')
            self.assertEqual(state['history'][-1]['date'],'2027-02-02')
            self.assertIn('2027-01-28',run.view(state)['warnings'][0])
            self.assertEqual(len(state['signals']),1)
            evidence=state['signals'][0]['source']
            (dest/'evidence'/evidence/'quotes/raw.zip').write_text('altered')
            with self.assertRaises(ValueError):run.audit()

    def test_full_year(self):
        with self.ledger():
            run.seal()
            d=run.audit()
            for day,m in run.dates().items():
                self.now=datetime.fromisoformat(day+'T18:30').replace(tzinfo=run.NY)
                card=run.select(d)
                d['signals'].append(card)
                self.assertIsNone(run.select(d))
                self.now=datetime.fromisoformat(m['entry']+'T18:30').replace(tzinfo=run.NY)
                batch=run.mark(d)
                d['marks'].append(batch)
                d['history'].extend(batch['days'])
            self.now=datetime.fromisoformat('2027-12-31T21:15:00-05:00')
            run.mark(d)
            verified=run.audit()
            self.assertIsNone(run.mark(verified))
            books={}
            paused=set()
            targets={}
            counts=Counter()
            for c in verified['signals']:
                q=pd.read_parquet(run.DEST/'evidence'/c['source']/'quotes/close.parquet')
                verify.compare_signal(q,roster().set_index('ticker'),c,paused,counts)
                targets[c['entry']]=c['targets']
            for m in verified['marks']:
                q=pd.read_parquet(run.DEST/'evidence'/m['source']/'quotes/close.parquet')
                verify.compare_price(m['days'],q,targets,books,counts)
            self.assertEqual(counts['basket_checks'],36)
            self.assertEqual(counts['daily_balances'],6*len(verified['history']))
            run.publish(verified)
            snapshot=json.loads(run.SNAPSHOT.read_text())
            self.assertEqual(len(verified['signals']),12)
            self.assertFalse(snapshot['warnings'])
            self.assertEqual(len(snapshot['accounts']),3)
            for a in snapshot['accounts']:
                self.assertEqual(a['status'],'complete')
                self.assertTrue(all(act['action']=='HOLD' for act in a['actions']))
                self.assertEqual(len(a['monthly']),13)
                self.assertAlmostEqual(a['stressValue'],10000/1.005)
                self.assertAlmostEqual(a['history'][-1]['value'],10000/1.001)
                self.assertAlmostEqual(a['history'][-1]['value']-10000,
                      sum(c['pnl'] for c in a['attribution'])-a['fees'])
                self.assertEqual([r['date'] for r in a['history']],prices.sessions(strategy.OPENING,strategy.END))

if __name__=='__main__':unittest.main()


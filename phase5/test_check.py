"""Perturbations applied in memory only. Run from folio with python -B -m unittest phase5.test_check."""
from collections import Counter
from math import fsum
from types import SimpleNamespace as Row
import unittest

import numpy as np
import pandas as pd

from phase2.check import budget
from phase5.check import (CAPITAL, HERE, INPUT, KEY, RUNS, Policy, Prices, Selection,
                          account_step, distinct, final_dates, optimal_blend,
                          read, reserve, sign_p, verify_picks)
from phase5.stress_check import self_test


class AuditTests(unittest.TestCase):
    def test_no_repeated_orders(self):
        cases = {'a':'earlier', '1':'new', '2':'different'}
        distinct(cases,cases,{'earlier'})  # A reused benchmark is allowed.
        for key in ['earlier','new']:
            with self.assertRaises(ValueError):
                distinct({**cases,'2':key},cases,{'earlier'})
        with self.assertRaises(ValueError):
            distinct(cases,[*cases,'3'],set())

    def test_joint_labels_with_quarantined_endpoint(self):
        t = pd.DataFrame(dict(ticker=['X','Y','ARNC','X','Z'],date='2019-12-30',entry='2019-12-31',
                              y_ret1=.02,y_spy1=.03,y_ret3=.03,y_spy3=.01,y_end1='2020-01-31',
                              y_end3='2020-03-31',y_known1='2020-01-31',y_known3='2020-03-31'))
        t.loc[0,'y_known1'] = '2020-04-01'
        t.loc[1,'y_ret3'] = np.nan
        t.loc[4,'y_known3'] = None
        valid = final_dates(t,(1,3)) < np.datetime64('2020-04-01')
        np.testing.assert_array_equal(valid,[False,False,False,True,False])

    def test_ensemble_optimality_including_boundary(self):
        x = np.tile([.9,.5,.2],(3,1))
        y = np.ones(3)
        dates = ['a','a','b']
        optimal_blend(x,y,dates,np.array([1.,0.,0.]))
        with self.assertRaisesRegex(ValueError,'Nonoptimal'):
            optimal_blend(x,y,dates,np.ones(3)/3)
        with self.assertRaisesRegex(ValueError,'Negative'):
            optimal_blend(x,y,dates,np.array([1.,.1,-.1]))
        with self.assertRaisesRegex(AssertionError,'Cold start'):
            optimal_blend([],[],[],np.array([1.,0.,0.]))

    def test_caps_and_no_replacements(self):
        sample = Selection.__new__(Selection)
        sample.data = pd.DataFrame(dict(score=[.9,.9,.7,.6,.5,-100, .1,1.,.9]))
        sample.meta = [('A','a','a','one'),('B','b','a','one'),('C','c','c','one'),
                       ('D','d','d','one'),('E','e','e','two'),('F','f','f','two'),
                       ('A','a','a','one'),('B','b','a','one'),('F','f','f','two')]
        sample.groups = {'day':np.arange(6),'later':np.arange(6,9)}
        got = sample.eligible('score',4,2)
        self.assertEqual(list(got['day']),['A','C','E'])
        self.assertEqual(list(got['later']),['A'])

    def test_symbol_budget_includes_etfs(self):
        p = dict(ticker='BIL',issuer='ETF:BIL',security='ETF:BIL',sector='ETF:BIL')
        row = dict(signal='s',entry='e',end='d',used=21,picks=[p])
        with self.assertRaisesRegex(ValueError, 'annual limit'):
            verify_picks(None,row,dict(size=20,limit=2),set(range(20)),set(range(20)),Counter())

    def test_reentry_waits_for_exit_signal_to_clear(self):
        raw = [Row(security='a',ma50=.10,ma200=v,pull=-.09,rel63=0,ret21=.10,m36=.9,
                   ret5=.01,vol21=.15,vol126=.20,ind21=.05) for v in (0,-.12,-.13,.10)]
        z = Row(eligible=lambda *args:{i:{'A':(i,.8)} for i in range(4)},raw=raw,
                by_day={(i,'a'):i for i in range(4)})
        spec = dict(slots=1,signal='rank',limit=2,weight='equal',exit='trend',reentry='m36')
        tape = Row(rows={i:21+i for i in range(4)},columns={'SPY':0},raw=np.ones((25,1)))
        model = Policy(z,spec,tape)
        counts = Counter()
        for i in range(4):
            held = i in (0,3)
            row = dict(signal=i, scale=1., picks=[dict(ticker='A',security='a',target=1.)] if held else [],
                       cuts=[] if held else [dict(ticker='A',reason='trend',scale=0)],used=1,reserved=1,
                       exits=[dict(ticker='A',reason='Sell · trend')] if i==1 else [],
                       back=[dict(ticker='A',elapsed=2,rule='m36')] if i==3 else [])
            if i==1:
                with self.assertRaisesRegex(ValueError,'exit explanations'):
                    model.verify(dict(row,exits=[]),i,counts)
            if i==2:
                with self.assertRaisesRegex(ValueError,'sales and re-entries'):
                    model.verify(dict(row,cuts=[]),i,counts)
            model.verify(row,i,counts)
        self.assertEqual((counts['checked_reentries'],counts['checked_pauses']),(1,2))

    def test_defense_must_match_registered_pool(self):
        state = Row(scales={'d':{'none':1.}},pools={'d':{'hedge':{'SHY':.75,'GLD':.25}}})
        spec = dict(defense='hedge',regime='none',reserve=0)
        row = dict(signal='d',scale=1.,picks=[dict(ticker='SHY',target=.7),dict(ticker='GLD',target=.3)])
        with self.assertRaisesRegex(ValueError,'reserve fraction'):
            reserve(spec,row,Counter(),state)

    def test_unresolved_writeoff_and_altered_return(self):
        rates = {'A':.5}
        marks = {'A':(np.array([1.2]),'A',0.,True)}
        record = {'entry':'t','zero':.5/1.0005-1}
        end,book,_ = account_step(10000,{},rates,marks,'zero',1,record)
        self.assertAlmostEqual(end,5000/1.0005)
        self.assertFalse(book)
        with self.assertRaisesRegex(ValueError,'zero return'):
            account_step(10000,{},rates,marks,'zero',1,dict(record,zero=0.))

    def test_stress_settlements_and_rank_perturbation(self):
        self_test()

    def test_paired_flip_boundary(self):
        self.assertEqual(sign_p(np.ones(15)),1/32768)
        self.assertEqual(sign_p(np.zeros(15)),1.)
        self.assertEqual(sign_p(np.r_[1.,np.zeros(14)]),.5)


class MatchedExposure(unittest.TestCase):
    """Cross-check the 35 additional diagnostics using full-portfolio control marks."""

    @unittest.skipUnless((HERE/'exposure.csv').exists(),'Run after phase5.analysis')
    def test_equal_exposure(self):
        table = pd.read_csv(HERE/'exposure.csv').set_index('id')
        self.assertEqual(sorted(table.index),list(range(121,156)))
        source = read(RUNS/'control-combined.json')
        data = pd.read_parquet(INPUT,columns=KEY+['issuer','security','sector'])
        tape = Prices(data,Counter())
        marks = []
        for j,row in enumerate(source['output']['reviews']):
            if j%12==0:
                ids,symbols = set(),set()
            weights, paths = verify_picks(tape,row,source['spec'],ids,symbols,Counter())
            marks.append((row['entry'],len(row['picks']),paths,tape.rows[row['end']]-tape.rows[row['entry']]))
        for n,r in table.iterrows():
            actual = read(RUNS/f'trial-{n:03}.json')['output']
            nav,carry,fees = [CAPITAL],{},0.
            exposure = []
            for (entry,size,paths,days),review in zip(marks,actual['reviews'],strict=True):
                self.assertEqual(entry,review['entry'])
                target = fsum(p['target'] for p in review['picks'])
                weights = {k:target/size for k in paths} if target else {}
                exposure.append(fsum(weights.values()))
                opening,_,charge = budget(nav[-1],carry,weights,.001)
                fees += charge
                values = np.full(days,opening*(1-fsum(weights.values())))
                carry = Counter()
                for k,w in weights.items():
                    p,recipient,cash,_ = paths[k]
                    values += opening*w*p
                    if recipient:
                        carry[recipient] += opening*w*(p[-1]-cash)
                nav.extend(values)
            self.assertAlmostEqual(np.mean(exposure),r.exposure,places=10)
            self.assertAlmostEqual(fees,r.matchedCosts,places=6)
            self.assertAlmostEqual((nav[-1]/CAPITAL)**(1/15)-1,r.matchedCagr,places=10)
            self.assertAlmostEqual(r.cagr-r.matchedCagr,r.selectionGap,places=10)
            self.assertAlmostEqual(min(np.array(nav)/np.maximum.accumulate(nav))-1,r.matchedDrawdown,places=10)


class PublishedRecords(unittest.TestCase):
    @unittest.skipUnless((HERE/'annual.csv').exists(),'Run after phase5.analysis')
    def test_all_years_controls_and_flagged_intervals(self):
        controls = pd.read_csv(HERE/'controls.csv').set_index('control')
        plan = read(HERE/'plan.json')
        self.assertEqual(sorted(controls.index),sorted([*plan['controls'],'SPY','QQQ']))
        references = {}
        for key in plan['controls']:
            run = read(RUNS/f'control-{key}.json')['output']
            for field,val in run['summary'].items():
                self.assertAlmostEqual(controls.at[key,field],val,places=9)
            references[key] = [v['net'] for v in run['annual']]
        years = pd.read_csv(HERE/'annual.csv').set_index(['id','year']).sort_index()
        self.assertTrue(years.index.is_unique and len(years)==3750)
        flags = []
        for rule in plan['trials']:
            n = rule['id']
            run = read(RUNS/f'trial-{n:03}.json')['output']
            actual = years.loc[n]
            expected = pd.DataFrame(run['annual']).set_index('year')
            expected['control'] = references[rule['control']]
            pd.testing.assert_frame_equal(actual,expected[actual.columns],atol=1e-12,rtol=1e-12)
            for row in run['reviews']:
                for position in row['picks']:
                    if position['unresolved'] or not position['weight']:
                        flags.append((n,row['entry'],row['end'],position['security'],
                                      position['status'],position['unresolved']))
        observed = pd.read_csv(HERE/'flags.csv')
        cols = ['id','entry','end','security','status','unresolved']
        self.assertEqual(sorted(flags),sorted(observed[cols].itertuples(index=False,name=None)))


if __name__=='__main__':
    unittest.main()

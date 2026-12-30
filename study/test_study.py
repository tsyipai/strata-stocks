"""Reader-side invariants on the published files, independent of the visual presentation."""
import csv
from pathlib import Path
from unittest import TestCase
import json
import math

HERE = Path(__file__).resolve().parent
RUN = HERE.parent/'campaign/runs/research-01'


def read(name):
    with (HERE/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))


class Study(TestCase):
    def test_portfolios(self):
        annual = read('annual')
        selections = read('holdings')
        self.assertEqual(len(annual),250)
        self.assertEqual(len({(a['id'],a['year']) for a in annual}),250)
        for a in annual:
            self.assertTrue(a['signal']<a['entry']<a['end']<='2025-12-31')
            self.assertTrue(a['known']<a['signal'])
            items = [p for p in selections if p['year']==a['year'] and p['id']==a['id']]
            self.assertTrue(0<len(items)<=20)
            self.assertEqual(len(items),len({p['issuer'] for p in items}))
            self.assertAlmostEqual(sum(float(p['weight']) for p in items),1.)
            self.assertEqual(sum(p['unresolved']=='True' for p in items),int(a['unresolved']))

    def test_family(self):
        family=json.loads((RUN/'family.json').read_text())
        results=read('results')
        self.assertEqual(len(results),50)
        self.assertEqual(len({r['rule'] for r in results}),50)
        for r,s in zip(results,family,strict=True):
            self.assertEqual(int(r['id']),s['id'])
            self.assertAlmostEqual(float(r['closing']),10000*(1+s['total']))
            self.assertEqual(float(r['holm']),1.)
            self.assertEqual(float(r['holm_control']),1.)
            self.assertGreaterEqual(float(r['p']),1/32)
            self.assertEqual(int(r['random_n']),10000)
            self.assertEqual(r['flag']=='True',not r['failed_checks'])
            self.assertEqual(float(r['random_tail']),(1+int(r['random_beating_or_tying']))/10001)

    def test_sensitivities(self):
        annual=read('annual')
        omitted=read('omit_year')
        for r in read('results'):
            group=[x for x in annual if x['id']==r['id']]
            self.assertEqual(len(group),5)
            self.assertAlmostEqual(math.prod(1+float(a['stress']) for a in group)-1,float(r['stress']))
            gaps=[float(g['difference']) for g in omitted if g['id']==r['id']]
            self.assertEqual(len(gaps),5)
            self.assertEqual(min(gaps),float(r['min_omit_gap']))
            self.assertLessEqual(float(r['replace_once']),float(r['total'])+1e-9)
            if int(r['missing'])==0:
                self.assertAlmostEqual(float(r['total']),float(r['write_down']))
                self.assertAlmostEqual(float(r['total']),float(r['mark_up']))

    def test_confirmed_filings(self):
        selections=read('holdings')
        replay=read('confirmed')
        self.assertEqual(len(replay),50)
        for r,original in zip(replay,read('results'),strict=True):
            self.assertEqual(r['rule'],original['rule'])
            self.assertAlmostEqual(float(r['original']),float(original['total']))
            changes=0
            for y in range(2021,2026):
                before={x['ticker'] for x in selections if x['id']==r['id'] and int(x['year'])==y}
                after=r[f'picks_{y}'].split()
                self.assertEqual(len(after),len(before))
                self.assertEqual(len(after),len(set(after)))
                changes+=len(before-set(after))
            self.assertEqual(changes,int(r['replaced']))
        self.assertEqual([r['id'] for r in replay if r['both_above_spy']=='True'],['11','17','48'])
        self.assertAlmostEqual(float(replay[3]['confirmed']),0.8963287726825273)


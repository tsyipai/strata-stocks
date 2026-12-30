import json
import unittest
from .common import np, pd, HERE, OUT, digest
from .rules import registry, code
from .research import select, check_inputs


class Replay(unittest.TestCase):
    def test_locks(self):
        meta = json.loads((OUT/'registry.json').read_bytes())
        self.assertEqual(check_inputs(),meta['source'])
        self.assertEqual(len(set(meta['scheduledTargets'].values())),79)
        lock = json.loads((OUT/'selection.json').read_bytes())
        for name,h in lock['sha256'].items():
            self.assertEqual(h,digest(OUT/name))
        val = pd.read_csv(OUT/'validation.csv')
        dev = pd.read_csv(OUT/'development.csv')
        proposals = json.loads((OUT/'proposals.json').read_bytes())
        reg = registry(False)
        for p,pick in lock['picks'].items():
            choices = []
            for freq in ['monthly','weekly','daily']:
                ids = reg[(reg.parent==int(p)) & (reg.frequency==freq) & ~reg.original].id
                wanted = select(dev,ids)
                self.assertEqual(proposals[p+'-'+freq],wanted)
                choices.append(wanted['id'])
            self.assertEqual(pick,select(val,choices))

    def test_paths(self):
        tab = pd.read_csv(HERE/'Trials.csv')
        self.assertEqual(len(tab),4*79+2*73)
        for book,df in tab.groupby('book'):
            daily = pd.read_parquet(OUT/f'{book}-daily.parquet').set_index('date')
            months = pd.read_csv(OUT/f'{book}-monthly.csv',index_col=0)
            self.assertEqual(list(daily),df.id.tolist())
            self.assertEqual(len(daily),11595 if book=='history' else 3772)
            self.assertTrue(np.isfinite(daily.values).all())
            path = (1+daily).cumprod()
            np.testing.assert_allclose(path.iloc[-1]*10000,df.terminal,rtol=1e-11)
            np.testing.assert_allclose((1-path/path.cummax().clip(lower=1)).max(),df.drawdown,atol=1e-12)
            np.testing.assert_allclose((1+daily).groupby(daily.index.to_period('M')).prod()-1,months,atol=1e-12)
            if book in ('us','J','spy','history'):
                ref = pd.read_csv(HERE/f'data/{book}-control.csv',index_col=0)
                np.testing.assert_allclose(months[['full',code(139),code(140)]],ref,atol=1e-12)

    def test_comparisons(self):
        intervals = pd.read_csv(OUT/'intervals.csv')
        self.assertEqual(len(intervals),20)
        for key in ['growth','relief']:
            x = intervals[[key+s for s in ['AdjustedLow','Low','High','AdjustedHigh']]]
            self.assertTrue((np.diff(x,axis=1)>=0).all())
        matched = pd.read_csv(OUT/'effects.csv')
        self.assertEqual(len(matched),84)
        self.assertEqual(set(matched.n),{9,12})
        a = pd.read_csv(OUT/'attribution.csv')
        np.testing.assert_allclose(a.up+a.down+a.costs,a.net,atol=1e-12)
        self.assertFalse(any(json.loads((OUT/'assessment.json').read_text())['passes'].values()))

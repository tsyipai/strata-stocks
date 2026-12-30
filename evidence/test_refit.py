"""Checks of the saved isolated refit and two published daily paths."""
from evidence.repairs import ROOT, R, HERE, pd, np, json
import unittest


class SensitivityChecks(unittest.TestCase):
    def test_published_paths_and_orders(self):
        results=json.loads((HERE/'refit_replay.json').read_text())['original']
        trial=json.loads((ROOT/'campaign/runs/research-01/trial-04.json').read_text())['output']
        np.testing.assert_allclose(results['level_utility']['nav'],trial['nav'],rtol=0,atol=1e-9)
        blend=pd.read_csv(R/'daily.csv')
        np.testing.assert_allclose(results['blend']['nav'],blend[blend.date<'2026'].blend,rtol=0,atol=1e-6)
        for a,b in zip(results['level_utility']['years'],trial['folds'],strict=True):
            self.assertEqual([p['ticker'] for p in a['picks']],[p['ticker'] for p in b['picks']])

    def test_same_cohorts_and_information_cutoffs(self):
        fits=pd.read_csv(HERE/'refit_cohorts.csv')
        self.assertEqual(len(fits),15)
        self.assertTrue((fits.known<fits.cutoff).all() and (fits.through<fits.cutoff).all())
        for field in ['n','risk_rows','calibration','cutoff','through','known']:
            self.assertTrue(fits.groupby('year')[field].nunique().eq(1).all())
        self.assertTrue(fits.loc[fits.policy=='corrected','changed_signal'].eq(0).all())
        self.assertTrue(fits.loc[fits.policy!='original','changed_training'].gt(0).all())

    def test_equal_selection_constraints(self):
        trades=pd.read_csv(HERE/'refit_trades.csv')
        self.assertEqual(set(trades.year),set(range(2021,2026)))
        groups=trades.groupby(['policy','year','rule'])
        self.assertEqual(len(groups),75)
        self.assertTrue(groups.size().eq(12).all() and groups.issuer.nunique().eq(12).all())
        self.assertTrue(groups.weight.sum().between(.999999,1.000001).all())
        self.assertLessEqual(trades.groupby(['policy','year','rule','sector']).size().max(),2)

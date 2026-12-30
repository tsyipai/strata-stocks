"""Checks for the precommitted paper workflow and historical reproduction."""
from datetime import datetime
from pathlib import Path
import tempfile,unittest
from unittest.mock import patch
import numpy as np
import pandas as pd
from lab import forward
from lab.replay import choose,basket
from lab.features import D,R
from lab.prepare_paper import roster

class FrozenStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.px=pd.read_parquet(D/'quotes.parquet')
        cls.date='2025-12-30'

    def test_score_without_future_data(self):
        for date in ['2020-12-30','2021-12-30','2022-12-29','2023-12-28','2024-12-30','2025-12-30']:
            with self.subTest(date=date):self.verify_scores(date)

    def verify_scores(self,date):
        g=forward.panel_for(date,self.px.loc[:date])
        self.assertTrue(g.outcome_day.isna().all())
        self.assertNotIn('forward',g)
        self.assertNotIn('label',g)
        actual=forward.frozen_predictions(g)
        saved=pd.read_parquet(R/'scores.parquet')
        expected=saved.loc[saved.date==date].set_index('ticker').sort_index()
        pd.testing.assert_index_equal(actual.set_index('ticker').sort_index().index,expected.index)
        for k in [*forward.ALGORITHMS,'ensemble']:
            np.testing.assert_allclose(actual.set_index('ticker').sort_index()[k],expected[k],rtol=0,atol=1.e-7)
        picks=choose(actual,'ensemble')
        year=int(date[:4])+1
        archived=pd.read_csv(R/'picks.csv').query("model=='ensemble' and year==@year")
        self.assertEqual(picks.ticker.tolist(),archived.ticker.tolist())

    def test_reject_future_and_stale_prices(self):
        for day in ['2025-12-29','2025-12-31']:
            with self.assertRaises(ValueError):
                forward.panel_for(self.date,self.px.loc[:day])

    def test_lock_range_and_exclusive_file(self):
        for stamp in ['2026-12-30T16:14:59','2026-12-31T09:30:00','2027-01-01T12:00:00']:
            with self.assertRaises(ValueError):
                forward.window(datetime.fromisoformat(stamp).replace(tzinfo=forward.NY))
        forward.window(datetime(2026,12,30,16,15,tzinfo=forward.NY))
        with tempfile.TemporaryDirectory() as root:
            f=Path(root)/'lock.json'
            forward.write_lock(f,dict(year=2027))
            with self.assertRaises(FileExistsError):forward.write_lock(f,{})
            self.assertIn('2027',f.read_text())

    def test_checked_inputs_on_closed_market(self):
        self.assertEqual(set(roster().ticker),set(pd.read_csv(forward.INPUT/'roster.csv').ticker))
        fil=pd.read_csv(forward.INPUT/'financials.csv')
        self.assertLessEqual(fil.filing_date.dropna().max(),'2026-12-25')
        dates=pd.read_csv(forward.INPUT/'news.csv').news_date
        self.assertTrue((dates<forward.OBSERVED).all())
        # Synthetic test sessions only. No score or paper file is produced.
        t=self.px.tail(1)
        mock=pd.concat([self.px]+[t.set_axis([d]) for d in ['2026-12-28','2026-12-29',forward.SIGNAL]])
        for ticker in roster().ticker:
            if ticker not in mock:mock[ticker]=np.nan
        g=forward.panel_for(forward.SIGNAL,mock,True)
        self.assertGreaterEqual(len(g),450)
        self.assertFalse(g.outcome_day.notna().any())

    def test_cash_no_fees_and_partial_orders(self):
        px=pd.DataFrame(dict(A=[np.nan,10.],B=[10.,11.],SPY=[1.,1.1],QQQ=[1.,.95]),index=['2020-12-31','2021-01-04'])
        nav,errors=forward.marks(px,px.index[0],['A','B'])
        self.assertEqual(errors[0][0],'A')
        self.assertAlmostEqual(nav.paper.iloc[-1],10500/1.0005)
        self.assertAlmostEqual(nav.SPY.iloc[-1],11000)
        g=pd.DataFrame(dict(entry=px.index[0],ticker=['A']))
        account,_=basket(px,px.index,{2021:g})
        self.assertEqual(account.tolist(),[1.,1.])
        with self.assertRaises(ValueError):forward.marks(px,px.index[0],['A','A'])

    def test_reject_invalid_model(self):
        with patch.object(forward,'DIGEST','changed'),self.assertRaises(ValueError):
            forward.frozen_predictions(pd.DataFrame({'date':['2026-01-01'],'ticker':['AAPL']}))
if __name__=='__main__':unittest.main()

import json
import unittest
import pandas as pd
from prices import DATA, extend
from strategy import load
from paper import plan


class PaperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.px,cls.dow=load()
        cls.lock=json.loads((DATA/'frozen.json').read_text())

    def test_replay_without_execution_prices(self):
        for year, recorded in self.lock['periods'].items():
            result = plan(self.px.loc[:recorded['signal']],self.dow,self.lock['weights'],int(year))
            for key in ('signal','picks','leaders'):
                self.assertEqual(recorded[key],result[key])
            self.assertLess(result['signal'],result['trade'])

    def test_reject_early_signal(self):
        with self.assertRaisesRegex(ValueError,'2026-12-30'):
            plan(self.px.loc[:'2026-12-24'],self.dow,self.lock['weights'],2027)

    def test_anchor_adjustments(self):
        old = self.px.loc[:'2025-12-31',['IBM','SPY']]
        # Changing price units alone must not change the account.
        new = self.px.loc['2025-11-11':,['IBM','SPY','AAPL']].copy()
        new.IBM *= .5
        out = extend(old,new)
        pd.testing.assert_frame_equal(out[['IBM','SPY']],self.px[['IBM','SPY']])
        with self.assertRaises(ValueError):
            extend(old,new.loc['2026':])

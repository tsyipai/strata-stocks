"""Offline integration and boundary checks."""
from collections import Counter
from types import SimpleNamespace
import unittest

import pandas as pd

if __package__:
    from . import build, metrics
else:
    import build
    import metrics


def meta(filed, accepted=None, issuer='SEC:0000000001'):
    return SimpleNamespace(filed=filed, accepted=accepted or filed, issuer_id=issuer,form='10-Q')


class TestFinance(unittest.TestCase):
    def test_reconciliation(self):
        self.assertEqual(build.verify(),91021)

    def test_release(self):
        a = ['2020-05-01','A','10-Q',[]]
        b = ['2020-05-03','B','10-Q',[]]
        clock = {'A':meta(a[0],'2020-05-10'),'B':meta(b[0])}
        # A is stale when it finally appears. B is already visible then.
        self.assertEqual([r[1] for r in build.release(1,[a,b],clock,Counter())],['B'])
        # Changing a record that is still unavailable cannot remove A.
        clock['B'] = meta(b[0],'2020-05-15')
        self.assertEqual([r[0] for r in build.release(1,[a,b],clock,Counter())],
                         ['2020-05-10','2020-05-15'])
        self.assertEqual(build.release(2,[a,b],clock,Counter()),[])
        self.assertEqual(build.release(1,[a,b],{},Counter()),[])
        with self.assertRaisesRegex(ValueError,'future statement'):
            build.release(1,[a[:3]+[[['2020-06-30',0,'assets',0,5e8]]]],clock,Counter())

    def test_amendment_lag_and_expiration(self):
        # Amend the prior-year denominator after the first report.
        a = ['2020-05-01','A','10-Q',[['2019-03-31',1,'sales',0,100],
                                      ['2020-03-31',1,'sales',0,120],
                                      ['2018-09-30',0,'float',0,1e8]]]
        b = ['2020-05-15','B','10-Q/A',[['2019-03-31',1,'sales',0,80]]]
        def observations(rows):
            return metrics.screen(pd.DataFrame(dict(cik=1,**v) for v in metrics.events(rows)))
        members = pd.DataFrame(dict(cik=1,ticker='TEST',
            date=['2020-05-02','2020-05-03','2020-05-16','2020-05-17','2020-07-01','2020-11-01']))
        before = metrics.join_panel(members,observations([a]))
        after = metrics.join_panel(members,observations([a,b]))
        pd.testing.assert_frame_equal(before.head(3),after.head(3))
        self.assertTrue(pd.isna(after.f_sales_yoy.iloc[0]))
        self.assertAlmostEqual(after.f_sales_yoy.iloc[1],.2)
        self.assertAlmostEqual(after.f_sales_yoy.iloc[3],.5)
        self.assertTrue(pd.isna(after.float_date.iloc[4]))
        self.assertTrue(pd.isna(after.filing_date.iloc[5]))

    def test_fault_injection(self):
        m,e,s = build.sources()
        p = pd.read_parquet(build.HERE/'panel.parquet')
        bad = p.copy()
        bad.loc[0,'filing_date'] = bad.at[0,'date']
        with self.assertRaisesRegex(ValueError,'filing lag'):
            build.check_panel(bad,m,e,s)
        bad = p.copy()
        bad.loc[0,'sec_accepted'] = '2026-01-01'
        with self.assertRaisesRegex(ValueError,'sec_accepted'):
            build.check_panel(bad,m,e,s)
        bad = p.copy()
        bad.loc[0,'classification_date'] = bad.at[0,'date']
        with self.assertRaisesRegex(ValueError,'sector clock'):
            build.check_panel(bad,m,e,s)


if __name__ == '__main__':
    unittest.main()

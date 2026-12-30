"""Local invariants for the research-only overlays."""
import unittest
from types import SimpleNamespace

from evidence.repairs import (pd, np, HERE, D, R, K, RESEARCH_SNAPSHOT, release,
                              apply_fundamentals, research_outcomes)


class TestEvidence(unittest.TestCase):
    def test_lag_uses_last_public_date_and_avoids_stale_overwrite(self):
        rows=[['2019-01-03','0000001234-19-000001','10-Q',[]],
              ['2019-02-15','0000001234-19-000002','10-Q',[]]]
        first,second=[r[1] for r in rows]
        clock={first:SimpleNamespace(issuer_id='A',filed='2019-01-04',accepted='2019-02-16'),
               second:SimpleNamespace(issuer_id='A',filed='2019-02-17',accepted='2019-02-15')}
        old,new=release(rows,'A',clock)
        self.assertEqual(old[0]['rule'],'superseded')
        self.assertEqual(new[0]['rule'],'delay')
        self.assertEqual(new[1][0],'2019-02-17')
        self.assertEqual(release(rows,'B',clock)[0][0]['rule'],'review_primary_cik')

    def test_late_salesforce_accession_absent_and_stale_record_stays_missing(self):
        f=pd.read_csv(D/'fundamentals.csv.gz')
        subset=f[f.ticker.isin(['PCLN','CRM','AAPL'])].sample(frac=1,random_state=71)
        before=subset.copy()
        for method in ['corrected','confirmed']:
            repaired=apply_fundamentals(subset,method)
            pd.testing.assert_frame_equal(subset,before)
            pd.testing.assert_frame_equal(subset[K],repaired[K])
            old=repaired[repaired.date<'2022-02-26']
            self.assertFalse(old.accession.isin(['0001108524-22-000007','0001108524-22-000008']).any())
            p=old[old.ticker.eq('PCLN')&old.date.eq('2015-07-30')]
            self.assertEqual(len(p),1)
            self.assertTrue(p.filter(regex='^(f_|v_)').isna().all().all())

    def test_zero_in_sample_recoveries_then_release_only_supported_rows(self):
        base=pd.read_parquet(R/'outcomes.parquet')
        pd.testing.assert_frame_equal(base,research_outcomes(base,RESEARCH_SNAPSHOT))
        later=research_outcomes(base,'2026-12-28')
        additions=later[later.status=='research_supplement']
        self.assertEqual(additions.groupby('ticker').size().to_dict(),{'DISH':12,'PARA':1,'WBD':2})
        self.assertTrue(additions.available.eq(RESEARCH_SNAPSHOT).all())
        self.assertTrue(additions.loss.notna().all())
        self.assertTrue(additions.end.lt(additions.available).all())
        pd.testing.assert_frame_equal(base.loc[base.total.notna()],later.loc[base.total.notna()])

    def test_population_reconciles_and_daily_accounts_balance(self):
        monthly=pd.read_csv(HERE/'monthly.csv')
        self.assertEqual(len(monthly),204)
        self.assertTrue((monthly.unresolved+monthly.measured).eq(monthly.mature).all())
        self.assertEqual(monthly.release_conflicts.sum(),10)
        releases=pd.read_csv(HERE/'cohorts.csv')
        self.assertTrue((releases.latest_available<releases.cutoff).all())
        self.assertTrue(releases.admitted_supplements.eq(0).all())
        accounts=pd.read_csv(HERE/'account_checks.csv')
        self.assertEqual(len(accounts),30)
        self.assertTrue(accounts.picks.between(1,20).all())
        self.assertFalse((~np.isfinite(accounts.max_error_usd)).any())
        self.assertLess(accounts.max_error_usd.max(),1e-6)

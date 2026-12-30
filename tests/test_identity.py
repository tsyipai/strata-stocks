import unittest
import pandas as pd
from lab.identity import DATA,PAPER,identity


class IdentityTests(unittest.TestCase):
    def test_full_archive(self):
        frame = pd.read_csv(DATA/'identity.csv.gz')
        self.assertFalse(frame.duplicated(['date','security_id']).any())
        self.assertFalse(frame.duplicated(['date','ticker']).any())
        self.assertTrue(frame.identity_status.isin(['sec','fdic']).all())
        self.assertEqual(len(frame),len(pd.read_csv(DATA/'members.csv'))+len(pd.read_csv(PAPER)))
        days = (pd.to_datetime(frame.date)-pd.to_datetime(frame.classification_date)).dt.days
        self.assertGreaterEqual(days.min(),2)
        self.assertLessEqual(days[frame.identity_status=='sec'].max(),550)
        self.assertTrue((frame.classification_date.isna()==frame.historical_sector.eq('Unknown')).all())
        self.assertFalse(frame.loc[frame.date=='2026-12-27','classification_date'].isna().any())

    def test_class_and_renames(self):
        src = pd.DataFrame({'date':['2014-03-28','2014-04-29','2014-04-29',
                                    '2016-11-29','2016-12-29','2016-12-29'],
                            'ticker':['GOOG','GOOG','GOOGL','UA','UA','UAA'],
                            'sector':['fake']*6},index=[8,3,3,4,7,6])
        result = identity(src)
        pd.testing.assert_frame_equal(result[src.columns],src)
        for i in (0,3):
            self.assertEqual(result.issuer_id.iloc[i],result.issuer_id.iloc[i+1])
            self.assertEqual(result.security_id.iloc[i],result.security_id.iloc[i+2])
            self.assertNotEqual(result.security_id.iloc[i],result.security_id.iloc[i+1])
        self.assertFalse(result.historical_sector.eq('fake').any())

    def test_temporal_cutoff(self):
        s = identity(pd.DataFrame({'date':['2026-11-03','2026-11-04','2026-12-30'],
                                   'ticker':['XOM','XOM','VYLR']}))
        self.assertEqual(s.historical_sector.tolist(),['Unknown','Energy','Consumer nondurables'])
        self.assertEqual(s.classification_date.iloc[1],'2026-11-02')
        self.assertLess(s.classification_date.iloc[2],'2026-12-27')

    def test_unknown_and_conflict(self):
        src = pd.DataFrame({'date':['2015-01-29'],'ticker':['UNMAPPED']})
        self.assertEqual(identity(src).identity_status.iloc[0],'unmapped')
        with self.assertRaisesRegex(ValueError,'CIK'):
            identity(src.assign(ticker='AAPL',cik='123'))

    def test_no_bank_collision(self):
        s = identity(pd.DataFrame({'date':['2022-06-29']*2,'ticker':['FRC','SBNY'],'cik':[0,0]}))
        self.assertEqual(s.issuer_id.tolist(),['FDIC:59017','FDIC:57053'])
        self.assertTrue(s.historical_sic.isna().all())
        self.assertTrue(s.historical_sector.eq('Finance').all())

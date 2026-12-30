"""Synthetic options feed and lag tests. Run from folio."""
import unittest
import math
import pandas as pd
from .build import extract,features,checked_dates

class OptionsTests(unittest.TestCase):
    def test_aggregate_by_underlying(self):
        raw=b"""Trade Date,Options Class,Underlying,Product Type,Exchange,Volume
2024/11/01,BRKB,BRK.B,S,CBOE,40
2024/11/04,2BRKB,BRK.B,S,CBOE,30
2024/11/04,ABCD,BRK.B,I,CBOE,500
2024/11/04,NEW,NA,S,CBOE,2
"""
        totals,days,n=extract(raw,'2024-11')
        self.assertEqual(n,3)
        self.assertEqual(totals['2024-11','BRK.B'],70)
        self.assertEqual(totals['2024-11','NA'],2)
        self.assertEqual(days,['2024-11-01','2024-11-04'])
        for altered in (raw.replace(b'40',b'-1'),raw.replace(b'S,CBOE',b'S,BOX'),raw.replace(b'11/01',b'12/01'),
                        raw+raw.splitlines(keepends=True)[1]):
            with self.assertRaises(ValueError):extract(altered,'2024-11')

    def fixture(self):
        stamps=pd.period_range('2020-01',periods=8,freq='M').astype('str')
        cal=pd.DataFrame({'first':[s+'-02' for s in stamps],'last':[s+'-27' for s in stamps],
                          'sessions':[20]*8},index=stamps)
        d=pd.DataFrame([dict(ticker='X',month='2020-07',date='2020-08-28',start_date='2019-12-01',security='SEC:1:COMMON')])
        index=pd.MultiIndex.from_product([stamps,['X']],names=['month','ticker'])
        volume=pd.Series([20]*6+[60,99999999],index=index)
        ids=pd.DataFrame([dict(ticker='X',start='2019-12-01',end='',issuer_id='SEC:1')])
        return d,cal,volume,ids

    def test_no_current_month_or_future(self):
        d,cal,v,ids=self.fixture()
        result=features(d,checked_dates(v,cal,ids),cal)
        self.assertAlmostEqual(result.options_log_adv[0],math.log(4))
        self.assertAlmostEqual(result.options_surge[0],math.log(2))
        v.iloc[-1]=123
        pd.testing.assert_frame_equal(result,features(d,checked_dates(v,cal,ids),cal))
        v.iloc[0]=0
        self.assertTrue(features(d,checked_dates(v,cal,ids),cal).options_surge.isna().all())

    def test_membership_and_identity(self):
        d,cal,v,ids=self.fixture()
        d['start_date']='2020-07-15'
        row=features(d,checked_dates(v,cal,ids),cal).iloc[0]
        self.assertEqual(row.options_status,'pre-membership')
        self.assertTrue(pd.isna(row.options_log_adv))
        d['start_date']='2019-11-30'
        ids['issuer_id']='SEC:2'
        row=features(d,checked_dates(v,cal,ids),cal).iloc[0]
        self.assertEqual(row.options_status,'security transition')
        self.assertTrue(pd.isna(row.options_surge))
        ids['end']='2020-07-14'
        self.assertTrue(features(d,checked_dates(v,cal,ids),cal).options_volume.isna().all())

    def test_share_class_switch(self):
        d,cal,v,ids=self.fixture()
        d=d.replace({'X':'GOOG','2020-08-28':'2014-05-28','2020-07':'2014-04','2019-12-01':'2010-01-01'})
        ids=ids.replace({'X':'GOOG','2019-12-01':'2010-01-01'})
        cal.index=pd.period_range('2013-10',periods=8,freq='M').astype('str')
        cal['first']=[s+'-01' for s in cal.index]
        cal['last']=[s+'-28' for s in cal.index]
        v.index=pd.MultiIndex.from_product([cal.index,['GOOG']],names=['month','ticker'])
        self.assertTrue(features(d,checked_dates(v,cal,ids),cal).options_volume.isna().all())

    def test_reject_early_decision(self):
        d,cal,v,ids=self.fixture()
        d['date']='2020-08-01'
        with self.assertRaisesRegex(ValueError,'Incomplete period lag'):
            features(d,checked_dates(v,cal,ids),cal)

    def test_no_forward_fill(self):
        d,cal,v,ids=self.fixture()
        missing=v.drop(index=[('2020-07','X')])
        row=features(d,checked_dates(missing,cal,ids),cal).iloc[0]
        self.assertEqual(row.options_status,'unmatched')
        self.assertTrue(pd.isna(row.options_volume) and pd.isna(row.options_surge))
        missing=v.drop(index=[('2020-03','X')])
        row=features(d,checked_dates(missing,cal,ids),cal).iloc[0]
        self.assertEqual(row.options_status,'observed')
        self.assertTrue(pd.isna(row.options_surge))

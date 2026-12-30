"""Offline accounting tests for SEC point-in-time records."""
import unittest

import numpy as np
import pandas as pd

from lab.fundamentals import DATA, events, join_panel, map_ciks, reduce_company


class FilingTiming(unittest.TestCase):
    @staticmethod
    def sources():
        rows = []
        for stamp, form, value in [('2021-02-11','10-K',15),('2021-04-15','10-K/A',30)]:
            rows.append(dict(filed=stamp,form=form,accn='filing-'+stamp,start='2020-01-01',
                             end='2020-12-31',val=value))
        raw = {'facts':{'us-gaap':{
            'NetIncomeLoss':{'units':{'USD':rows}},
            'Assets':{'units':{'USD':[dict(filed='2021-02-11',form='10-K',accn='filing-2021-02-11',
                                           end='2020-12-31',val=100)]}}
        }}}
        return raw

    def test_accounting_end_is_not_availability_and_amendment_cannot_reach_back(self):
        raw=self.sources()
        dates=['2020-12-31','2021-02-11','2021-02-12','2021-02-16','2021-04-15','2021-04-20','2021-10-20']
        members=pd.DataFrame({'ticker':'TEST','date':dates})
        ids=pd.DataFrame([dict(ticker='TEST',start='2020-01-01',end='',cik=1)])
        def panel():
            obs=pd.DataFrame(events(reduce_company(raw))).assign(cik=1)
            return join_panel(members,ids,obs)
        out=panel()
        self.assertTrue(out.f_roa.iloc[:3].isna().all())
        self.assertEqual(out.f_roa.iloc[3:6].tolist(),[.15,.15,.3])
        self.assertTrue(pd.isna(out.f_roa.iloc[-1])) # stale balance
        raw['facts']['us-gaap']['NetIncomeLoss']['units']['USD'][1]['val']=5
        pd.testing.assert_frame_equal(out.iloc[:5],panel().iloc[:5])

    def test_only_eligible_forms_and_known_periods(self):
        raw=self.sources()
        income=raw['facts']['us-gaap']['NetIncomeLoss']['units']['USD']
        income.extend([dict(income[0],form='8-K',val=123),
                       dict(income[0],end='2021-12-31',start='2021-01-01',val=999)])
        result=list(events(reduce_company(raw)))
        self.assertEqual([r['f_roa'] for r in result],[.15,.30])

    def test_ttm_and_quarter_growth(self):
        # 2021 Q2 YTD + FY2020 - Q2 2020 YTD. Direct quarters for growth.
        facts=[['2021-07-20','a','10-Q',[
            ['2020-03-31',1,'income',0,1],['2020-06-30',1,'income',0,3],
            ['2020-06-30',2,'income',0,4],['2020-12-31',4,'income',0,16],
            ['2021-03-31',1,'income',0,2],['2021-06-30',1,'income',0,3],
            ['2021-06-30',2,'income',0,5],['2021-06-30',0,'assets',0,100],
            ['2020-06-30',0,'float',0,200]]]]
        e=next(events(facts))
        self.assertAlmostEqual(e['f_roa'],.17)
        self.assertAlmostEqual(e['f_earnings_yoy'],0)
        self.assertAlmostEqual(e['f_earnings_accel'],-2/3)
        self.assertAlmostEqual(e['v_earnings_float'],17/200)

    def test_ticker_reuse_uses_half_open_intervals(self):
        members=pd.DataFrame({'ticker':'DD','date':['2017-07-01','2018-01-02','2020-01-02']})
        keys=map_ciks(members,pd.read_csv(DATA/'fund_ids.csv'))
        self.assertEqual(keys.cik.tolist(),[30554,0,1666700])

    def test_reject_unsorted_events_and_ambiguous_ticker_mapping(self):
        normalized=reduce_company(self.sources())
        with self.assertRaisesRegex(ValueError,'Unsorted'):
            list(events(normalized[::-1]))
        members=pd.DataFrame({'ticker':['TEST'],'date':['2022-01-01']})
        ambiguous=pd.DataFrame([dict(ticker='TEST',start='2020-01-01',end='',cik=n) for n in (1,2)])
        with self.assertRaisesRegex(ValueError,'Overlapping'):
            map_ciks(members,ambiguous)

    def test_old_float_does_not_make_statement_stale(self):
        facts=[['2021-07-20','a','10-Q',[
            ['2021-06-30',0,'assets',0,100],['2021-06-30',0,'liabilities',0,20],
            ['2018-06-30',0,'float',0,200],['2021-06-30',0,'equity',0,80]]]]
        ids=pd.DataFrame([dict(ticker='TEST',start='2020-01-01',end='',cik=1)])
        members=pd.DataFrame({'ticker':['TEST'],'date':['2021-07-30']})
        obs=pd.DataFrame(events(facts)).assign(cik=1)
        row=join_panel(members,ids,obs).iloc[0]
        self.assertTrue(pd.isna(row.v_book_float))
        self.assertAlmostEqual(row.f_leverage,.20)

    def test_complete_monthly_membership_and_no_lookahead(self):
        panel=pd.read_csv(DATA/'fundamentals.csv.gz')
        members=pd.read_csv(DATA/'members.csv')
        keys=['date','ticker']
        empty=panel.filing_date.isna()
        self.assertFalse(panel.duplicated(keys).any())
        self.assertEqual(len(panel),len(members))
        self.assertEqual(len(panel.merge(members[keys],on=keys)),len(panel))
        present=panel[~empty]
        self.assertTrue(((pd.to_datetime(present.date)-pd.to_datetime(present.filing_date)).dt.days>=2).all())
        self.assertTrue((present.period_end<=present.filing_date).all())
        inds=[c for c in panel if c.startswith(('f_','v_'))]
        self.assertFalse(np.isinf(panel[inds]).any().any())
        self.assertTrue(panel.loc[empty,inds].isna().all().all())
        apple=panel[(panel.ticker=='AAPL')&(panel.date=='2025-12-30')].iloc[0]
        self.assertEqual(apple.accession,'0000320193-25-000079')
        self.assertEqual(apple.filing_date,'2025-10-31')
        self.assertEqual(apple.float_date,'2025-03-28')
        self.assertAlmostEqual(apple.f_roa,112010/359241)
        self.assertAlmostEqual(apple.v_earnings_float,112010/3253431)

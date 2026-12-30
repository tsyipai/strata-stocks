"""Synthetic accounting fixtures. They never enter a ledger or export."""
import unittest
from .publish import months,stats,contributions

class Reports(unittest.TestCase):
    def test_balances_contributions_and_sale(self):
        def row(date,mark,trade,value,fee):
            return dict(date=date,accounts={'B':dict(holdings={'TEST':dict(value=mark)} if mark else {},
                    trades={'TEST':trade},value=value,charged=fee)})
        raw=dict(history=[row('2026-12-31',9900,9900,9990,10),
                          row('2027-01-28',10000,0,10090,0),
                          row('2027-01-29',0,-10100,10180,10)])
        pnl,monthly=contributions(raw,'B')
        self.assertEqual(pnl,[dict(ticker='TEST',pnl=200)])
        self.assertEqual([m['fees'] for m in monthly],[10,10])
        self.assertEqual(monthly[0]['attribution'][0]['pnl'],0)
        self.assertEqual(monthly[1]['attribution'][0]['pnl'],200)
        raw['history'][1]['accounts']['B']['value']+=.01
        with self.assertRaises(ValueError):contributions(raw,'B')

    def test_comparisons_require_aligned_dates(self):
        def item(key,closing):
            rows=[dict(date='2026-12-31',value=10000)]
            if closing:rows.append(dict(date='2027-01-29',value=closing))
            return dict(id=key,history=rows)
        accounts=[item('H',10200),item('I',10100),item('J',10300),item('F',10100),item('A',None)]
        reports=months(accounts,{},'2027-01-29')
        self.assertEqual(len(reports),2)
        self.assertTrue(reports[1]['closed'])
        self.assertAlmostEqual(reports[1]['spread'],.01)
        self.assertAlmostEqual(reports[1]['jVsSpy'],.02)
        self.assertIsNone(reports[1]['rows'][-1]['net'])
        accounts[0]['history'].pop()
        self.assertIsNone(months(accounts,{},'2027-01-29')[-1]['spread'])
        self.assertFalse(months(accounts,{},'2027-01-28')[-1]['closed'])
        self.assertEqual(months(accounts,{},'2026-12-30'),[])

    def test_monthly_bad_fees(self):
        accounts=[dict(id=k,history=[dict(date='2026-12-31',value=9990)],
              monthly=[dict(month='2026-12',through='2026-12-31',fees=9)]) for k in 'FHIJ']
        with self.assertRaises(ValueError):months(accounts,{},'2026-12-31')

    def test_wilson(self):
        x=stats([.05]*9+[.03]*6,[.03]*15,'test')
        self.assertEqual(x['wins'],9)
        self.assertAlmostEqual(x['lo'],.3575,3)
        self.assertAlmostEqual(x['hi'],.8018,3)
        self.assertAlmostEqual(x['cagr'],(1.05**9*1.03**6)**(1/15)-1)

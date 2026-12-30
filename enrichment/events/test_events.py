import unittest
from datetime import date,timedelta
import pandas as pd
from .parse import parse_submissions,link
from .build import panel

def batch(items='2.02,9.01'):
    return dict(form=['8-K','8-K/A','10-Q'],
                filingDate=['2020-01-01']*3,
                acceptanceDateTime=['2020-01-02T00:15:00.000Z']*3,
                accessionNumber=['0000000001-20-100000','0000000001-20-100001','0000000001-20-100002'],
                items=[items]*3,primaryDocument=['earnings.htm']*3)

class Clocks(unittest.TestCase):
    def test_current_and_historical_payloads(self):
        chunk=batch()
        full=dict(cik='1',filings=dict(recent=chunk))
        self.assertEqual(parse_submissions(1,full),parse_submissions(1,chunk))
        event,=parse_submissions(1,full)
        self.assertEqual(event['available'],'2020-01-05')
        self.assertTrue(event['earnings'])
        self.assertIn('000000000120100000',link(1,event['accession']))
        self.assertEqual(parse_submissions(1,chunk,end='2019-12-31'),[])
        with self.assertRaises(ValueError):parse_submissions(2,full)

    def test_bad_accession_clock_or_lengths(self):
        for field,value in [('accessionNumber','../unsafe'),('acceptanceDateTime','2020-01-01T01:03:00'),('items','2.020')]:
            raw=batch()
            raw[field][0]=value
            with self.assertRaises(ValueError):parse_submissions(1,raw)
        raw=batch()
        raw['form'].pop()
        with self.assertRaises(ValueError):parse_submissions(1,raw)
        raw=batch()
        raw['acceptanceDateTime'][0]='2019-12-31T20:30:00Z'
        self.assertEqual(parse_submissions(1,raw)[0]['available'],'2020-01-04')

    def test_exact_items_and_flags(self):
        e,=parse_submissions(1,batch('2.01,2.03,4.02,7.01,5.02'))
        self.assertFalse(e['earnings'])
        self.assertTrue(all(e[k] for k in ['transaction','financing','risk','regfd','leadership']))
        e,=parse_submissions(1,batch('1.01,1.02,9.01'))
        self.assertTrue(e['agreement'])
        self.assertFalse(e['earnings'])

    def test_availability_and_window_edges(self):
        e,=parse_submissions(1,batch())
        ledger=pd.DataFrame([dict(e,usable=True)])
        dates=[(date(2020,1,5)+timedelta(days=n)).isoformat() for n in [-1,0,29,30,89,90,179,180]]
        d=pd.DataFrame(dict(date=dates,cik=1,ticker='A'))
        z=panel(d,ledger)
        self.assertEqual(z.e_earnings30.tolist(),[0,1,1,0,0,0,0,0])
        self.assertEqual(z.e_earnings90.tolist(),[0,1,1,1,1,0,0,0])
        self.assertEqual(z.e_earnings180.tolist(),[0,1,1,1,1,1,1,0])
        self.assertEqual(z.e_earnings_age.dropna().tolist(),[3,32,33,92,93,182])
        self.assertTrue(pd.isna(z.e_earnings_accession.iloc[0]))

    def test_issuer_classes_and_missing(self):
        e,=parse_submissions(1,batch())
        ledger=pd.DataFrame([dict(e,usable=True),dict(e,cik=2,usable=False)])
        d=pd.DataFrame(dict(date='2020-01-05',cik=[1,1,2,0,3],ticker=['A','A.B','B','C','D']))
        z=panel(d,ledger)
        self.assertEqual(z.e_available.tolist(),[1,1,0,0,1])
        self.assertEqual(z.e_earnings30.isna().tolist(),[False,False,True,True,False])
        self.assertEqual(z.e_earnings30.dropna().tolist(),[1,1,0])

if __name__=='__main__':unittest.main()

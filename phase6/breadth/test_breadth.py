import unittest
from .check import verify
from .source import NAMES,parse

def fixture(rows):
    header='This file was created using the 202610 CRSP database.\n'
    return header+'Average Value Weighted Returns -- Daily\n,'+NAMES+'\n'+rows+'\n\nAverage Equal Weighted Returns -- Daily\n,'+NAMES+'\n19871019,'+','.join(['99.00']*12)

class Breadth(unittest.TestCase):
    def test_verified_history(self):
        out=verify()
        self.assertEqual(out['daily'],16610)
        self.assertEqual(out['industryMonths'],9504)
        self.assertEqual(out['gapsOver20Bp'],43)

    def test_weighting_units_and_cutoff(self):
        dates,body=parse(fixture('19871019,'+','.join(['-16.60']*12)+'\n20260102,'+','.join(['5.00']*12)),'daily')
        self.assertEqual(dates,['1987-10-19'])
        self.assertEqual(body.decode().splitlines()[1],'1987-10-19,'+','.join(['-0.1660']*12))

    def test_sentinels(self):
        for x in ['-99.99','-999','-999.00','NA','']:
            with self.assertRaises(ValueError):
                parse(fixture('19990104,'+','.join([x]*12)),'daily')

    def test_duplicate_dates(self):
        line='19871019,'+','.join(['1.00']*12)
        with self.assertRaises(ValueError):
            parse(fixture(line+'\n'+line),'daily')

    def test_future_changes(self):
        first='19871019,'+','.join(['1.00']*12)
        for val in ['1.00','-20.00']:
            _,body=parse(fixture(first+'\n19871020,'+','.join([val]*12)),'daily')
            self.assertEqual(body.decode().splitlines()[1],'1987-10-19,'+','.join(['0.0100']*12))

if __name__=='__main__':
    unittest.main()

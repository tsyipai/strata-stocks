import unittest
from datetime import datetime
from .parse import H1,H2,parse,extract
from .fetch import url
from .live import session

class Finra(unittest.TestCase):
    def test_calendar(self):
        self.assertEqual(session(datetime.fromisoformat('2026-12-28T18:14:59-05:00')),'2026-12-24')
        self.assertEqual(session(datetime.fromisoformat('2026-12-28T18:15:00-05:00')),'2026-12-28')
        with self.assertRaises(ValueError):url('CNMS','2018-07-31')
    def test_layout(self):
        r=(H1+'\n20101229|A|1|2|Q\n1\n').encode()
        self.assertEqual(parse(r,'FNSQ','2010-12-29')['A'],(1.,2.,None,'Q'))
    def test_volume(self):
        r=(H2+'\n20261224|BRK/B|4.5|1|9|Q,N\n1\n').encode()
        a,b=extract(r,'CNMS','2026-12-24',['BRK.B','A'])
        self.assertEqual(a['ratio'],.5)
        self.assertIsNone(b['ratio'])
    def test_damage(self):
        s=H2+'\n20261224|A|4|1|9|Q\n1\n'
        for a,b in [('20261224','20261223'),('|4|','|14|'),('|1|','|6|'),('Q','O'),('\n1\n','\n2\n')]:
            with self.assertRaises(ValueError):parse(s.replace(a,b).encode(),'CNMS','2026-12-24')

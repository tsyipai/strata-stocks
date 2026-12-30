"""Prevent raw ledger content from entering public status."""
import unittest

from .website import status


def desk():
    return dict(through=None,due='2027-01-15',feed={'text':'discard'},accounts=[
        dict(id=i,status='pending',verified=True,holdings=[],history=[],signal='discard')
        for i in 'ABCDEFGHIJ'],mandates=[
        '467264f6f92cd958eb6dc95dbd4e5ea6ecb56708064d140d3d945f552165e511',
        'b8114c8bf7406de9f4ee845e2e1c45eacbba8ed44049cab2eef75792a3310124'])


class StatusTest(unittest.TestCase):
    def test_export(self):
        x=desk()
        x['accounts'][1].update(status='live',history=[dict(date=x['due'],value=10340,ticker='discard')])
        result=status(x)
        self.assertEqual(set(result),{'through','accounts'})
        self.assertEqual(result['accounts'][1],[x['due'],.034,'live'])
        self.assertEqual(result['accounts'][0],[None,None,'pending'])
        self.assertNotIn('discard',str(result))

    def test_integrity(self):
        for change in [dict(verified=False),dict(status='<raw>'),dict(id='Q'),dict(holdings=[{}]*21),
                       dict(history=[dict(date='2027-01-18',value=12500)]),
                       dict(history=[dict(date='2027-01-12',value=float('nan'))])]:
            x=desk()
            x['accounts'][0].update(**change)
            with self.assertRaises(ValueError):
                status(x)
        x=desk()
        x['mandates'][0]='wrong'
        with self.assertRaises(ValueError):
            status(x)

from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import pandas as pd
from . import run,book
from .test_signals import example


class ForwardTests(TestCase):
    def test_unpriced(self):
        tape=pd.DataFrame(dict(X=[100.,None,110.],Y=[None,10.,11.]),index=['a','b','c'])
        start=book.step('B',book.empty(),tape,'a',[dict(ticker='X',weight=.5),dict(ticker='Y',weight=.5)])
        self.assertAlmostEqual(start['value'],10000/1.0005)
        self.assertTrue(start['warnings'])
        missed=book.step('B',start,tape,'b',[])
        self.assertEqual(missed['value'],start['value'])
        self.assertTrue(missed['warnings'])
        exit=book.step('B',missed,tape,'c',[])
        self.assertAlmostEqual(exit['cash'],start['value']*(.5+.55*.999))

    def test_paper_lifecycle(self):
        with TemporaryDirectory() as tmp:
            dest=Path(tmp)
            self.clock=datetime.fromisoformat('2026-12-28T08:00:00-05:00')
            with patch.multiple(run,DEST=dest,PIN=dest/'mandate.json',now=lambda:self.clock,
                                original_check=lambda:None),patch.object(run.signals,'ranking',return_value=example()),\
                patch.object(run.signals,'universe',return_value=list(example().ticker)),\
                patch.object(run.prices,'fetch',side_effect=self.quotes):
                run.seal()
                data=run.audit()
                self.assertIsNone(run.select(data))
                self.assertIsNone(run.mark(data))
                with self.assertRaises(ValueError):run.seal()
                schedule=run.dates()
                for signal,d in schedule.items():
                    self.clock=datetime.fromisoformat(signal+'T19:40:00-05:00')
                    self.assertTrue(run.select(run.audit()))
                    self.assertIsNone(run.select(run.audit()))
                    self.clock=datetime.fromisoformat(d['entry']+'T20:00:00-05:00')
                    run.mark(run.audit())
                self.clock=datetime.fromisoformat('2027-12-31T20:30:00-05:00')
                run.mark(run.audit())
                data=run.audit()
                self.assertIsNone(run.mark(data))
                self.assertEqual(len(data['signals']),12)
                self.assertEqual(len(data['history']),len(run.prices.sessions(book.START,book.END)))
                self.assertAlmostEqual(data['history'][-1]['accounts']['B']['value'],10000/1.001)
                self.assertAlmostEqual(data['history'][-1]['accounts']['G']['value'],10000)
                self.assertTrue(all(a['status']=='complete' for a in run.view(data)['accounts'][1:]))
                (next((dest/'evidence').glob('*/fixture'))).write_text('tampered')
                with self.assertRaises(ValueError):run.audit()

    def quotes(self,names,start,end,folder,**kwargs):
        (folder/'fixture').write_text('synthetic')
        return pd.DataFrame(100.,index=run.prices.sessions(start,end),columns=names)


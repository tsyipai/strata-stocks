"""Offline tests. All decisions and daily data below are synthetic and temporary."""
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from lab import target_paper as tp


class TargetPaper(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.clock = datetime(2026, 12, 27, 14, tzinfo=tp.NY)
        self.pins = {'example': 'frozen'}
        self.names = [f'X{i}' for i in range(14)]
        self.names_and_market = self.names + tp.forward.MACRO
        self.panel = pd.DataFrame({'ticker': self.names, 'date':tp.SIGNAL, 'entry':tp.ENTRY,
                                   'outcome_day':None})
        self.scores = pd.DataFrame(dict(ticker=self.names, issuer_id=self.names,
                                         security_id=self.names, sector=[str(i//2) for i in range(14)],
                                         beat_prob=.51, upside=.02, downside=.24, score=71.,
                                         selected_rank=list(range(1,13))+[np.nan]*2))
        self.iteration = 0
        for target in [patch.object(tp, 'DEST', self.root),
                       patch.object(tp, 'ELSEWHERE', [self.root/'other.json']),
                       patch.object(tp, 'now', lambda:self.clock),
                       patch.object(tp, 'pinned', lambda:self.pins.copy()),
                       patch.object(tp, 'sources', lambda:self.names),
                       patch.object(tp.forward, 'refreshed', self.refresh),
                       patch.object(tp.forward, 'panel_for', return_value=self.panel),
                       patch.object(tp, 'forecast', return_value=self.scores)]:
            target.start()
            self.addCleanup(target.stop)

    def refresh(self, folder, names, through):
        self.iteration += 1
        run = folder/str(self.iteration)
        (run/'yahoo').mkdir(parents=True)
        for t in names:
            (run/'yahoo'/(t+'.json')).write_text('{}')
        days = ['2026-12-24','2026-12-28','2026-12-29',tp.SIGNAL,tp.ENTRY,'2027-01-04']
        data = pd.DataFrame(100., index=days, columns=names)
        data.loc[days[-1], self.names[:12]] = 110.
        data.loc[days[-1], 'SPY'] = 105.
        data = data.loc[:through]
        data.to_parquet(run/'close.parquet')
        return data,run

    def ready(self):
        tp.seal()
        self.clock = datetime(2026, 12, 30, 16, 15, tzinfo=tp.NY)

    def test_closed_windows_and_immutable_manifest(self):
        with self.assertRaises(ValueError):
            tp.record()
        tp.seal()
        with self.assertRaises(FileExistsError):
            tp.seal()
        self.pins['example']='modified'
        with self.assertRaises(ValueError):
            tp.check()
        self.clock = datetime(2026,12,31,9,30,tzinfo=tp.NY)
        with self.assertRaises(ValueError):
            tp.record()
        with self.assertRaises(ValueError):
            tp.seal()
        self.assertFalse((self.root/'2027.json').exists())
        self.assertEqual(self.iteration,0)

    def test_pre_entry_and_mark(self):
        self.ready()
        card=tp.record()
        self.assertEqual(len(card['picks']),12)
        self.assertAlmostEqual(sum(p['weight'] for p in card['picks']),1)
        with self.assertRaises(FileExistsError):
            tp.record()
        self.clock = datetime(2026,12,31,16,14,tzinfo=tp.NY)
        with self.assertRaises(ValueError):
            tp.mark()
        self.clock = datetime(2026,12,31,16,15,tzinfo=tp.NY)
        first=tp.mark()
        self.assertAlmostEqual(first['values']['paper'],10000/1.001)
        with self.assertRaises(FileExistsError):
            tp.mark()
        self.clock = datetime(2027,1,4,17,tzinfo=tp.NY)
        second=tp.mark()
        self.assertEqual(second['previous_sha256'], first['sha256'])
        self.assertAlmostEqual(second['returns']['SPY'],.05)
        self.assertAlmostEqual(second['returns']['paper'],1.10/1.001-1)
        self.assertEqual(tp.check()['latest'],'2027-01-04')
        (self.root/'evidence/1/close.parquet').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'Evidence changed'):
            tp.check()

    def test_no_second_basket_or_future_features(self):
        self.ready()
        existing=self.root/'other.json'
        existing.touch()
        with self.assertRaises(FileExistsError):
            tp.record()
        existing.unlink()
        self.panel['forward']=.25
        with self.assertRaisesRegex(ValueError,'observation'):
            tp.record()
        self.assertFalse((self.root/'2027.json').exists())

    def test_clock_expiry_during_scoring(self):
        self.ready()
        def late(panel):
            self.clock = datetime(2026,12,31,9,30,tzinfo=tp.NY)
            return self.scores
        with patch.object(tp,'forecast',late),self.assertRaises(ValueError):
            tp.record()
        self.assertFalse((self.root/'2027.json').exists())

    def test_invalid_selections(self):
        for key, value in [('selected_rank', 3), ('beat_prob', 1.5), ('issuer_id','X5'),
                           ('downside',-.3), ('upside',np.nan), ('sector','3')]:
            with self.subTest(key=key):
                altered=self.scores.copy()
                altered.at[0,key]=value
                with self.assertRaises(ValueError):
                    tp.selections(altered)


class Snapshot(unittest.TestCase):
    def test_archived_snapshot_dates(self):
        self.assertGreater(len(tp.sources()),450)


if __name__=='__main__':
    unittest.main()

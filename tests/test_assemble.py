"""Refresh regression tests use local prices and isolated temporary outputs."""
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

import assemble as refresh
from strategy import load


class RefreshTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prices, dow = load()
        cls.prices = prices.loc[:'2026-12-24']
        cls.dow = dow.loc[dow.year <= 2025]

    def test_missing_sessions_or_year_end(self):
        days = self.prices.index
        with self.assertRaisesRegex(ValueError, 'December 31'):
            refresh.check_dates(days.drop('2025-12-31'))
        with self.assertRaisesRegex(ValueError, '2014'):
            refresh.check_dates(days.drop('2014-09-04'))
        with self.assertRaisesRegex(ValueError, 'Previously verified'):
            refresh.check_dates(days[:-1], days)
        with self.assertRaisesRegex(ValueError, 'Previously verified'):
            refresh.check_dates(days.drop('2026-04-08'), days)

    def test_duplicate_or_unsorted_days(self):
        days = self.prices.index
        for bad in (days[::-1], days.append(days[-1:])):
            with self.assertRaisesRegex(ValueError, 'unique ascending'):
                refresh.check_dates(bad)

    def test_missing_symbol_invalid_quote_or_comparison_gap(self):
        for symbol in ['PG', 'DD', 'XLE', 'SPY']:
            with self.assertRaisesRegex(ValueError, 'Missing price columns'):
                refresh.verify(self.prices.drop(columns=symbol), self.dow)
        for value in [0, -1, np.inf, np.nan]:
            prices = self.prices.copy()
            # NVDA was only a comparison stock in 2021.
            prices.loc['2021-02-01', 'NVDA'] = value
            with self.assertRaises(ValueError):
                refresh.verify(prices, self.dow)

    def test_future_rebalance_requires_complete_december_and_roster(self):
        # Artificial extension, only for exercising the calendar and roster checks.
        new_days = pd.to_datetime(['2026-12-28', '2026-12-29', '2026-12-30',
                                   '2026-12-31', '2027-01-04'])
        prices = self.prices.reindex(self.prices.index.append(new_days), method='ffill')
        for date in ['2026-12-02', '2026-12-31']:
            with self.assertRaisesRegex(ValueError, 'December 2026'):
                refresh.check_dates(prices.drop(index=date).index)
        with self.assertRaisesRegex(ValueError, 'roster'):
            refresh.verify(prices, self.dow)
        roster = self.dow[self.dow.year == 2025].assign(year=2026)
        refresh.verify(prices, pd.concat([self.dow, roster], ignore_index=True))

    def test_failed_assembly_keeps_existing_file(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            target = root / 'adjusted.csv.gz'
            for name in refresh.ARCHIVES:
                shutil.copy(refresh.DATA / f'{name}.csv', root)
            self.dow.to_csv(root / 'dow.csv', index=False)
            candidate = root / 'candidate.csv.gz'
            self.prices.to_csv(candidate, compression={'method': 'gzip', 'compresslevel': 1})
            with patch.object(refresh, 'DATA', root), patch.object(refresh, 'PRICES', target):
                refresh.assemble()
                original = target.read_bytes()
                self.assertEqual(load(target)[0].shape, self.prices.shape)
                self.prices.iloc[:-1].to_csv(candidate, compression={'method': 'gzip', 'compresslevel': 1})
                with self.assertRaisesRegex(ValueError, 'Previously verified'):
                    refresh.assemble()
                self.assertEqual(target.read_bytes(), original)
                self.prices.iloc[:1][['PG', 'PG']].to_csv(candidate)
                with self.assertRaisesRegex(ValueError, 'Duplicate candidate'):
                    refresh.assemble()
                self.assertEqual(target.read_bytes(), original)


if __name__ == '__main__':
    unittest.main()

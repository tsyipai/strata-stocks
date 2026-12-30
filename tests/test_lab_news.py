import io
import json
import unittest
from datetime import date
from unittest.mock import Mock

import numpy as np
import pandas as pd

from lab import news


class ArchiveTests(unittest.TestCase):
    def test_repeated_mentions_and_syndication_count_once_per_cluster(self):
        lines = io.BytesIO(
            b'DATE\tNUMARTS\tCOUNTS\tTHEMES\tLOCATIONS\tPERSONS\tORGANIZATIONS\tTONE\tCAMEO\n'
            b'20210217\t25\t\tECON_STOCKMARKET;\t\t\tgoogle;google inc\t2,5,3\t\n'
            b'20210217\t1\t\t\t\t\tgoogle\t-20,1,21\t\n'
            b'20210217\t2\t\t\t\t\tgoogle\tnan\t\n'
            b'20210218\t1\t\t\t\t\tgoogle\t1\t\n'
            b'20210217\t1\t\t\t\t\tgoogle foundation\t7\t\n')
        roster = pd.DataFrame(dict(ticker=['GOOG', 'GOOGL'], name=['Google', 'Google (Class A)']))
        lookup = news.entity_lookup(roster, '2021-02-17')
        stats, summary = news.aggregate(lines, '2021-02-17', lookup)
        self.assertEqual(summary, dict(clusters=5, matched=2, malformed=2))
        self.assertEqual(stats['GOOG'], [2, -8, 1, 2])
        self.assertEqual(stats['GOOGL'], stats['GOOG'])

    def test_name_and_calendar_rules(self):
        self.assertEqual(news.third_wednesday(date(2024, 5, 29)), date(2024, 5, 15))
        self.assertEqual(news.third_wednesday(date(2025, 2, 1)), date(2025, 2, 19))
        self.assertNotIn(b'alphabet inc', news.names_for('Google', '2015-09-01'))
        self.assertIn(b'alphabet inc', news.names_for('Google', '2015-11-01'))
        self.assertNotIn(b'visa', news.names_for('Visa', '2020-01-01'))
        self.assertIn(b'visa inc', news.names_for('Visa', '2020-01-01'))

    def setUp(self):
        self.members = pd.DataFrame(dict(date=['2021-01-28', '2021-02-23', '2021-02-23', '2021-03-30'],
                                         ticker=['ABC', 'ABC', 'DEF', 'ABC']))
        self.archives = pd.DataFrame([dict(gkg_day='2021-02-17', modified_utc='2021-02-18T07:01:00Z',
                                           screen_utc='2021-02-20T07:01:00Z', clusters=100, matched=2)])
        self.hits = pd.DataFrame([dict(gkg_day='2021-02-17', ticker='ABC', count=2, tone_sum=5.,
                                       market_count=0, market_tone_sum=0.)])

    def test_missing_month_does_not_imply_no_hits_or_neutral_tone(self):
        f = news.make_features(self.members, self.archives, self.hits)
        self.assertTrue(f.loc[[0, 3], 'news_date':].isna().all().all())
        self.assertEqual(f.loc[1, 'n_tone'], 2.5)
        self.assertEqual(f.loc[2, 'n_coverage'], 0)
        self.assertEqual(f.loc[2, 'n_log_clusters'], 0.)
        self.assertTrue(np.isnan(f.loc[2, 'n_tone']))
        self.assertTrue(f.n_market_tone.isna().all())

    def test_missing_delay_and_late_archives_are_excluded(self):
        self.archives['screen_utc'] = '2021-02-19T07:00:00Z'
        with self.assertRaises(ValueError):
            news.make_features(self.members, self.archives, self.hits)
        self.archives['screen_utc'] = '2021-02-23T00:00:00Z'
        f = news.make_features(self.members, self.archives, self.hits)
        self.assertTrue(f.n_tone.isna().all())
        self.assertTrue(f.n_coverage.isna().all())

    def test_sec_after_hours_acceptance_and_later_official_filing(self):
        pilot = pd.DataFrame([dict(ticker='ABC', accession='123', form='8-K',
                                   sec_accepted_utc='2024-08-01T22:03:34Z', filing_date='2024-08-02',
                                   conservative_screen_after_close='2024-08-05')])
        sessions = ['2024-08-01', '2024-08-02', '2024-08-05', '2024-08-06']
        members = pd.DataFrame(dict(date=['2024-08-05', '2024-08-29'], ticker=['ABC', 'ABC']))
        p = news.check_sec(pilot, sessions, members)
        self.assertEqual(p.iloc[0].first_later_member_signal, '2024-08-29')
        pilot['conservative_screen_after_close'] = '2024-08-02'
        with self.assertRaises(ValueError):
            news.check_sec(pilot, sessions, members)

    def test_archive_panel_can_be_rebuilt_offline(self):
        data = news.DATA
        original = pd.read_csv(data/'news.csv.gz')
        restored = news.make_features(pd.read_csv(data/'members.csv', keep_default_na=False),
                                      pd.read_csv(data/'news_archives.csv', keep_default_na=False),
                                      pd.read_csv(data/'news_clusters.csv.gz', keep_default_na=False))
        pd.testing.assert_frame_equal(original, restored, atol=1e-7, rtol=0, check_dtype=False)
        observed = original.dropna(subset=['news_date'])
        self.assertTrue((observed.news_date < observed.date).all())
        self.assertFalse(original.duplicated(['date', 'ticker']).any())


class ProspectiveTests(unittest.TestCase):
    def setUp(self):
        self.post = {'kind': 'social', 'ticker': 'ABC', 'text': 'A post', 'id': '1',
                     'published': '2014-03-15T21:30:00Z', 'seen': '2020-06-01T19:00:00Z',
                     'available': '2020-06-01T19:00:00Z'}

    def test_legacy_post_cannot_enter_past_signals(self):
        predict = Mock(return_value={'label': 'neutral'})
        result = news.score_evidence([self.post, self.post], predict)
        predict.assert_called_once_with('A post')
        available = news.parse_time(result['scores']['1']['available'])
        self.assertGreaterEqual(available, news.parse_time(result['scored_utc']) + news.LATENCY)

    def test_reject_backdating_and_skip_unseen_records(self):
        with self.assertRaises(ValueError):
            news.score_evidence([{**self.post, 'available': self.post['published']}], Mock())
        with self.assertRaises(ValueError):
            news.parse_time('2019-01-01')
        predict = Mock()
        result = news.score_evidence([{**self.post, 'available': '9999-12-12T12:12:12Z'},
                                      {**self.post, 'kind': 'finance'}], predict)
        self.assertFalse(result['scores'])
        predict.assert_not_called()

    def test_bundled_finbert_outputs_are_probability_distributions(self):
        results = json.loads((news.DATA/'news_finbert.json').read_text())
        self.assertEqual(results['revision'], news.REVISION)
        self.assertTrue(results['scores'])
        for item in results['scores'].values():
            p = {key: item[key] for key in ('positive', 'negative', 'neutral')}
            self.assertAlmostEqual(sum(p.values()), 1, places=6)
            self.assertAlmostEqual(item['net'], p['positive'] - p['negative'], places=6)
            self.assertEqual(item['label'], max(p, key=p.get))
            self.assertGreaterEqual(news.parse_time(item['available']),
                                    news.parse_time(results['scored_utc']) + news.LATENCY)


if __name__ == '__main__':
    unittest.main()

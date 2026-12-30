import json
import sys
import tempfile
import unittest
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import sources


NOW = "2025-01-01T12:00:00Z"


class SourceTests(unittest.TestCase):
    def test_archive_cashtags_dates_and_tone(self):
        raw = """window.YTD.tweets.part0 = [{"tweet":{
            "created_at":"Wed Oct 10 20:19:24 +0000 2018", "id_str":"123",
            "full_text":"$XYZ beats, $XYZ and $BRK.B cut guidance, $50"
        }}];"""
        items = list(sources.parse_social(raw, NOW))
        self.assertEqual([i["ticker"] for i in items], ["BRK.B", "XYZ"])
        self.assertEqual(items[0]["published"], "2018-10-10T20:19:24Z")
        self.assertEqual(items[0]["available"], NOW)
        self.assertEqual(items[0]["url"], "https://x.com/i/status/123")
        self.assertEqual(items[0]["tone"], "mixed")

    def test_archive_ignores_untagged_posts_and_never_runs_js(self):
        raw = json.dumps({"data": [{"text": "private post"}, {"text": "$XYZ beat"}]})
        [item] = sources.parse_social(raw, NOW)
        self.assertEqual(item["tone"], "positive")
        with self.assertRaises(ValueError):
            list(sources.parse_social("window.YTD.tweets.part0 = []; run()", NOW))

    def test_csv_uses_explicit_ticker_and_blocks_executable_links(self):
        raw = "ticker,created_at,text,url\nabc,2020-04-03,Probe at $XYZ,javascript:void(0)"
        [item] = sources.parse_social(raw, NOW)
        self.assertEqual(item["ticker"], "ABC")
        self.assertIsNone(item["published"])
        self.assertEqual(item["url"], "")
        self.assertEqual(item["tone"], "neutral")

    def test_atom_picks_article_link_and_preserves_future_date(self):
        raw = """<feed xmlns="http://www.w3.org/2005/Atom"><title>Journal</title>
        <entry><title>Issuer cuts guidance</title><link rel="enclosure" href="image.jpg"/>
        <link href="/story"/><updated>2025-01-02T12:00:00-05:00</updated></entry></feed>"""
        [item] = sources.parse_feed("XYZ", raw, "https://example.org/rss", NOW)
        self.assertEqual(item["available"], "2025-01-02T17:00:00Z")
        self.assertEqual(item["tone"], "negative")
        self.assertEqual(item["url"], "https://example.org/story")

    def test_rss_dedup_preserves_earliest_seen(self):
        raw = """<rss><channel><title>Journal</title><item><title>Quarterly report</title>
        <pubDate>Sun, 04 Jul 2021 22:30:00 GMT</pubDate>
        <link>https://example.org/story</link></item></channel></rss>"""
        [first] = sources.parse_feed("XYZ", raw, "", NOW)
        second = sources.parse_feed("XYZ", raw.replace("story", "story?ref=2"),
                                    "", "2025-02-01T12:00:00Z")
        self.assertEqual(sources.merge([first], second), [first])
        self.assertEqual(first["published"], "2021-07-04T22:30:00Z")
        self.assertEqual(first["source"], "Journal")

    def test_rejects_external_entities(self):
        with self.assertRaises(ValueError):
            list(sources.parse_feed("XYZ", '<!DOCTYPE rss><rss/>', "", NOW))

    def test_saved_html_title_metadata_and_financial_table(self):
        raw = """<html><title>Issuer</title><meta property="og:site_name" content="Journal">
        <meta property="article:published_time" content="2022-01-02T12:30:00Z">
        <link rel="canonical" href="https://example.org/issuer"></html>"""
        [item] = sources.parse_page("XYZ", raw, "", NOW)
        self.assertEqual(item["source"], "Journal")
        self.assertEqual(item["text"], "Issuer")
        self.assertEqual(item["url"], "https://example.org/issuer")
        self.assertEqual(item["published"], "2022-01-02T12:30:00Z")
        [item] = sources.parse_page("XYZ", raw + """
            <table><tr><td>Market Cap</td><td>5B <span>+2%</span></td></tr>
            <tr><th>PE Ratio</th><td>15.1</td></tr></table>""", "", NOW)
        self.assertEqual(item["text"], "Market Cap 5B · PE Ratio 15.1")

    def test_cli_keeps_archives_local_and_merges_without_duplicates(self):
        with tempfile.TemporaryDirectory() as folder:
            path, out = Path(folder, "archive.csv"), Path(folder, "out.json")
            path.write_text("ticker,text\nABC,Some news\n")
            args = ["sources.py", "--social", str(path), "-o", str(out)]
            with patch.object(sys, "argv", args), patch("sys.stdout", StringIO()):
                self.assertEqual(sources.main(), 0)
                [original] = json.loads(out.read_text())["items"]
                self.assertEqual(sources.main(), 0)
                self.assertEqual(json.loads(out.read_text())["items"], [original])

    def test_partial_failure_retains_successful_records(self):
        with tempfile.TemporaryDirectory() as folder:
            path, out = Path(folder, "archive.json"), Path(folder, "out.json")
            path.write_text('[{"text":"$abc and $ABC"},{"text":null}]')
            args = ["sources.py", "--social", str(path), "-o", str(out),
                    "--feed", "ABC", str(Path(folder, "missing.xml"))]
            with patch.object(sys, "argv", args), patch("sys.stdout", StringIO()), \
                    patch("sys.stderr", StringIO()) as errors:
                self.assertEqual(sources.main(), 1)
                self.assertIn("missing.xml", errors.getvalue())
                [item] = json.loads(out.read_text())["items"]
                self.assertEqual(item["ticker"], "ABC")


if __name__ == "__main__":
    unittest.main()

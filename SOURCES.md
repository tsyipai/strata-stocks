# Collecting research evidence

The feed is a reading list. The ranking model has no dependency on these files. The supplied observations were collected after most of the backtest. Including them in earlier decisions would give the model information that was unavailable at the time.

## Refresh the example

Run these commands from the project directory with Python 3.11+ and the standard library. No subscriptions or API keys are required for the sample.

```sh
python3 sources.py --sample --limit 4 -o web/news.json
```

This collects up to four of the newest distinct records per input and merges them with existing records. The first three sources are [Apple Newsroom](https://www.apple.com/newsroom/rss-feed.rss), [The Official Microsoft Blog](https://blogs.microsoft.com/feed/) and [NVIDIA Newsroom](https://nvidianews.nvidia.com/releases.xml). These are issuer communications and may favor the company's perspective. The other 15 inputs are [Stock Analysis](https://stockanalysis.com/stocks/aapl/) overview pages for AAPL, MSFT, NVDA, JPM, AMZN, WMT, CAT, JNJ, GS, IBM, CSCO, MCD, TRV, KO and MMM. Each page contributes a short snapshot of available market capitalization, trailing revenue and price-to-earnings fields. B and T denote billions and trillions in the source's reporting currency. Verify source dates, units and any revised data before interpreting them.

The initial file is a snapshot. Refreshing it requires another explicit command. If a source fails, the command reports the failure and exits with a nonzero status. It still saves successful imports and preserves previous records. A website can change layout, block automation or publish stale figures. Review results after each refresh. Check terms and redistribution rights before publishing any feed.

## Bring your own inputs

Only use files and URLs you trust and have permission to process. The CLI accepts repeated `--feed`, `--page` and `--social` arguments. Feed and page arguments pair a single ticker with an HTTPS URL or a saved UTF-8 file. Use company-specific feeds because the supplied ticker is applied to every headline. The importer reads RSS and Atom titles, article links and timestamps. For static HTML, it prefers supported table fields, then the page title and Open Graph description. It does not run scripts or follow links found inside documents.

```sh
python3 sources.py --feed AAPL https://www.apple.com/newsroom/rss-feed.rss
python3 sources.py --feed MSFT saved-feed.xml --page JPM saved-investor-page.html
python3 sources.py --social /path/to/twitter-archive/data/tweets.js
python3 sources.py --social posts.csv --social more-posts.json
```

Output defaults to `data/evidence.json`. Keep personal exports outside the web directory. A social record can contain up to 600 characters of the original post, including private details. Inspect the resulting file before sharing it. To include approved records in the dashboard, rerun with a reviewed input file and `-o web/news.json`.

### X / Twitter formats

The X importer reads local exports. It never requests account credentials or calls a paid API. Supported inputs include X archive `tweets.js` parts, JSON arrays, JSON objects with a `data` array, and CSV files with headers. Only the JSON payload of the archive assignment is parsed. No JavaScript is executed.

- Use `text` or `full_text` for the post body.
- Supply `ticker` or `symbol` for one explicit stock. Without one, the importer uses cashtags such as `$AAPL`, creates one record per distinct symbol and skips untagged posts. A cashtag can be ambiguous. Verify that the symbol maps to the intended issuer.
- Optional fields include `created_at` or `published`, `url`, `id_str` or `id`, and `source_name`. A numeric X post ID supplies a link when no URL is present.

## Interpretation and timing

- `published` is the source's timestamp converted to UTC. Atom's update time is a fallback. Missing dates and dates without a time zone are stored as null.
- `seen` records the first collection in this output file. Deleting the file loses this history. The importer deduplicates by ticker, kind, source and normalized text, keeping the first observation. A revised title or changed table becomes a new observation. Repeated identical announcements from the same source may collapse.
- `available` is the later of the publication and first-observed timestamps. An archive imported today cannot establish that the system had the record years ago. A historical test must enforce `available` strictly before each decision and account for latency.
- `tone` is a simple English keyword tag. A beat, upgrade, guidance increase or similar phrase triggers a positive tag. Misses, downgrades, recalls, investigations or similar terms trigger negative. Both give mixed, neither gives neutral. See `POSITIVE` and `NEGATIVE` in `sources.py` for the exact patterns. The tag misses context, negation and irony. It has no established predictive value.

For future experiments, save timestamped inputs consistently across the entire eligible universe, including firms later removed. Freeze the feature definitions and decision rules before comparing a text-enhanced strategy with the unchanged price model on new data. Include missing coverage, fees, turnover and drawdown in that comparison.

Run the offline importer tests with `python3 -m unittest discover -s tests -p test_sources.py -v`.

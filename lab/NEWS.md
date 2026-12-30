# News evidence and timestamp checks

The historical panel uses archived [GDELT Global Knowledge Graph](https://data.gdeltproject.org/gkg/) metadata. A separate FinBERT run scores recent company headlines for prospective review. It never adds newly collected material to an earlier portfolio decision.

## Historical sample

| Measure | Result |
|---|---:|
| Sampled days from February 2014 through November 2026 | 154 |
| Daily GKG rows examined | 17,490,448 |
| GKG rows matching at least one member security | 2,140,713 |
| Distinct index ticker symbols with at least one match | 724 of 808 |
| Security-months with observed tone in the sampled period | 49,570 of 77,593 (63.9%) |
| Security-months with market-themed tone | 36,278 of 77,593 (46.8%) |

The [GKG 1.0 codebook](https://data.gdeltproject.org/documentation/GDELT-Global_Knowledge_Graph_Codebook.pdf) defines each daily row as a *nameset*. GDELT groups articles that share a set of extracted people, organizations, locations, themes, events and counts. These groups can combine different stories, and one story can appear in multiple groups. The row counts above measure these groups. They do not count unique articles or independent events.

### Availability

- Sample one day per month on the third Wednesday. The fallback order is the prior Tuesday, Monday and Friday. Missing archives produced two substitutions, 18 March 2014 and 13 June 2025. This design keeps storage and download costs manageable but can miss material events and exaggerate one-day shocks.
- Validate the row date against its daily ZIP filename. Store the archive URL, SHA-256, original HTTP `Last-Modified` timestamp and sample counts in `lab/data/news_archives.csv`. The server's timestamp is a proxy for public availability. It cannot prove a trading system received the content at that moment.
- Add **48 hours** to the archive timestamp. Use the snapshot only if this adjusted time is strictly before midnight UTC at the start of the monthly signal date. A current download of an old, dated archive is usable here because the file itself carries a historical timestamp. A newly collected article with an old publication date alone fails this standard.
- Treat every date before February 2014 as unavailable. The 2013 files checked carried retrospective February 2014 timestamps. The system never carries an old archive into another month.

### Matching and features

For each signal, match the roster's company names and a fixed list of spelling variants against entire GKG organization entries. The mapping in `lab/news.py` excludes some ambiguous names, handles several dated name changes and assigns shared-company evidence to eligible share classes. The ticker is a lookup key. No bare ticker substring search is used. A group can affect several companies, but each security receives at most one observation from the group regardless of the number of articles.

| Column in `lab/data/news.csv.gz` | Meaning |
|---|---|
| `date`, `ticker` | Monthly key from `lab/data/members.csv` |
| `news_date` | UTC date of the delayed archive screen, blank when unavailable |
| `n_coverage` | One for a match, zero for no match in an available file, blank for a missing archive |
| `n_log_clusters` | Natural log of one plus matched group count |
| `n_tone` | Equal-weight mean of matched groups' GDELT tone, clipped per group to −10 through +10 |
| `n_market_tone` | Same mean restricted to groups with a stock market, earnings report, IPO, bankruptcy, investor or CFO tag |

Tone is the percentage of positive words minus the percentage of negative words in the documents, averaged by GDELT within each group. Missing tone stays blank. The market filter uses the prefixes in `MARKET_TAGS`. Counts and tone sums in `lab/data/news_clusters.csv.gz` allow a complete offline rebuild of the features.

**Interpretation limits.** Whole-document tone can reflect a crisis, a competitor or a quotation. Facebook, Twitter and Nasdaq can appear simply as platforms or exchanges. GDELT may miss a company entirely. Historical index labels and manually supplied aliases are imperfect across acquisitions and renames. Coverage changes over time and favors widely discussed firms. The model might learn popularity, publisher mix or company size. An incremental comparison against the same strategy without news is needed before drawing conclusions about predictive value.

## Prepare a single monthly sample

Use `forward_news` with a verified roster for one date. Supply the same columns as `lab/data/members.csv`, including the ISO signal date, ticker, company name and membership start date. For example, this reproduces the final historical month using the raw archive.

```python
from pathlib import Path
import pandas as pd
from lab.forward_news import forward_news

members = pd.read_csv("lab/data/members.csv", keep_default_na=False)
month = members[members.date == members.date.max()]
features = forward_news(month, Path("../gdelt-cache"))
print(features.attrs["archive"])
```

For a new decision, substitute that month's roster. The function returns one row per security with the seven historical panel columns. It caches the source ZIP and timestamp metadata without modifying the historical files. The delayed observation must precede both the signal date at 00:00 UTC and the current UTC time. An unavailable or invalid sample stops the calculation. Only an absent source file (HTTP 404 or 410) triggers an earlier weekday fallback. A valid archive with no matching cluster gives zero coverage and missing tone. Archive metadata appears in the returned DataFrame's `attrs` for audit purposes. The caller must verify roster accuracy and keep the source metadata with any saved decision.

## SEC timing audit

`lab/data/news_sec_audit.csv` checks 516 accession records in the supplied SEC pilot for Apple, Johnson & Johnson, Microsoft and Walmart. The file includes the original [SEC EDGAR](https://www.sec.gov/edgar/search/) index links. Convert each acceptance timestamp to New York time, take the later of that calendar date and the official filing date, then find the first subsequent SPY trading session. The supplied conservative screen agrees for all 516. For 29 filings the official filing date was later than the New York acceptance date, so acceptance alone would have allowed the filing too early under this rule. The audit also records the first monthly member signal strictly after the screen. This timing check does not extract financial statements or infer sentiment from filing dates.

## FinBERT and X / Twitter

The included `lab/data/news_finbert.json` contains local CPU inference on 12 Apple, Microsoft and NVIDIA newsroom headlines from `web/news.json`. The quantized [Xenova ONNX export](https://huggingface.co/Xenova/finbert/tree/8f269abebfdd9009d7d9b5e96af7e5c6bfe50b20) of [ProsusAI FinBERT](https://huggingface.co/ProsusAI/finbert) classified **11 as neutral and 1 as positive**. This is a small issuer-selected demonstration. No historical X feed or historical FinBERT predictions enter the return model. The model weights stay outside the project.

Each entry in `scores` uses the source record ID. The three class probabilities come from a softmax over model logits. `net` equals positive minus negative probability. These values describe the text and provide no calibrated estimate of stock returns. Financial web table snapshots are excluded because they are numeric observations. Only items tagged `news` or `social` are scored.

The scorer requires time offsets, checks that availability follows both publication and first observation, skips future items and deduplicates IDs. It reassigns score availability to at least 48 hours after the actual inference run, even if a tweet was written years earlier. Each new run is a new observation. Preserve prior output files if building a forward history.

## Reproduce

Paths and commands use the project root as their starting directory. The historical features and SEC timing audit can be reproduced offline with pandas and NumPy. The audit checks the retained accession records in `lab/data/news_sec_audit.csv` against trading dates in `data/adjusted.csv.gz`. To check against the original pilot when it is present alongside the project, use `python -m lab.news audit --pilot ../SEC-archive-pilot.csv`.

```sh
python -m lab.news build
python -m lab.news audit
python -m unittest discover -s tests -p 'test_lab_news.py' -v
```

To reprocess the original archive ZIP files, allow roughly 6–7 GB of cache space. The command fetches from GDELT and recomputes the bundled aggregates. Use a separate project copy if comparing revisions. Compare archive hashes and timestamps against the original manifest before using changed inputs.

```sh
python -m lab.news archives --cache ../gdelt-cache --workers 2
```

For optional inference, the tested Python 3.12 packages are below. The first run fetches about 112 MB of public model files and verifies each digest. Omit `--download-model` afterward for offline operation. The model runs locally and receives no credentials.

```sh
python -m pip install onnxruntime==1.32.0 tokenizers==1.0.1
python -m lab.news score --evidence web/news.json --model-dir ../finbert-model \
    --download-model --output ../headline-scores.json
```

To score a personal X archive, use the [local export importer](../SOURCES.md) first. Keep private data outside any website and do not bundle it in shared project files.

```sh
python sources.py --social /path/to/data/tweets.js -o ../private-posts.json
python -m lab.news score --evidence ../private-posts.json --model-dir ../finbert-model \
    --output ../private-scores.json
```

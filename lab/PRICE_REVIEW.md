# Price review

This optional layer preserves the original quote panel and model outputs. From the project root, load a separate copy offline.

```python
import pandas as pd
from lab.price_review import reviewed_prices

original = pd.read_parquet("lab/data/quotes.parquet")
reviewed = reviewed_prices(original)
edits = pd.read_parquet("lab/data/price_edits.parquet")
```

Each edit records `date`, `ticker`, `old`, `new`, `reason` and `source`. The loader verifies every edited key and prior value, including nulls, before returning the copy. **39,822 changes across 21 tickers** include 5,740 newly populated cells, 4,540 removals and 29,542 changes to existing values. Most existing-value changes simply rescale an earlier block to preserve adjusted returns at a join.

## Decisions

- **GCI** continues through TEGNA after the June 26, 2015 close, using TGNA returns on the original GCI price scale. Both roster entries share SEC issuer 39899. Daily return correlation before separation was 0.999 over the period beginning December 30, 2009. On June 29, GCI's reused symbol fell 61.98% while the continuing company's adjusted series rose 4.13%. The 12 training outcomes crossing that date averaged −53.10% originally and −3.00% retaining the original pre-separation prices and then using TGNA returns. This is a continuation proxy. It does not independently value all distributed shares.
- **ERTS** uses EA's cached adjusted history through December 2012 to cover its last one-year outcomes. Both names identify Electronic Arts, SEC issuer 712515. **SNDK** adds only the new Sandisk issuer's regular trading history starting February 24, 2025. The cached Yahoo series exactly matched all 270 overlapping prices. The intervening years remain empty.
- **JCI** prices before September 6, 2016 are excluded because the roster's predecessor and the surviving issuer have different SEC identities. **LSI** is excluded because the WIKI series continues beyond the issuer's 2014 acquisition and lacks a reliable identity match.
- **DHR** on July 5, 2016, **XRX** on January 3, 2017, **VTR** on August 18, 2015, and **EXPE** on December 21–22, 2011 are blank. The sources disagree around corporate distributions. Missing dates invalidate affected lookbacks and forward outcomes under the original completeness rules.
- **Twelve gaps** use [Larxel S&P 500 archive version 315](https://www.kaggle.com/datasets/andrewmvd/sp-500-stocks/versions/315). These are AES, AVB, CMA, EA, HOLX, IPG, JNPR, K, MKTX, QRVO, SEE and TECH. The April 1, 2020 overlap anchors the earlier block. At every available boundary, 90 overlapping daily returns had correlation above 0.999 and maximum absolute difference below 0.5 percentage points. Ten series reconnect to their later adjusted scale. AVB and TECH remain incomplete after December 30, 2022 until their next observed blocks. No missing return is interpolated.

## Effect and limits

Against the original panel alone, these twelve repairs recover 296 security-months with complete 253-session histories. ERTS adds 24 and SNDK adds 10. The exclusions remove 194. Across all dates the net change is **136 more eligible security-months** and **183 more observed one-year outcomes**. Within the original pre-holdout training cutoff there are **121 fewer observed outcomes**. These are coverage changes, with no implication of investment performance. This review leaves CERN, CTXS, INFO, ATVI and TWTR unchanged.

The [issuer crosswalk](data/fund_ids.csv) and [quote source register](data/quote_sources.csv) support the review. `python -m lab.price_review CACHE` regenerates only the edit file, requiring the pinned original quotes and the original external cache files `CACHE/sp315.zip` and `CACHE/yahoo/SNDK.json`. SHA-256 checks are in [price_review.py](price_review.py). Full source caches are unnecessary for applying the bundled edits. Adjusted prices can still omit distributions and final delisting proceeds.

# Additional historical exits

[The register](data/exit_terms.csv) contains 41 predecessor securities, including two different Discovery classes. There are 22 cash and 19 stock conversions. Eleven stock conversions include cash. The register supplements the earlier [acquisitions](data/acquisitions.csv).

Each row links to the closing 8-K, identified by issuer CIK, SEC report date, SEC filing date and SHA-256 of the downloaded primary document. The name is the SEC submissions name and can reflect subsequent changes. Merger terms refer to regular public shareholders, excluding dissenters, award holders and treasury shares. Supplemental filings settle additional questions for SIAL and MON.

From the project root, apply the layer to the historical market and holding panels. Applying it a second time with unchanged inputs gives the same values.

```python
from lab.walk import prices
from lab.exit_review import EXITS, reviewed_exits

market, marks = prices()
holding_values = reviewed_exits(market, marks)
```

## Timing and units

- Use `market` for features and purchase prices. The copy returned by `reviewed_exits` values holdings acquired **before** conversion. Eligibility for an exit requires `entry < effective <= end < stop_before` and observable purchase and endpoint values. Never buy a holding mark.
- The economic date is the closing session, or first tradable successor session for overnight conversions such as KRFT, DOW and Discovery. SEC report dates may identify earlier events in the filing. The label waits through the later of its endpoint and `filed`, which includes the supplemental filing for SIAL and the first KHC session for KRFT. Rank-based labels also wait for their full cohort.
- The predecessor's adjusted reference price divided by the nominal close converts dollar proceeds to adjusted units. For DOW, that factor is about 1.488. The old DOW share converted one-for-one into DWDP. For stock deals, multiply the exchange ratio by the nominal successor close on conversion and by the subsequent adjusted successor return factor. Add any fixed cash leg separately. Fractional shares are retained and cash earns zero. Taxes, payment delays, intraday timing and cash-in-lieu rounding are omitted.
- Nominal predecessor and successor closes come from [WIKI](https://www.kaggle.com/datasets/marketneutral/quandl-wiki-prices-us-equites), [Larxel v70](https://www.kaggle.com/datasets/andrewmvd/sp-500-stocks/versions/70), [Stock Analysis](https://stockanalysis.com/) or [Yahoo Finance](https://finance.yahoo.com/), identified by row. The module checks both adjusted anchors. It leaves missing successor values missing and preserves later symbol use for DELL, DTV, ALTR, ADT, SNDK and DOW. Review symbol boundaries again before extending the quote archive.

## Special cases and coverage

DELL includes the $13.75 consideration plus the $0.13 special dividend. KRFT includes a $16.50 special dividend with one KHC share. MON includes $128 plus the $0.54 April dividend documented in its 10-Q, held as cash for investors present before the archive ended on March 27. No market prices are inferred during that gap. SIAL's Form 4 confirms the $140 price. CVC is the NY Group Class A share. TYC holders received 0.955 JCI shares. DISCA and DISCK each converted into one WBD share. The exchange rate for AT&T's separate distributed shares does not apply to Discovery holders.

Against the pre-integration labels, 467 previously unobserved security-month outcomes have a known entry and a computable exit under these rules. Of those, 404 arise in 2012–2017 signal cohorts. Some holders lack intermediate marks, particularly MON and Discovery. These cases can support terminal returns but cannot establish daily drawdowns during gaps.

XL, TIF and NLSN lack sufficiently verified dividend or price bridges here. HOT involved an additional timeshare distribution, and SNI involved elections. These cases remain outside this layer. The sample favors traceable corporate actions. It cannot eliminate missing-delisting bias. Run `python -m unittest discover -s tests -p test_exit_review.py` offline.

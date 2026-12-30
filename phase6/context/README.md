# Daily yields and volatility

[Observations](observations.csv) · [Acquisition records](sources.json) · [Hashes and coverage](manifest.json)

The table uses ISO observation dates and percentage units. A yield of 4.18 means 4.18% per year. A VIX close of 14.95 indicates quoted annualized implied volatility of 14.95%. Subtracting two yield columns produces a spread in percentage points. The observations do not represent investment returns.

| Column | Source and meaning | First observation | Nonmissing through Dec 31, 2025 |
|---|---|---|---:|
| DGS10 | [FRED, Federal Reserve H.15](https://fred.stlouisfed.org/series/DGS10), 10-year Treasury constant maturity | Jan 2, 1962 | 15,984 |
| DTB3 | [FRED, Federal Reserve H.15](https://fred.stlouisfed.org/series/DTB3), three-month Treasury bill on discount basis | Jan 4, 1954 | 17,990 |
| DGS3MO | [FRED, Federal Reserve H.15](https://fred.stlouisfed.org/series/DGS3MO), three-month Treasury constant maturity | Sep 1, 1981 | 11,082 |
| DBAA | [FRED, Moody’s](https://fred.stlouisfed.org/series/DBAA), seasoned Baa corporate bond yield | Jan 2, 1986 | 10,036 |
| DAAA | [FRED, Moody’s](https://fred.stlouisfed.org/series/DAAA), seasoned Aaa corporate bond yield | Jan 3, 1983 | 10,795 |
| VIX | [Cboe](https://www.cboe.com/tradable_products/vix/vix_historical_data/), VIX close | Jan 2, 1990 | 9,091 |

## Timing and limits

The 18,783 rows come from the union of observation dates, including weekday holidays. Nulls preserve closed markets, missing readings and the years before each series began. No interpolation or forward or backward fill occurs here. The longest interval between valid readings is five calendar days for yields and seven for VIX. Values after December 31, 2025 are excluded at extraction.

Use **same-day** paired observations before applying the model’s publication lag. DGS10 minus DTB3 reaches back to 1962 but mixes investment and discount yield bases. DGS10 minus DGS3MO is a closer match in yield conventions and begins in 1981. DBAA minus DAAA is an approximate investment-grade credit spread with 10,036 matched dates from 1986. It can reflect differences in bond maturity and composition. Daily Baa yields do not cover the start of the 1980s.

Cboe first launched the VIX in 1993 and revised its methodology in 2003. Treat pre-2003 values in the current historical file as retrospective reconstructions. VIX does not measure 1987 market conditions. The 2003 change and addition of weekly options in 2014 can alter comparability. See [Cboe’s index overview](https://www.cboe.com/tradable_products/vix/).

The dates identify economic observations. First release times and historical vintages are unavailable in these downloads. Lagging observations can reduce look-ahead risk while later corrections may remain. The files were retrieved in December 2026. Public access for this private study does not establish redistribution rights. In particular, review Moody’s and Cboe terms before any external or commercial use.

## Audit and replay

Use the existing project environment from the folio root. The first two commands verify the compact evidence offline.

```sh
python -B -m phase6.context.build check
python -B -m unittest phase6.context.test_context
```

Nine tests passed in the full research workspace. An independent parser matched every captured value and blank. For 180 dates from the previous [risk study](../../enrichment/risk/panel.csv), FRED matched both three-month and ten-year US Treasury observations exactly. Cboe closes agreed exactly with the prior Cboe extract. A second comparison against the [earlier VIX record](../../enrichment/risk/vix-check.csv) differed by at most 0.000002 index points. The optional raw parser and prior study checks skip when their separate inputs are absent.

Each source record includes the request URL, final URL, local receipt timestamp, source modification timestamp, byte count and digest of the original untruncated response. Initial receipt timestamps record when the downloads were written. With the raw cache present, run `python -B -m phase6.context.build replay` to rebuild and compare the panel and manifest. The optional command `python -B -m phase6.context.build fetch` requests missing originals and rejects changed hashes. New daily observations change the complete response. To create a fresh study, preserve the old evidence and run the collector in a separate clean copy of the module without its prior cache, panel or manifests.

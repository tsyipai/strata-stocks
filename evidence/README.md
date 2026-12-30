# Evidence audit · December 27, 2026

**The largest remaining gap is issuer attrition.** We also found ten monthly decisions using SEC accessions whose recorded acceptance or filing dates were later than the decisions. The two findings require different fixes. All repairs here are isolated copies for research. No model, backtest, historical selection or 2027 paper input changed.

## Who drops out

The [monthly audit](monthly.csv) spans 204 signals from December 2009 through November 2026. The last **15 years of complete outcomes** cover 180 monthly signals from December 2010 through November 2025. Of 90,556 security-months, 88,090 had 253 consecutive prices, 87,143 had a usable one-year return and 86,945 had a complete drawdown path.

| Issuer status at the one-year close | Issuer-months | Missing price history | Missing return among eligible | Missing overall |
|---|---:|---:|---:|---:|
| Still represented in the index | 86,149 | 1,421 (1.65%) | 511 / 84,728 (0.60%) | 2.24% |
| No longer represented | 3,852 | 996 (25.86%) | 422 / 2,856 (14.78%) | 36.81% |

[Attrition](attrition.csv) groups share classes by CIK or FDIC certificate and counts coverage when any class qualifies. It also reports security and ticker views. A symbol change can preserve an issuer. Reorganizations can change the identifier. Future membership is used only for this diagnostic. The 24.5-fold difference in missing return rates warrants caution about survivor bias. Its direction and dollar effect remain unknown.

## Publication checks and corrections

- Reconciled 46,007 issuer-accession records against [dated SEC metadata](../lab/IDENTITY.md). Of those, 820 lacked a second timestamp and three had a different primary CIK. [Ten decision rows](financial_review.csv) preceded the later SEC date, covering ABT once, PCLN three times and CRM six times. For example, Salesforce accession 0001108524-22-000007 appears with a June 1, 2020 CompanyFacts date and a February 24, 2022 SEC acceptance date. Verify original filing headers and superseded filings before relying on these values. Conflicting timestamps alone cannot establish which economic values changed.
- The corrected research copy takes the latest recorded filing or acceptance date plus two days. It excludes mismatched registrants and superseded records, then rebuilds issuer histories including prior-year operands. It retains CompanyFacts dates when a second record is missing. The stricter confirmed copy excludes all unmatched accessions. See [exceptions](accession_review.csv). The corrected copy replaces 113 rows across the archive. For the 15-year eligible panel, 101 rows changed numeric values, 17 beyond filing age alone. Cross-sectional percentiles shifted for 8,363 rows. Only 28 moved at least five percentile points on a field observed in both copies. [Rank changes](feature_effects.csv) do not measure a performance effect.
- [Four macro series](release_clocks.csv) passed the vintage-end plus seven-day rule for all 204 dates. Rebuilding GDELT inputs from archived cluster counts confirmed the 48-hour delay. Sampling starts February 2014 and covers one day in each of 154 months. In the 15-year panel, 46,283 of 90,556 security-months have tone. [59 matches](pre_membership_news.csv) preceded index entry and deserve entity checks. Missing tone is unknown. X has no verified archive here.

## What can be recovered

[Four valuation supplements](valuation_candidates.csv) could supply 27 previously missing one-year returns and paths after maturity. The research overlay accepts **15** for later review, comprising DISH 12, PARA 1 and WBD 2. It holds all 12 DRE cases for [missing dividends](../lab/data/valuation/MERGERS.md). The overlay requires a real entry, a complete path and a cutoff strictly later than both outcome availability and December 27, 2026. The snapshot date is a conservative reuse floor. No historical fit receives these labels.

Start with [older share histories](history_queue.csv) for JCI, CB and the two AGN issuers. Together they account for 276 missing security-months across the archive. Obtain original closing prices and deal terms for BRCM, EMC and RTN, each missing 12 endpoints. The [repair queue](repair_queue.csv) separates missing prices and proceeds from bank failures, disputed adjustments and missing entries. Do not infer recoveries from a carried price.

## Reconciliation and reuse

All 99,518 saved target rows reproduced exactly from the existing quote and settlement logic. [All 12 fit windows](cohorts.csv) passed outcome maturity and calibration checks. Six direct SEC date conflicts occur in the sealed 2027 fit. None occurs on the five annual test signal dates. Training exposure remains possible. Across the five test decisions 16 of 2,483 published candidate outcomes are missing. [Extreme assignments](outcome_bounds.csv) bound the eligible universe’s beat-SPY rate at 37.78%–38.42%, excluding names that already lacked price histories.

Independent [trade and NAV checks](account_checks.csv) reconciled 30 account-years across five strategies, including net turnover, 10 bp fees, issuer and industry caps and daily ETF comparisons. Maximum strategy discrepancy was below $0.000001. This reproduces the assumed SIVB write-off and documented DRE limitation. It cannot independently validate those amounts.

Run offline from the project root.

```sh
.venv/bin/python -B evidence/audit.py
.venv/bin/python -B -m unittest discover -s evidence -p 'test_*.py'
```

Use `evidence.repairs.apply_fundamentals(raw_panel, 'corrected')` or `'confirmed'` **before** ranking. Use `research_outcomes(original_outcomes, cutoff)` only in a separate future study with the original maturity filters. Never feed diagnostic columns into predictors. See [source hashes](dependencies.csv) and the [existing input manifest](../lab/results/targets/manifest.json). Hashes establish local consistency. Historical vendor adjustments, hindsight in universe reconstruction and incomplete timestamp coverage remain limitations.

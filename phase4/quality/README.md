# Phase 4 data audit

**137 of the 140 historical position intervals flagged in Phase 3 now have complete price paths.** Many portfolios held the same shares at the same time. These are repeated exposures, so they provide much less than 137 independent observations. The [new valuation layer](overlay.py) adds 1,233 missing daily prices and corrects four existing ARNC marks. It leaves the original price history used for selection, the training inputs, the prior reports and the seven paper accounts unchanged.

## What changed

| Prior holding | Period ending | Previous gross return | Revised gross return | Repeated exposures |
|---|---|---:|---:|---:|
| ARNC from Dec 31, 2019 | Dec 31, 2020 | −57.07% | +17.04% | 5 |
| ARNC from Mar 31, 2020 | Apr 30, 2020 | +7.23% | −5.04% | 94 |
| ARNC from Mar 31, 2020 | Jun 30, 2020 | +7.23% | +20.38% | 9 |
| LEG from Mar 31, 2020 | Jun 30, 2020 | −8.47% | +33.35% | 3 |
| BHI from Jun 30, 2017 | Sep 29, 2017 | +5.82% | −0.39% | 6 |

The [complete prior-flag comparison](audit_impact.csv) reports holding periods before fees. The archived paths for two TEG positions and one BRCM position are unchanged. Integrys needs dividend reconciliation. Broadcom needs a verified treatment of merger elections and proration. 

The [Phase 4 position check](audit_positions.json) separately counts 235 of the new trials' stock holding intervals using revised evidence, including 144 ending on March 31 and 77 beginning on March 31, 2020 for ARNC. Twenty other intervals in these trials still have uncertain marks, across TEG (10), KSU (8) and BRCM (2). Continue to report the zero-recovery stress. 

### Why ARNC changed so much

On April 1, 2020 the original Arconic became Howmet Aerospace. Each shareholder kept the parent and received one new Arconic share for every four parent shares, per [the company's filing](https://www.sec.gov/Archives/edgar/data/4281/000110465920043824/tm2015094d1_8k.htm). The parent became HWM. The new company took the old ARNC ticker.

The original series changed scale three trading sessions before separation. The [December 2022 archive](https://www.kaggle.com/datasets/andrewmvd/sp-500-stocks/versions/300) agrees with the March 26 close of $17.72. It records $16.68, $16.40 and $16.06 for the next three closes. The old series instead ended March at $12.31, then reported only the parent at $13.20. We restore the three cum-distribution prices in a **separate settlement panel**. Daily valuations from April 1 through December 31 combine one parent and one quarter of the newly issued share. All 191 sessions have both closes. The April 30 value was $13.07 plus one quarter of $8.72, or $15.25 on the corrected $16.06 entry. All nine quarter-share component month-end closes match [CompaniesMarketCap](https://companiesmarketcap.com/arconic/stock-price-history/) and [Digrin](https://www.digrin.com/stocks/detail/ARNC/price) to a cent. The providers may share upstream data.

The simulator uses fractional shares, ignores settlement delays and treats this distribution as one inherited package. It sells the package at the next scheduled review. In 76 trial intervals the new selection then buys HWM, so selling both components and buying back the parent can overstate fees compared with netting the parent shares. The stock cap applies to chosen securities. Corporate distributions can create additional inherited holdings between decisions.

### Other source checks

For cash-plus-stock deals, we hold the cash at zero yield, price the successor at the first traded close multiplied by the exchange ratio and then apply its adjusted daily returns. We use the ordinary default when the contract offers an election. We use no tax or fractional cash rounding. Filed dates can follow the settlement. Neither deal terms nor later-vintage economic prices enter the trading information set.

| Legacy symbol | First successor price | Per old share | Evidence |
|---|---|---|---|
| FRX | Jul 1, 2014 | $26.04 + 0.3306 ACT | [Forest](https://www.sec.gov/Archives/edgar/data/38074/000119312514259565/d749194d8k.htm) and [Actavis](https://www.sec.gov/Archives/edgar/data/1578845/000119312514259548/d750228d8k.htm) |
| LO | Jun 12, 2015 | $50.50 + 0.2909 RAI | [Lorillard](https://www.sec.gov/Archives/edgar/data/1424847/000119312515221980/d941804d8k.htm) |
| TWC | May 18, 2016 | $100 + 0.48908178 new CHTR | [Charter](https://www.sec.gov/Archives/edgar/data/1091667/000119312516596195/d148819d8k.htm) |
| BHI | Jul 5, 2017 | $17.50 special dividend + 1 BHGE | [Baker Hughes](https://www.sec.gov/Archives/edgar/data/1701605/000170160517000066/bakerhughesagecompany10q2q17.htm) |
| RAI | Jul 25, 2017 | $29.44 + 0.526 BTI ADS | [Reynolds](https://www.sec.gov/Archives/edgar/data/1275283/000119312517235158/d397089d8k.htm) |

[Quandl WIKI](https://www.kaggle.com/datasets/marketneutral/quandl-wiki-prices-us-equites) supplies ACT under the later AGN symbol, RAI and CHTR. The AGN back series records two small dividend adjustments on August 13 and November 18, 2014. Attribution to the Actavis predecessor is uncertain. Removing these adjustments changes the FRX value by at most $0.039 per original share through December. Both affected FRX trial holdings ended in July before either adjustment. BKR supplies the former BHGE series and BTI is the US-listed receipt. The last pre-event closes, $57.68 and $69.25 respectively, match the old BHI scale and the price quoted in the RAI filing.

The [June 2021 historical archive](https://www.kaggle.com/datasets/tsaustin/us-historical-stock-prices-with-earnings-data) supplies the spun-out ARNC, LEG and TIF. The new ARNC data start on the separation date. For LEG and TIF we bridge the nominal April 1 prices of $24.42 and $129.34 and reinvest declared ex-date distributions at the closing price. The archive's adjusted-close field omits some distributions. The supplied [quotes](daily.csv) retain the relevant cash distributions instead.

## Where bias remains

| Coverage measure | Still a member at the end of 2025 | Membership ended by then |
|---|---:|---:|
| Eligible rows per historical membership observation | 99.08% | 92.38% |
| Archived tone per eligible observation | 56.27% | 37.97% |
| Observed 12-month outcomes per mature target | 99.87% | 96.19% |

[Raw counts](audit_coverage.csv) cover 90,556 historical membership observations and 88,090 usable records across 180 signal dates. The comparison classifies each membership interval retrospectively for auditing only. The clocks, historical membership, 253-session price windows and momentum formula pass checks. Coverage remains weaker for companies that left. News is a sample and there is no complete social-media archive.

The study preserves earlier information sets to avoid feeding later research into the forecasts. This also preserves a distorted March 2020 ARNC signal and four labels with the old March 31 endpoint, one at each horizon. For instance the original February-to-March price return is −58.06% versus the reconstructed −45.28%. Future retraining should test quarantining those labels and flagging suspect split events prospectively. The current corrections improve accounting only. They cannot establish point-in-time publication dates for vendor history or eliminate survivorship bias.

## Reproduce

Run these offline checks from the project directory. The first compares the source and settlement evidence and the previous flags. The second counts existing Phase 4 positions. Neither command runs a trading simulation.

```sh
.venv/bin/python -B -m phase4.quality.check
.venv/bin/python -B -m phase4.quality.audit_positions
```

The [source index](sources.json) identifies every URL and raw SHA-256. Included compressed SEC filings, Yahoo responses and secondary checks are verified after decompression. To independently rebuild the 1,433-row compact quote file, place the three original ZIPs with the matching digests in `phase4/quality/raw/` using the index's filenames. Run `.venv/bin/python -B -m phase4.quality.extract`. This compares the rebuilt bytes with the delivered file. The large source ZIPs are excluded. A new provider version may differ. The economic series are deliberately bounded at the end of their event years and intended only for this monthly study.

## Post-study check of trial 163

The two stale holdings in this trial motivated a **separate endpoint sensitivity** after selecting the candidate. The [two gross holding returns](audit_extra.csv) do not change locked accounts, training, rankings or statistical tests. Apply the figures only to existing positions. This check does not estimate intramonth risk, reinvest missed orders or reconstruct a portfolio return.

| Holding | Entry close | Final economic value | Locked gross | Alternative gross |
|---|---:|---:|---:|---:|
| TEG, May 29 to Jun 30, 2015 | $71.91 | $69.52318 | −3.13% | −3.32% |
| KSU, Mar 31 to Apr 30, 2020 | $127.18 | $130.55 | −3.97% | +2.65% |

**Integrys.** The [June 29 closing filing](https://www.sec.gov/Archives/edgar/data/783325/000110465915048374/a15-14883_18k.htm) gives $18.58 cash plus 1.128 WEC shares. The [Integrys declaration](https://www.sec.gov/Archives/edgar/data/916863/000095015715000556/form425.htm) adds $0.007234 per calendar day from May 30 through the day before closing. An uninterrupted position through that date earned 30 days, or $0.21702 per share, treated as a receivable at face value. The previous regular dividend record date was May 29 and the purchase was at that day's close, after the ex-date. The [WEC declaration](https://www.sec.gov/Archives/edgar/data/783325/000110465915045170/a15-14055_2ex99d1.htm) and [quarterly report](https://www.sec.gov/Archives/edgar/data/783325/000010781515000104/wecenergy0630201510q.htm) assign the pre-close WEC dividend to prior WEC holders. The converted Integrys holder receives no second distribution for that period. WEC's next dividend required holding on its August record date. Use the unadjusted June 30 WEC close of $44.97 and allow fractional shares. The resulting value equals $18.58 + 1.128 × $44.97 + $0.21702. The next TEG purchase remains unfilled and the corresponding allocation remains cash.

**Kansas City Southern.** The 2021 archive supplies [all 22 closes](audit_prices.csv) from entry through exit and [four 2020 distributions](audit_dividends.csv), none during that interval. There is no split. The first two closes match the original series to a cent. [Digrin](https://www.digrin.com/stocks/detail/KSU/price) confirms the two unadjusted month-end prices. The adjusted prices also give the same ratio to rounding.

Run `.venv/bin/python -B -m phase4.quality.audit_extra` to verify [the additional evidence](audit_sources.json) and reproduce the returns. Append the paths to the original WIKI and June 2021 stock ZIPs, in that order, to recheck every extracted price and dividend against the source archives.

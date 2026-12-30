# Dow membership at year-end

`data/dow.csv` contains all 30 Dow Jones Industrial Average companies at each December close from 2009 through 2025. Use **year Y for the portfolio in Y + 1**. The file includes former members. It describes eligibility at the annual cutoff and does not reproduce the price-weighted index or its intrayear turnover.

I checked the 510 company-year pairs against the dated constituent tables in [Historical components of the Dow Jones Industrial Average](https://en.wikipedia.org/wiki/Historical_components_of_the_Dow_Jones_Industrial_Average). The first snapshot uses the June 2009 roster, which remained in place through December 2011. The following checks use effective dates, with links to the index provider's announcements or contemporary reporting.

| Effective at open | Added | Removed |
|---|---|---|
| [24 Sep 2012](https://www.inquirer.com/philly/business/20120915_Kraft_Foods_is_being_replaced_on_Dow_Jones.html) | UnitedHealth | Kraft Foods |
| [23 Sep 2013](https://www.prnewswire.com/news-releases/goldman-sachs-visa--nike-set-to-join-the-dow-jones-industrial-average-223120141.html) | Goldman Sachs, Nike, Visa | Bank of America, Alcoa, Hewlett-Packard |
| [19 Mar 2015](https://www.prnewswire.com/news-releases/apple-set-to-join-the-dow-jones-industrial-average-300046647.html) | Apple | AT&T |
| [1 Sep 2017](https://www.prnewswire.com/news-releases/dowdupont-set-to-join-dow-jones-industrial-average-300509503.html) | DowDuPont | E.I. du Pont |
| [26 Jun 2018](https://www.prnewswire.com/news-releases/walgreens-boots-alliance-set-to-join-dow-jones-industrial-average-300669013.html) | Walgreens Boots Alliance | General Electric |
| [2 Apr 2019](https://www.prnewswire.com/news-releases/dow-set-to-join-dow-jones-industrial-average-300819082.html) | Dow | DowDuPont |
| [6 Apr 2020](https://en.wikipedia.org/wiki/Historical_components_of_the_Dow_Jones_Industrial_Average#April_6,_2020) | Raytheon Technologies | United Technologies |
| [31 Aug 2020](https://www.prnewswire.com/news-releases/salesforcecom-amgen-and-honeywell-international-set-to-join-dow-jones-industrial-average-301117395.html) | Salesforce, Amgen, Honeywell | Exxon Mobil, Pfizer, Raytheon Technologies |
| [26 Feb 2024](https://www.spglobal.com/spdji/en/documents/indexnews/announcements/20240220-1470711/1470711_djiadjtawbajblu-feb2024.pdf) | Amazon | Walgreens Boots Alliance |
| [8 Nov 2024](https://press.spglobal.com/2024-11-01-NVIDIA-and-Sherwin-Williams-Set-to-Join-Dow-Jones-Industrial-Average-Vistra-to-Join-Dow-Jones-Utility-Average) | Nvidia, Sherwin-Williams | Intel, Dow |

For the following annual rebalance, review [the June 2026 change](https://press.spglobal.com/2026-06-23-Alphabet-Set-to-Join-and-Honeywell-International-to-Remain-in-Dow-Jones-Industrial-Average) and any later changes before appending a December 2026 roster.

## Linking to prices

`ticker` is a lookup key. `name` describes the issuer during the eligibility period. Sector assignments are broad historical groupings, reconstructed manually. Disney and Verizon enter Communication Services in 2018. Visa moves from Information Technology to Financials in 2023. These labels are approximate and do not constitute an official sector archive.

| Key | Historical identity and data checks |
|---|---|
| HWM | Original Alcoa (AA), later Arconic and Howmet. Today's AA is a 2016 spin-off. |
| HPQ | Hewlett-Packard before the 2015 separation of HPE. |
| MDLZ | Kraft Foods (KFT) before the 2012 spin-off. Avoid backfilling with Kraft Heinz. |
| RTX | United Technologies (UTX) through 2019. A 2020 holding crosses the Otis and Carrier separations and the Raytheon merger. |
| DD_OLD | Original E.I. du Pont, then trading as DD. This local identifier prevents accidental use of the other merger partner's historical prices. |
| DD | DowDuPont (DWDP) from September 2017. Some series under the modern DD ticker trace back to Dow Chemical. Check the predecessor before using pre-merger prices. |
| DOW | Dow Inc. began regular trading in April 2019 after separating from DowDuPont. The old Dow Chemical ticker was also DOW. |
| WBA | Walgreens Boots Alliance left the index in February 2024 and was taken private in 2025. Its historical membership remains in the file. |

Index membership and usable price history are separate checks. A missing or ambiguous series should be disclosed in the coverage report. For mergers and spin-offs, a provider's adjusted price series may approximate or omit the value of distributed shares. Verify each corporate action before relying on simulated returns.

# Strata Model lab · 15 years of US equity evidence

**The five-model ensemble trailed both broad ETFs.** From the December 31, 2020 close through December 31, 2025, its simulated $10,000 became **$13,879**, versus **$19,539 in SPY** and **$20,177 in QQQ**. It beat SPY in only one calendar year, 2022. Its worst peak-to-trough decline was also larger than SPY's. These results support continued paper research only.

The comparison uses 2011–2020 return observations for development and 2021–2025 for evaluation. The model fits exclude evaluation outcomes. The research team had already seen how these market years played out when developing the new study, so this is an exploratory backtest. Five annual selections provide limited evidence, especially when comparing many methods.

## Five complete calendar years

| Portfolio | Total return | Worst drawdown | Ending value |
|---|---:|---:|---:|
| **Ensemble** | **38.79%** | **−26.17%** | **$13,879** |
| SPY | 95.39% | −24.50% | $19,539 |
| QQQ | 101.77% | −35.12% | $20,177 |
| Prior year's 10 Dow leaders | 74.11% | −21.69% | $17,411 |
| Original Strata | 64.54% | −18.60% | $16,454 |
| Price and momentum | 60.10% | −25.85% | $16,010 |
| Financial statements | 39.95% | −33.84% | $13,995 |
| Public-float valuation | 27.62% | −29.94% | $12,762 |
| Historical news | 146.39% | −23.86% | $24,639 |
| Ridge | 60.60% | −23.35% | $16,060 |
| XGBoost | 46.32% | −34.99% | $14,632 |
| LightGBM | 38.57% | −35.43% | $13,857 |
| Random forest | 48.68% | −27.76% | $14,868 |
| Neural network | 44.19% | −25.34% | $14,419 |
| LightGBM without news | 49.72% | −34.52% | $14,972 |
| LightGBM without macro | 32.65% | −39.73% | $13,265 |

Three strong individual stocks illustrate the risk of choosing comparisons with hindsight. Microsoft returned **126.60%**, Apple **110.47%** and Nvidia **1,332.59%**. Their worst drawdowns were 37.15%, 33.36% and 66.34%, respectively. The prior-year Dow leaders provide a rule that could be followed in advance. SPY, QQQ and individual buy-and-hold comparisons exclude trading costs. Strategy accounts charge 0.10% of each dollar bought or sold and do not liquidate at the endpoint.

| Year | Ensemble | SPY | QQQ | Historical news |
|---|---:|---:|---:|---:|
| 2021 | 27.88% | 28.73% | 27.42% | 36.64% |
| 2022 | −15.86% | −18.18% | −32.58% | −8.28% |
| 2023 | 15.36% | 26.18% | 54.86% | 34.81% |
| 2024 | 7.42% | 24.89% | 25.58% | 26.46% |
| 2025 | 4.10% | 17.72% | 20.77% | 15.32% |
| 2026 through Dec 24 | 3.67% | 9.76% | 11.40% | 5.05% |

The partial 2026 row is excluded from the primary comparison. Across the latest **trailing five years**, from the last available close on or before December 24, 2021 through December 24, 2026, the ensemble gained **12.77%** versus **68.13%** for SPY and **76.82%** for QQQ. This alternative window starts on December 23, 2021 and rebases existing accounts.

## What the models learned

Each example is one eligible security on one monthly decision date. The learner estimates where its adjusted return will rank among peers over roughly the next 12 months. The price signal uses 253 closes through the penultimate trading day. The label starts at the next close and ends on the penultimate session of the same month one year later. Actual portfolios rebalance only at the December closing session and hold to the next December close. The target is relative performance. A high score can still result in a loss.

- **51,335 labeled examples**, 675 distinct ticker strings and 108 monthly training dates from December 30, 2010 to November 27, 2019. The latest training outcome is November 27, 2020. Because labels span a year, the last year of monthly starts before the first test signal must be omitted. Neighboring months share most of their return history.
- **105 inputs** include 59 price and risk measures, 14 fundamental, 6 valuation, 9 news and 17 market and economic inputs, including missingness flags. Financial inputs include earnings and sales acceleration. Downside volatility, drawdown and beta capture aspects of risk. The model does not directly optimize drawdown or predict a calibrated probability of beating SPY.
- **Four time-ordered validation blocks** cover monthly decisions from December 2015 through November 2019. A block's training labels must have ended before that block started. Seven Optuna trials used the first two blocks to select LightGBM settings. Scores from all four blocks determine the ensemble weights, which are moved halfway toward equal weights to limit concentration. These validation statistics are development results.
- **Five trained models** contribute ranks. Ridge receives 19.80%, XGBoost 21.03%, LightGBM 21.53%, random forest 25.32% and the neural network 12.32%. The final network has 48 and 16 hidden units. The ensemble's average validation rank correlation was 0.090. A positive result across the full ranking did not translate into superior returns on its top twelve holdings.
- **One annual list** contains 12 equal initial weights, at most two per sector and one per mapped issuer. Twenty is a hard ceiling. Alternative models are independent experiments. Their lists are never combined. Sector assignments use a current classification with manual assignments for former constituents and are an approximation. Missing or delisted names receive no replacement during the year.

## What the checks showed

In **5,000 randomized portfolios** with the same eligible names, size, issuer and sector constraints, execution dates and costs, the median five-year gain was **63.58%**. The 5th and 95th percentiles were **24.25% and 118.97%**. Only **16.92%** earned less than the ensemble. These trials share the same market environment. They are a descriptive comparison, not independent future trials.

The news result is especially fragile. The news-only learner uses both coverage and tone. It is eligible to pick a company if current or recent tone exists. Its average development rank correlation was only 0.016. These follow-up checks were chosen after inspecting the results.

| Same five years | Total return |
|---|---:|
| News-only learner | 146.39% |
| Exclude Facebook/Meta, Twitter and Nasdaq | 98.19% |
| Also exclude both Alphabet share classes and Gartner | 80.27% |
| Select by number of GDELT cluster mentions alone | 152.66% |
| Full LightGBM on companies with news coverage | 31.21% |
| Same coverage restriction, LightGBM without news inputs | 34.76% |

Platform and exchange mentions can be unrelated to the business. Popularity alone beat the news portfolio. The two matched-coverage rows compare predictions from separately trained models, restricting selection to the same covered companies. None of these results establishes that positive or negative text predicts stock returns. Promoting the best-looking historical model now would introduce selection bias.

## Where hindsight can still enter

1. **Universe and price history.** Dated S&P 500 snapshots contain 887 ticker strings in 102,592 member-months including warm-up and 2026. Of those rows, 99,287 have an uninterrupted lookback. Historical files recover many former constituents. Reused tickers, predecessor links, missing securities, corrected prices and incomplete merger proceeds remain risks. Within the eligible training period 1,223 of 52,558 rows lack an uninterrupted future price path and therefore lack a label. This can skew what the models learn. Portfolio selection never checks future price availability.
2. **Terminal quotes.** The base case carries the last mark, with write-offs for identified bank failures. The ensemble experienced one early endpoint, ATVI on October 13, 2023. Treating every terminal gap as a total loss lowers its return to **26.32%** and the news portfolio to **118.60%**. This deliberately extreme stress is separate from actual acquisition proceeds. See [all incidents](results/incidents.csv).
3. **Filings and economics.** The archive reconstructs 46,007 SEC quarterly and annual filings and amendments for 850 issuers, with a two-calendar-day filing lag. The 516-entry acceptance-time audit is separate. The model does not infer earnings surprises from 8-K publication dates. Valuation uses reported non-affiliate public float with a median age of 412 days. Philadelphia Fed historical vintages supply inflation, employment, production and unemployment. A conservative delay reduces revision risk. Retrospective corrections to public archives cannot be ruled out.
4. **News.** There are 154 archived GDELT days from February 2014 through November 2026. One sampled day per month, a 48-hour delay and matching to organization names result in tone for 64.2% of price-eligible rows in that span. Earlier news remains missing. FinBERT scored 12 recent issuer headlines for research. Personal X exports can be imported and scored locally. Neither recent headlines nor X posts enter the historical model. A complete, reliable 15-year social archive remains unavailable.
5. **Reproducibility.** A shorter-history replay exposed tiny floating-point differences that broke ties in rolling news counts. Rounding three-month means to seven decimals made every annual score reproducible from its cutoff. Repeating the same pre-2021 tuning procedure selected a different tree configuration. The earlier ensemble returned 40.82% and the earlier news model 136.35%. [Earlier numbers](results/pre_correction.csv) remain for audit. All main tables use the corrected run. VectorBT independently recalculated cumulative returns and drawdowns for all 19 daily series. This verifies the arithmetic only.

## Next independent observation

The original five-model rule from the corrected run is saved for a **2027 paper test**. As of December 27, 2026 the December 30 market close is pending. There are no 2027 positions yet. A timestamped local record can be written in the fixed pre-entry window. The workflow requires a manual run, with no brokerage access. An external timestamp is needed for independent proof. One further year alone would still be insufficient to establish a reliable advantage.

[Reproduction and paper instructions](README.md) · [Financial data](FUNDAMENTALS.md) · [News sources](NEWS.md) · [Annual picks](results/picks.csv) · [Test results](results/test.csv) · [Latest trailing five years](results/trailing.csv) · [Validation folds and settings](results/training.json)

# Forecasts and trading rules

The previous study tested aggressive permanent sales and found that a small reduction in forecast error could produce a large loss of equity exposure. For example, Phase 2 trial 39 invested just 22% on average. Its underlying model reduced squared probability error by 1.54%, yet the trading rule earned 3.85% annually against 14.97% for monthly resets. The [earlier training report](../phase2/ML.md) also shows that ranking skill and probability accuracy can differ.

The new study changes both what is predicted and how the forecasts are used. It tests returning capital to recovered holdings, bounded changes to position sizes and selection anchored in observable momentum. It omits sparse historical news from all predictors. It uses only one-, three- and six-month horizons, which have enough completed historical cohorts for every first-year fit. None of the 25 policies trades on a default ranking in place of an unavailable fit.

## How the 25 ranks enter the portfolio

| Trials | Models | Decision | Control |
|---|---|---|---|
| 96–100 | p01–p05 | Average the forecast rank and momentum rank for quarterly stock selection | Quarterly momentum |
| 101–105 | p06–p10 | Weight the annual momentum basket in proportion to 0.25 plus each forecast rank | Annual equal weights |
| 106–110 | p11–p15 | At monthly reviews halve a slot below the 25th percentile, then restore it if the forecast recovers | Monthly resets |
| 111–115 | p16–p20 | Weight the original eligible basket each month in proportion to 0.25 plus each continuation rank | Monthly resets |
| 116–120 | p21–p25 | Blend the forecast and momentum ranks equally for quarterly purchases | Quarterly momentum |

The portfolio rules live in [the plan](plan.py). Each model supplies a cross-sectional percentile every signal month. Higher always receives priority, with average ranks for tied scores. An annual strategy can use a six-month forecast for initial sizing even though it holds for a year. That mismatch is part of the economic test. Forecasts also enter separate combined policies.


## The historical tests

Eight of 25 model families improved forecast loss over the training constant for 2011–2025. All eight retained positive loss reductions for the overlapping 2021–2025 slice, joined by p18. The strongest relative loss improvement was p12. Predicting the lower tenth percentile of quarterly beta-adjusted returns reduced pinball loss by **7.10%** across the full period and **6.41%** over the recent years. The average monthly rank correlation with its realized beta-adjusted return was 0.0814 over 15 years. The largest average monthly rank correlation was 0.1299 for p02, the industry-relative top decile classifier.

These 25 tasks have different outcomes and loss functions. The percentages show how much better or worse each model did relative to its own simple comparator. They cannot measure the return advantage of a trading rule. A quantile model can learn to recognize wider return distributions without predicting a higher average payoff. The trading tests count fees, constrained position sizes and how much capital remains in cash.

## Exact outcomes and forecast diagnostics

Denote the cumulative return from the simulated entry close through the close h months later by R(h). Let S(h) be SPY's return for that interval, E(h) be R(h) less S(h), and L(h) the equal-weight return of stocks above the 80th percentile of skip-month momentum on the signal date. The extra switching hurdle is 0.20 percentage points, an approximation to the cost of selling and buying. The annualized volatility measure uses the trailing 126 daily returns with a 10% floor. Its h-month equivalent scales by the square root of h divided by 12. Industry refers to the historical SEC industry grouping.

**Loss reduction** is one minus the ratio of model loss to comparator loss over matched forecasts. Every comparator is fitted only on the same available training rows. Binary outcomes use Brier loss against the training frequency, quantiles use pinball loss against the corresponding training quantile, and regressions use squared error against the training mean. The simple comparators use unweighted training observations. Rank IC is the equal-weight average of monthly Spearman correlations with the realized target, omitting undefined months. The [diagnostic file](models/diagnostics.csv) includes sample counts. The [monthly file](models/reliability.csv) reports losses, observed and predicted means and monthly rank correlation.

| Model | Estimator | Outcome | Loss reduction | Rank IC | 2021–25 loss reduction |
|---|---|---|---:|---:|---:|
| p01 | Ridge | R(3) less industry median, capped at ±50 percentage points | -0.742% | -0.0153 | -0.453% |
| p02 | Logistic | R(3) above the 90th percentile in the industry | +1.800% | 0.1299 | +1.753% |
| p03 | Boosted regression | E(3) divided by half the trailing annualized downside deviation floored at 7%, capped at ±4 | -0.371% | -0.0049 | -0.391% |
| p04 | Boosted quantile | 25th percentile of E(3) | +1.347% | 0.0157 | +0.947% |
| p05 | Boosted classifier | R(3) exceeds L(3) by more than switching costs | -0.398% | -0.0071 | -0.356% |
| p06 | Boosted regression | Industry percentile of R(6) | -0.491% | 0.0040 | -0.134% |
| p07 | Ridge | E(6) capped at ±50 points, with triple training weight for momentum leaders | -0.997% | 0.0111 | -0.488% |
| p08 | Logistic | Both E(3) and E(6) exceed switching costs | -0.783% | -0.0041 | -0.797% |
| p09 | Boosted regression | E(6) limited to the range from zero to 50 points | +1.943% | 0.0507 | +2.045% |
| p10 | Ridge | E(6) capped at ±50 points, with a double penalty for negative values | -0.580% | 0.0169 | -0.421% |
| p11 | Boosted classifier | R(1) at least the negative of one month of prior volatility | -4.754% | 0.0118 | -3.836% |
| p12 | Boosted quantile | 10th percentile of R(3) less trailing beta times S(3), with beta limited to −1 through 3 | +7.105% | 0.0814 | +6.410% |
| p13 | Boosted regression | Negative square of E(6) divided by six-month volatility, with the ratio bounded to −3 through zero before squaring | +0.425% | 0.0600 | +0.873% |
| p14 | Logistic | R(3) at least L(3) less ten points | +1.359% | 0.1255 | +0.909% |
| p15 | Ridge | E(3) limited to −50 points through zero, with extra training weight in turbulent markets | +0.866% | 0.0581 | +0.005% |
| p16 | Logistic | R(1) at least L(1) less switching costs | -0.473% | 0.0008 | -0.375% |
| p17 | Boosted classifier | No reversal from E(1) above zero to E(3) below −5 points | +0.154% | 0.0441 | +0.149% |
| p18 | Ridge | Mean monthly cross-sectional percentile across R(1), R(3) and R(6), less a third of its range | -0.294% | 0.0542 | +0.007% |
| p19 | Boosted regression | Second quarter log excess return less first quarter log excess return, capped at ±0.5 | -0.266% | -0.0051 | -0.178% |
| p20 | Ridge | Minimum of E(1), E(3) and E(6) capped at ±50 points | -0.577% | 0.0931 | -1.328% |
| p21 | Boosted regression | Inverse hyperbolic sine of 10 times E(3), recent dates weighted more heavily | -0.902% | -0.0250 | -0.794% |
| p22 | Logistic | E(3) above three points, using financial predictors only | -0.216% | 0.0196 | -0.336% |
| p23 | Boosted regression | R(3) less the industry median, divided by prior three-month volatility and capped at ±3 | -0.492% | -0.0158 | -0.179% |
| p24 | Boosted classifier | R(3) beats both zero and SPY by more than switching costs | -2.815% | -0.0058 | -0.408% |
| p25 | Ridge ensemble | Cross-sectional percentile of R(3) estimated by three staggered regressions | -1.099% | -0.0115 | -0.700% |

## Timing and training details

- The shared [input archive](../phase2/inputs.parquet) contains 93,538 stock-months. Each December a model refits on the latest 108 eligible monthly cohorts or as many as were available, with a minimum of six. In the earliest fold, 2011, six to eleven cohorts were eligible. This very short early history limits confidence despite having many stocks per date. Fits never change inside their 12-month evaluation window. New market data and dated filings can change scores each month.
- The feature observation, simulated entry, horizon end and known date of **each required outcome** must precede the fit signal. Cross-sectional training targets use only this available subset. A future removal, delayed settlement or missing return is never supplied as a predictor. All 375 model-year fits succeeded. The 180 test signals contain 88,090 candidates and 2,202,250 model scores, of which 2,159,127 have matched outcomes through December 31, 2025. No 2026 or 2027 prices entered the historical models.
- The [manifest](models/manifest.json) lists all individual predictors, methods and feature sets. The compact set covers momentum, risk, price trend, profitability, leverage, growth, accruals and valuation. The peer set subtracts the current industry's mean of each compact predictor on that signal date. The stress model adds interactions with market breadth and implied volatility. The broader stock set omits common market variables. The financial set includes missingness indicators and statement ages. Backtest features and trading prices inherit the archive's [coverage limitations](../phase2/REPORT.md).
- Each observation begins with weight inversely proportional to its eligible cohort size, giving equal total mass to each monthly cohort. p07 triples weights above the 80th momentum percentile, p15 triples them above 20% trailing quarterly annualized SPY volatility and p21 uses a 36-month half-life. Weights are normalized to mean one before fitting. All standardization occurs inside training windows. Ridge penalties equal 2% of row count. Logistic regularization uses C = 100 divided by row count. The boosted models use 32 deterministic LightGBM trees with seven leaves, depth three, at least 120 rows per leaf and a 0.055 learning rate. The [training ledger](models/training.csv) records dates, counts and comparator values.
- The p25 ensemble partitions training signals by month modulo three. Within a partition, adjacent quarterly returns can share the endpoint close but have no common return interval. A separate ridge model is fit for each partition and forecasts are averaged. The three partitions remain correlated. For p19, the log return spread at six months less twice the spread at three months gives the difference between the two quarters. The stock's cumulative value is floored at 0.001 per starting dollar before taking logs.
- Ranking performance in the full archived universe may not hold inside a small momentum portfolio. L(h) includes the evaluated stock when it qualifies, as a potential part of the alternative basket. The industry and momentum reference returns can be biased when some outcomes are unavailable. Tiny peer groups have coarse ranks. Repeated monthly observations share holdings, outcomes and market shocks. The recent years overlap the full sample, which has informed previous hypotheses. These results are exploratory.

## Reproduce the forecasts

From the project root in the research environment, run the following commands. Existing artifact files are checked for byte equality. A mismatch stops the rebuild. The forecasts never modify paper accounts.

```sh
export OPENBLAS_NUM_THREADS=1
python -B -m phase3.ml
python -B -m unittest -v phase3.test_ml
```

The [tests](test_ml.py) perturb late or unavailable outcomes and future features, verify delayed peer labels, check target definitions, re-create each cross-sectional rank, verify artifact hashes and independently reconstruct all p01 forecasts for the 2025 portfolio year via weighted normal equations. The [independent audit](check.py) separately checks cohort membership, losses and timing across all 25 objectives. Model improvement alone does not establish that a strategy can beat its benchmark.


# Phase 2 prediction models

The selling models ask which stocks are most vulnerable if held longer. Each model learns from all eligible stocks at past monthly signals. A lower score means less reason to keep holding a stock. The account simulator applies its own decision rules, trading limits and costs. Forecast quality here measures the prediction problem before those portfolio decisions.

**Key result.** Among the five selling models, only ml04 improved on a constant forecast over the full history. This classifier predicts whether a stock will avoid the worst fifth of six-month returns. It reduced squared probability error by 1.54% over 2011–25 and 1.41% over 2021–25. The one-month loss classifier ml01 had 23.33% more error than its comparator over the full history. None of the five models for holding periods improved on their comparators in either window.

## When a forecast is available

- [Panel construction](inputs.py) supplies 93,538 monthly rows from December 2009 through November 2025. The 54 predictor columns start with `x_`. They describe price trends and risk, dated financial filings, valuation, archived news tone, missing inputs and market conditions. See [the manifest](models/manifest.json) for every feature. Identity, future returns and outcome availability dates are excluded from the predictors.
- Every December the models refit on the most recent 108 eligible monthly cohorts, or all available cohorts if fewer. A cohort contains stocks observed at the same signal date. Each training row needs its feature date, entry date, return horizon end and date the outcome became known **strictly before** the December signal. This applies to every horizon in a composite target. Missing returns stay out of training. Return ranks are computed only among eligible outcomes for that signal.
- Each fit is held fixed for 12 signals from December through November. Predictor values update monthly. The December 2024 signal on the 30th, for example, trained ml04 on 52,829 eligible observations from June 2015 through May 2024. The latest six-month outcome became known on November 29, 2024. The model then scored 5,971 rows for the 2025 portfolio year.
- A model needs six matured cohorts and at least two distinct target values. Otherwise the simulator receives the panel's skip-month momentum rank. This occurred only for ml09, ml18 and ml20, from December 30, 2010 through November 29, 2011 inclusive. Each used that fallback for 5,577 candidates across all 12 signals of the 2011 portfolio year. The raw learned forecast stays missing on those rows.
- Across 180 signals, the simulator received 88,090 stock-month rows with 20 scores per row. There were 297 fitted model-years and three fallback model-years. For each learned model, higher raw forecasts correspond to higher monthly percentile ranks, with ties sharing the average rank.

## Targets

Let R(h) be the stock's cumulative return for h months from the entry close, E(h) its return less SPY's cumulative return over the same dates, and Q(h) the cross-sectional percentile of R(h). Conditions below are binary probability targets. Quantile models predict a conditional return quantile given the inputs. The horizon models compare forward outcomes at fixed dates. They do not estimate an optimal stopping rule or the proceeds from reinvesting after selling.

| Model | Use | Estimator | Target |
|---|---|---|---|
| ml01 | Sell | Logistic | R(1) ≥ 0 |
| ml02 | Sell | Boosted classifier | E(3) ≥ −5 percentage points |
| ml03 | Sell | Ridge | E(3) |
| ml04 | Sell | Boosted classifier | Q(6) > 20% |
| ml05 | Sell | Logistic | R(3) ≥ −10% |
| ml06 | Buy | Boosted regression | Q(1) |
| ml07 | Buy | Logistic | Q(3) > 80% |
| ml08 | Buy | Boosted regression | E(6) |
| ml09 | Buy | Ridge | Q(12) |
| ml10 | Buy | Boosted quantile | 80th percentile of R(3) |
| ml11 | Downside | Boosted quantile | 10th percentile of R(1) |
| ml12 | Downside | Logistic | R(6) ≥ −15% |
| ml13 | Downside | Boosted regression | min(R(3), 0) |
| ml14 | Downside | Ridge | −min(E(6), 0)² |
| ml15 | Downside | Boosted quantile | 20th percentile of R(6) |
| ml16 | Horizon | Logistic | E(3) > E(1) |
| ml17 | Horizon | Boosted classifier | E(6) > E(3) |
| ml18 | Horizon | Ridge | E(12) − E(6) |
| ml19 | Horizon | Boosted regression | Mean of E(1), E(3) and E(6) |
| ml20 | Horizon | Logistic | max(E(6), E(12)) > max(E(1), E(3)) |

Scikit-learn's linear models standardize each feature using only the training window. Ridge uses α = 150. Logistic regression uses C = 0.02. LightGBM uses deterministic single-threaded fitting with seed 8441, 36 trees, depth 4, at most 12 leaves, a minimum of 100 rows per leaf, learning rate 0.06, 63 bins and L2 penalty 1. No hyperparameter search or validation-based early stopping was used.

## Forecast diagnostics

**Loss reduction** is one minus the ratio of model loss to a constant forecast's loss, pooled over matched stock-months. Positive values favor the model. Each comparator comes from that model-year's training data. Binary forecasts use Brier loss against the training event rate. Quantile forecasts use pinball loss against the matching training quantile. Other forecasts use squared error against the training mean.

**Rank IC** is the equal-weighted mean of monthly Spearman correlations between the forecasts and realized target values, ignoring months with undefined correlations. For quantile models the correlation uses observed returns. Good rankings can coincide with poor probability estimates. For example, ml12 ranks downside events relatively well but over the full period its Brier loss exceeds its comparator's by 8.31%.

Both windows end on December 31, 2025. The five-year slice groups forecasts by portfolio year, beginning with the December 2020 signal. Only learned forecasts paired with outcomes known by the end date enter the table. Long horizons therefore lose recent months. The last column counts matched stock-months in the five-year slice.

| Model | 2011–25 loss reduction | Rank IC | 2021–25 loss reduction | Rank IC | 5y cases |
|---|---:|---:|---:|---:|---:|
| ml01 | -23.329% | 0.0285 | -19.986% | 0.0230 | 29,770 |
| ml02 | -0.005% | 0.0759 | 0.214% | 0.0443 | 28,734 |
| ml03 | -3.790% | -0.0051 | -1.343% | 0.0041 | 28,734 |
| ml04 | 1.540% | 0.1411 | 1.413% | 0.1334 | 27,178 |
| ml05 | -10.090% | 0.1645 | -16.230% | 0.1444 | 28,734 |
| ml06 | -0.313% | 0.0145 | -0.519% | -0.0169 | 29,770 |
| ml07 | 0.717% | 0.1065 | 1.424% | 0.1259 | 28,734 |
| ml08 | -0.077% | 0.0278 | -0.027% | 0.0166 | 27,178 |
| ml09 | -3.902% | 0.0100 | -2.240% | 0.0105 | 24,091 |
| ml10 | 2.008% | 0.0077 | 0.751% | 0.0192 | 28,734 |
| ml11 | 1.991% | 0.0027 | 2.948% | -0.0100 | 29,770 |
| ml12 | -8.314% | 0.1764 | -12.951% | 0.1541 | 27,178 |
| ml13 | -16.528% | 0.1117 | -5.120% | 0.0878 | 28,734 |
| ml14 | -0.645% | 0.0821 | 0.750% | 0.0707 | 27,178 |
| ml15 | 0.400% | 0.0191 | 3.027% | 0.0138 | 27,178 |
| ml16 | -1.295% | 0.0020 | -0.450% | 0.0059 | 28,733 |
| ml17 | -0.803% | 0.0127 | -0.381% | -0.0020 | 27,176 |
| ml18 | -19.944% | 0.0138 | -37.801% | 0.0047 | 24,089 |
| ml19 | -0.471% | 0.0267 | -0.444% | 0.0168 | 27,175 |
| ml20 | -8.794% | -0.0072 | -13.037% | -0.0034 | 24,086 |

Five of the 20 models reduced full-period loss. The five-year window is a subset of this previously examined historical period. Adjacent months share outcomes, stocks share market shocks and the 20 hypotheses provide many chances for apparent success. Missing or unresolved security histories can also bias the measured error. These results are exploratory. They do not establish a statistically reliable trading edge.

## Reproducing the evidence

Run from the project root with the prepared [input panel](inputs.parquet). The fit command replaces only the generated Phase 2 prediction files. It never updates the 2027 paper experiment.

```sh
OPENBLAS_NUM_THREADS=1 .venv/bin/python -B -m phase2.ml
OPENBLAS_NUM_THREADS=1 .venv/bin/python -B -m unittest phase2.test_ml -v
```

- [Training history](models/training.csv) records cutoff dates, latest availability, sample sizes, fallback flags and constant forecasts.
- [Scores](models/scores.parquet) contain the monthly ranks used by the simulator. [Raw forecasts](models/predictions.parquet) preserve the corresponding model outputs, excluding fallback predictions.
- [Full-period diagnostics](models/diagnostics.csv) count unavailable outcomes separately. [Monthly diagnostics](models/reliability.csv) support recomputing the five-year figures. Filter to `year >= 2021`, group by model and calculate `1 - sum(n * error) / sum(n * baseline_error)` alongside the mean of `rank_ic`.
- [The manifest](models/manifest.json) records source and output hashes, feature names, objective definitions and library versions. Refit from [the code](ml.py) and the hashed panel to recreate the forecasts. Individual estimators are not serialized.
- [Tests](test_ml.py) check maturity rules, target direction, future-label perturbations, ordering, artifact integrity, rank alignment and an independent replay of the 2025 one-month sell model.


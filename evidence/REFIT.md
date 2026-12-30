# Sensitivity to SEC publication dates, 2021–2025

**Trial 04's lead over SPY disappeared under both date policies.** It still beat the original ranking blend under both. These are paired replays of five previously studied annual decisions. They supply no independent test of future returns.

| Five-year return after costs | Original data | Corrected dates | Confirmed accessions only |
|---|---:|---:|---:|
| Trial 04, probability + upside − drawdown | +151.18% | +70.60% | +89.63% |
| Original ranking blend | +45.23% | +16.39% | +20.62% |
| Beat-SPY probability | +90.83% | +73.55% | +57.07% |
| Upside quantile | +91.20% | +93.95% | +97.99% |
| Smallest expected drawdown | +51.96% | +47.82% | +42.00% |
| SPY, before costs | +95.39% | +95.39% | +95.39% |

For Trial 04 the corrected fit retained 38 of 60 original security-year choices. It beat SPY twice, down from five times. The stricter fit retained 43 and beat SPY four times. The largest corrected change occurred in 2025, when five replacements coincided with a decline from +25.29% to +1.29%. None of the Trial 04 paths relied on unresolved closing marks.

## What changed

The [accounting audit](README.md) generated two sets of raw statement replacements. Corrected uses the latest observed filing or acceptance date with a two-day lag, excludes superseded reports and quarantines conflicting registrants. Confirmed also drops filings without a second source. The extra restriction can introduce coverage bias.

Re-ranking securities each month propagates one issuer's changes to others. The corrected policy changed ranked inputs for 4,371 to 8,276 training examples per annual fit. Its five December scoring panels stayed identical. Differences therefore came through training and calibration. The confirmed policy also changed scoring inputs. These results measure sensitivity to the historical inputs and fitted trees. They cannot isolate the economic impact of any particular filing.

## Reproduction

From the project root, use the lab environment and Node.js 18 or later. Regenerate missing campaign caches using the first command. The refit locates both caches by campaign state and checks their digests. The second command rebuilds the accounting overlays. The third refits the models from scratch.

```sh
STRATA_PYTHON="$PWD/.venv/bin/python" node campaign/launch.cjs 50
.venv/bin/python -B evidence/audit.py
.venv/bin/python -B evidence/refit.py
.venv/bin/python -B -m unittest discover -s evidence -p 'test_*.py'
```

The refit checks the unchanged outcomes and original ranked financial columns against the campaign cache. It reuses other columns unchanged. The calibration history starts with 2017 predictions. Each of the five annual fits uses the existing 105-feature, three-target LightGBM specification, the latest 108 matured months and the prior three completed annual forecasts for logistic calibration. Random seeds and hyperparameters remain fixed. No valuation supplements enter training.

Before either sensitivity replay, the original fit must match all 2,483 candidate scores, campaign orders and daily paths. The simulator reads the unchanged annual tape, charges 10 basis points on net purchases and sales, and uses 12 equal slots with issuer and industry caps. The original ranking blend and Trial 04 reproduce their published daily curves. The separate probability-only control ends at $19,082.65, $1.30 above the earlier ticker-based ledger. Campaign accounting nets the FB-to-META carry by security ID. The same convention applies to every policy. The published assumptions about failed banks and DRE distributions still apply.

The [summary](refit_summary.csv), [annual replacements](refit_annual.csv), [orders](refit_trades.csv), [cohorts](refit_cohorts.csv), [prediction errors](refit_error.csv), [candidate scores](refit_scores.csv.gz) and [daily paths](refit_replay.json) are research outputs. No 2027 training, prospective signals or model changes were performed.

# Sensitivity to missing annual outcomes

Fixed 2021–25 forecasts. Lower Brier scores indicate smaller squared probability errors.

| Scenario | Security-years | Beat SPY | Model Brier | Baseline Brier |
|---|---:|---:|---:|---:|
| Original observed | 2467 | 38.02% | 0.230866 | 0.240680 |
| With supported scenarios | 2480 | 38.02% | 0.230904 | 0.240700 |
| All unknowns trail SPY | 2483 | 37.98% | 0.230769 | 0.240671 |
| All unknowns beat SPY | 2483 | 38.10% | 0.231146 | 0.240755 |

Across all 65,536 possible win/loss assignments for the 16 missing forecasts, the model Brier score minus the baseline ranges from -0.010237 to -0.009009. Negative values favor the model.

The evidence supports 13 conditional comparisons, including 5 above SPY. Unresolved tickers are FRC, SBNY, SIVB.

The original blend selected none of these 16 security-years. Other trials can hold them. See the [separate campaign audit](CAMPAIGN.md).

See [assumptions](README.md), [inputs](evidence.csv) and [individual results](scenarios.csv).

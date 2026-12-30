# Post-hoc replay | 2016–2020

The sales-growth rule earned **+29.33%** over the earlier five years versus **+101.99%** for SPY. It beat SPY only in 2017. In the later 2021–2025 campaign it earned +182.96%. The earlier result is evidence of sensitivity to market conditions and the choice of dates.

| Portfolio | Net return | Worst drawdown | Return at 50 bps | Unresolved holdings | Zero-value stress |
|---|---:|---:|---:|---:|---:|
| 04 · Forecast levels | +100.01% | −39.64% | +93.67% | 1 | +82.18% |
| 11 · Momentum | +96.60% | −39.13% | +90.34% | 3 | +67.72% |
| 17 · Sales growth | +29.33% | −45.23% | +24.89% | 1 | +24.16% |
| 48 · Trend switch | +102.28% | −39.13% | +95.45% | 3 | +72.56% |
| 49 · Volatility switch | +92.82% | −57.84% | +87.04% | 2 | +74.08% |
| Original blend | +25.07% | −41.62% | +20.97% | 2 | +10.80% |
| SPY | +101.99% | −33.72% | — | 0 | — |
| QQQ | +192.64% | −28.56% | — | 0 | — |

**Trial 48 barely exceeded SPY in this window.** Its $10,000 balance finished $29.31 ahead, with a larger drawdown. Switching at the end of 2018 was the only deviation from momentum at the five decisions. The 63-session annualized SPY volatility never exceeded 25% at the decisions, so trial 49 always used the upside forecast. This replay cannot establish the value of its defensive switch.

## Timing and limitations

The signal close was December 30, 2015 for the first basket. The account ran from the December 31, 2015 close to December 31, 2020. Each model portfolio held 12 equal positions with the campaign's issuer and industry limits. Purchase and sale costs were 10 basis points per dollar, with separate 50 basis point sensitivity. Benchmarks use adjusted closes without fees. The same historic rolling fits and eligible rosters were used with no retraining. The six approaches were selected after reviewing the main period.

The holding years are disjoint from 2021–2025. The earlier observations were already used for training and calibration in the later study, so they cannot serve as independent validation. The original blend and trial 04 use uncalibrated probabilities through 2019. Only the 2020 fit could calibrate on three completed years, 2016–2018. Training history expanded from 48 to 96 monthly cohorts. Trial 17 had nonmissing sales growth for all its picks, although 298 of 2,446 candidate rows lacked the input.

Thirty-four candidate returns were unresolved. No entry was unfilled. Flat terminal marks affected RAI for 04, SWN, SE and ARNC for 11 and 48, FTR for 17, SWN for 49 and MYL and CXO for the blend. Trial 49 also held JWN with 33 missing interior closes and a known endpoint. One-day gaps for LLL and TSS also required temporary carry. Missing prices can suppress drawdowns. Zero-value stress writes every unresolved position's terminal value to zero, including JWN, as a deliberately severe scenario. The CSVs show a second scenario multiplying those terminal marks by 1.5. Neither scenario is a verified delisting return.

## Reproduction

Run `python -B -m checks.earlier` from the project directory. The script calls the original data preparation, valuation and campaign selection and accounting code. It checks the dated model and roster inputs, matches all original blend orders and verifies the paper seal before and after the replay. Only files in checks are written.

[Summary](earlier_summary.csv) · [Annual results](earlier_annual.csv) · [Signals and coverage](earlier_dates.csv) · [Position exceptions](earlier_positions.csv) · [Daily paths](earlier_daily.csv)

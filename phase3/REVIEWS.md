# Review journal • Phase 3

Every tenth trial generated a checkpoint before the next batch. The interpretations here were written after the run and include follow-up diagnostics. The [journal](runs/journal.json) retains all trials regardless of outcome.

## [Trials 1–10](runs/review-010.json)

Halving after a gain protected little. Trial 6 used the stock’s prior volatility to allow normal fluctuations and brought drawdown below 30%, giving up 2.77 points of annualized return.

0 improved annualized returns versus their own controls and 0 improved both returns and drawdown. 0 beat their controls at higher costs. #3 led at 14.48% annualized. #6 had the shallowest decline at -29.85%. 7 position intervals had unresolved marks.

Proceed to selling with unchanged rules.

## [Trials 11–20](runs/review-020.json)

Trend bands in trial 11 reduced drawdown by 10.80 points. Trial 18 was the only dedicated exit rule to increase annualized returns, by just 0.19 points.

1 improved annualized returns versus their own controls and 1 improved both returns and drawdown. 1 beat their controls at higher costs. #18 led at 15.16% annualized. #11 had the shallowest decline at -29.44%. 9 position intervals had unresolved marks.

Proceed to selling with unchanged rules.

## [Trials 21–30](runs/review-030.json)

Trial 22 sold relative laggards in weak markets. Its drawdown was 28.50%, nearly identical to 28.57% for the original basket scaled to the same exposure. Most of the protection came from holding cash.

0 improved annualized returns versus their own controls and 0 improved both returns and drawdown. 0 beat their controls at higher costs. #21 led at 14.97% annualized. #22 had the shallowest decline at -28.50%. 7 position intervals had unresolved marks.

Proceed to fundamentals with unchanged rules.

## [Trials 31–40](runs/review-040.json)

Adding cash flow valuation in trial 39 raised annualized return by 1.56 points over quarterly momentum, but the worst decline deepened to 49.79%.

2 improved annualized returns versus their own controls and 1 improved both returns and drawdown. 2 beat their controls at higher costs. #39 led at 14.10% annualized. #37 had the shallowest decline at -33.13%. 14 position intervals had unresolved marks.

Proceed to fundamentals with unchanged rules.

## [Trials 41–50](runs/review-050.json)

Trial 48 paired profitability with conservative investment. Drawdown improved by 5.60 points, while annualized growth improved only 0.30 points.

1 improved annualized returns versus their own controls and 1 improved both returns and drawdown. 1 beat their controls at higher costs. #48 led at 12.84% annualized. #44 had the shallowest decline at -32.54%. 11 position intervals had unresolved marks.

Proceed to fundamentals with unchanged rules.

## [Trials 51–60](runs/review-060.json)

Cutting exposure after a large daily market decline reduced the worst loss in trial 60. Waiting for a decline gave up 1.50 points per year.

1 improved annualized returns versus their own controls and 1 improved both returns and drawdown. 1 beat their controls at higher costs. #60 led at 13.48% annualized. #56 had the shallowest decline at -31.68%. 10 position intervals had unresolved marks.

Proceed to market risk with unchanged rules.

## [Trials 61–70](runs/review-070.json)

Trial 63 trimmed 40% when volatility accelerated. It lost just 0.06 points of annualized return but 1.64 points relative to its own base run under the higher fee assumption.

0 improved annualized returns versus their own controls and 0 improved both returns and drawdown. 0 beat their controls at higher costs. #63 led at 14.92% annualized. #61 had the shallowest decline at -31.34%. 10 position intervals had unresolved marks.

Proceed to market risk with unchanged rules.

## [Trials 71–80](runs/review-080.json)

Trial 72 cut exposure when inversion coincided with a negative market quarter. It was the sole dedicated market rule to beat the monthly control. Trial 80 scaled leader weights by downside deviation and beat SPY in 11 of 15 years.

6 improved annualized returns versus their own controls and 6 improved both returns and drawdown. 6 beat their controls at higher costs. #80 led at 17.84% annualized. #75 had the shallowest decline at -29.50%. 10 position intervals had unresolved marks.

Proceed to sizing with unchanged rules.

## [Trials 81–90](runs/review-090.json)

Trial 82 used profitability and downside risk. At 17.64% annualized it still experienced a 39.91% peak-to-trough loss. Trial 89 was one of just two strategies to beat SPY after leaving both NVIDIA and AMD slots in cash.

5 improved annualized returns versus their own controls and 5 improved both returns and drawdown. 4 beat their controls at higher costs. #82 led at 17.64% annualized. #86 had the shallowest decline at -37.05%. 9 position intervals had unresolved marks.

Proceed to sizing with unchanged rules.

## [Trials 91–100](runs/review-100.json)

Trial 94 weighted initial momentum leaders using earnings yield and profitability. It led the entire study on growth, but annual rank weights alone earned 18.88% with a shallower decline.

2 improved annualized returns versus their own controls and 1 improved both returns and drawdown. 2 beat their controls at higher costs. #94 led at 18.78% annualized. #96 had the shallowest decline at -35.49%. 10 position intervals had unresolved marks.

Proceed to machine learning with unchanged rules.

## [Trials 101–110](runs/review-110.json)

The strongest reduction in predictive loss came from the downside model in trial 107. Trading it earned 11.20% annually against 14.97% for its control. Better forecasts alone could not establish profitable execution.

2 improved annualized returns versus their own controls and 1 improved both returns and drawdown. 2 beat their controls at higher costs. #104 led at 16.38% annualized. #109 had the shallowest decline at -30.72%. 10 position intervals had unresolved marks.

Proceed to machine learning with unchanged rules.

## [Trials 111–120](runs/review-120.json)

Trial 111 sized holdings using a forecast of the benefit of staying invested. It added 0.86 points annually at base costs. The 50 bp scenario reduced its return to 13.78%.

6 improved annualized returns versus their own controls and 6 improved both returns and drawdown. 4 beat their controls at higher costs. #111 led at 15.84% annualized. #119 had the shallowest decline at -34.83%. 11 position intervals had unresolved marks.

Proceed to defense with unchanged rules.

## [Trials 121–130](runs/review-130.json)

Trial 128 put stress reserves in long Treasuries. The annualized gain relative to idle cash was 0.27 points and drawdown worsened by 2.77 points.

9 improved annualized returns versus their own controls and 5 improved both returns and drawdown. 5 beat their controls at higher costs. #128 led at 15.09% annualized. #124 had the shallowest decline at -31.20%. 10 position intervals had unresolved marks.

Proceed to defense with unchanged rules.

## [Trials 131–140](runs/review-140.json)

Trial 140 achieved the shallowest drawdown of the study, 23.19%. Its 10.67% annualized return lagged SPY. Trial 138 returned more but breached the drawdown objective.

6 improved annualized returns versus their own controls and 4 improved both returns and drawdown. 4 beat their controls at higher costs. #138 led at 16.47% annualized. #140 had the shallowest decline at -23.19%. 8 position intervals had unresolved marks.

Proceed to combinations with unchanged rules.

## [Trials 141–150](runs/review-150.json)

Trial 146 had the best Sharpe ratio, 0.93. A follow-up with identical stock trades and bills instead of gold earned 15.42% annually with a 22.50% worst decline. No registered result survived correction for multiple comparisons.

4 improved annualized returns versus their own controls and 4 improved both returns and drawdown. 2 beat their controls at higher costs. #146 led at 17.61% annualized. #146 had the shallowest decline at -26.97%. 4 position intervals had unresolved marks.

Run paired tests and independent audit.

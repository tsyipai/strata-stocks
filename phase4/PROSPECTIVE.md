# Future evidence for trial 163

**Status on December 28, 2026** · Research nomination only. Zero observations. No account, order or task was added. All seven paper portfolios remain separate. This protocol cannot retroactively turn an old backtest into new evidence.

## Question

Can news tone add value after accounting for which companies receive coverage and how their prices moved? The [ranking rule](PROTOCOL.md) picked [trial 163](nomination.json) before the follow-up diagnostics. Keep it even if other strategies subsequently look better.

## Timing and comparisons

- Start with the first complete calendar year whose opening signal and all sources can be recorded in time after registration. Run three consecutive calendar years. Record attempts, including every missed window. No retrospective choices or replacement of failed years. Missing formation records invalidate the year. Show any failed years in the final report.
- Freeze the ordered inputs, released timestamps, security and issuer identifiers, sector classification, membership vintage, decision reports and checksums before the next session opens. Record actual capture time alongside source time. No observation delivered after the signal enters that decision. Keep the forecast timestamp independent of the later closing prices. The present workspace hash is local and cannot independently certify publication.
- For every security eligible on the penultimate December trading day, require 253 valid adjusted closes through that day and a dated issuer ID. Rank the return from 252 to 21 sessions before the signal, with average percentile ranks for ties. For covered names, add 0.225 times the sum of the current 21-session return percentile and the sampled tone percentile minus one. Missing tone contributes no adjustment. Use the [existing sample and lag](../lab/NEWS.md), including the third-Wednesday fallback order and 48-hour delay. Archive raw observations and positive and negative matches. Reject an unavailable or stale news archive for the primary comparison. No Twitter proxy.
- Hold 12 stocks at equal weights. Resolve ties by ticker. Limit one stock per issuer and two per historical industry. Review monthly at the penultimate session, trade the following close and retain only eligible original names until annual reselection. Leave empty slots in cash. Require at most 20 distinct securities and symbols per portfolio year. No margin or new discretionary decisions.
- Compare with the same covered-name rule retaining the return adjustment and setting tone to the median, with unadjusted momentum, and with SPY and QQQ. Start at $10,000 per rule. Use 0.10% and 0.50% on both purchases and sales, fractional positions, no taxes and no cash interest. Record unfilled orders and total-return paths. Log unresolved actions and show a zero-recovery bound. Keep source revisions in a separate report.
- Primary outcome is the full-period annualized net gap versus the coverage-matched price rule. Also report each year's gap, maximum drawdown, daily Sharpe, turnover, benchmark performance, concentration and exposure to missing data. A positive three-year gap would warrant continued evaluation. A nonpositive gap or worse loss than the comparator weighs against the news feature. Three annual observations are insufficient to establish a stable advantage.

The [study registry](plan.json) fixes the historical orders. A future collection process must keep its own timestamped records outside the existing experiment. No scheduled 2027 job is a trial 163 collector.

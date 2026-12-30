"""Fix economic comparisons independently of simulated account outcomes."""
from pathlib import Path
from .ml import OBJECTIVES

BASE=Path(__file__).resolve().parent
ETFS=['BIL','SHY','IEF','TLT','GLD']
def spec(signal='momentum',freq=12,weight='equal',exit='none',regime='none',defense='none',reserve=0.):
    return dict(signal=signal,freq=freq,method='rotate' if freq==4 else 'hold',
        weight=weight,exit=exit,regime=regime,defense=defense,reserve=reserve,
        size=12+(len(ETFS) if defense!='none' else 0),limit=2)

controls=dict(annual=spec(freq=1),reset=spec(),quarterly=spec(freq=4),rank_annual=spec(freq=1,weight='rank'),
    growth_reset=spec(signal='growth'),cashflow=spec(signal='cashflow',freq=4),
    stress_cash=spec(regime='consensus'),vol_cash=spec(regime='target'),fixed_cash=spec(reserve=.2),
    quarter_blend=spec(signal='growth_mom',freq=4))
rules=[]
def add(title,idea,control='reset',**kwargs):
    n=len(rules)+1
    group=next(g for top,g in [(30,'Selling'),(55,'Fundamentals'),(75,'Market risk'),(95,'Sizing'),
                  (120,'Machine learning'),(135,'Defense'),(150,'Combinations')] if n<=top)
    rules.append(dict(id=n,title=title,hypothesis=idea,control=control,group=group,spec=spec(**kwargs)))


for code,title,idea in [
 ('loss','Cut losses in stages','Reduce to half at a 10% loss and exit at 20% below the opening fill.'),
 ('trail','Staged trailing stop','Reduce to half at 10% and exit at 20% below the best monthly observation.'),
 ('lock','Protect appreciated positions','Halve after a 25% peak and a subsequent 10% retreat.'),
 ('bank','Bank large gains','Trim one third above a 40% gain and two thirds above an 80% gain.'),
 ('giveback','Give back half','Exit after giving up half of a peak gain that exceeded 20%.'),
 ('scaled','Volatility allowance','Trim a retreat larger than one typical month of volatility and exit at twice that.'),
 ('recover','Recovering pullbacks','Cut by half after a 15% drawdown unless the past month was positive.'),
 ('confirm','Two monthly breaks','Wait for two consecutive monthly observations below the 200-day mean.'),
 ('lower','Deteriorating trend','Reduce to half on a falling 50-day mean and a close below the 100-day mean.'),
 ('broken','Trend with weak peers','Exit a broken long trend only with a negative industry-relative month.'),
 ('whipsaw','Trend with hysteresis','Exit 5% below the 200-day mean and return only 3% above it.'),
 ('mean','Mean reversion exit','Trim stretches above the 50-day average exceeding one month of volatility.'),
 ('decay','Gradual rank decay','Cut 25% below the top third and 75% below the median momentum rank.'),
 ('peer','Industry pressure','Cut by half when both short and long relative industry returns are negative.'),
 ('persistent','Persistent lag','Exit after two consecutive reviews more than five points behind SPY over a quarter.'),
 ('cliff','Profit warning','Exit a negative quarter with falling reported earnings and negative sales acceleration.'),
 ('weak','Weak asset returns','Halve when low profitability and negative industry momentum coincide.'),
 ('expansion','Weak investment','Trim high asset growth combined with weak operating cash returns.'),
 ('accrual','Accounting pressure','Scale down high accruals when price is below its 100-day mean.'),
 ('fcf','Income without cash','Trim if positive earnings coincide with low operating cash conversion.'),


 ('cluster','Volatility cluster','Trim a volatility spike of 50% when the last month was negative.'),
 ('market','Risk-off selling','Exit underperforming stocks only when SPY is below its 200-day mean.'),
 ('beta','Sensitive in selloffs','Cut high-beta positions in half once SPY is 5% below its high.'),
 ('season','Failed first half','After six months exit stocks with no gain and weak relative strength.'),
 ('early','Early disappointment','Trim laggards below basis during the first quarter only.'),
 ('late','Protect late gains','From July exit winners giving back ten points from their high.'),
 ('vote','Three warnings','Exit on three of trend loss, quarterly lag, weak earnings and low cash yield.'),
 ('elastic','Continuous trailing trim','Reduce weight by twice the drawdown, keeping at least a quarter of the slot.'),
 ('volume','Risk acceleration','Trim in proportion to rising short versus medium volatility.'),
 ('slow','Slow release','Exit on a 15% loss, then require two positive monthly returns before restoring.')]:
    add(title,idea,exit=code)

for code,title,idea in [
 ('earn','Momentum and earnings','Year-over-year earnings growth may confirm price momentum.'),
 ('margin','Operating efficiency','Favor momentum backed by high operating margins.'),
 ('roa','Productive leaders','Favor high returns on assets among price leaders.'),
 ('debt','Lower leverage','Reward low leverage to reduce financing sensitivity.'),
 ('cash','Cash reserves','Liquid balance sheets may sustain momentum.'),
 ('accrual','Low accruals','Distinguish cash-backed profits among price leaders.'),
 ('flow','Cash on assets','Reward operating cash flow relative to assets.'),
 ('asset','Conservative expansion','Combine price strength with lower asset growth.'),
 ('cashvalue','Cash flow valuation','Prefer high cash flow relative to reported public float.'),
 ('earnvalue','Earnings valuation','Use earnings yield relative to reported float.'),
 ('salesvalue','Sales valuation','Use annual sales relative to float to avoid expensive momentum.'),
 ('accelerate','Sales acceleration','Test the change in revenue growth alongside price strength.'),
 ('income','Earnings improvement','Combine momentum and recent acceleration in earnings.'),
 ('quality','Quality and momentum','Emphasize ROA, operating margin and low leverage in a composite.'),
 ('cheap','Three valuation measures','Average book, earnings and sales relative to float.'),
 ('growth','Growth breadth','Average sales and earnings growth to confirm advances.'),
 ('confirm','Cash and profit agreement','Require both profitability and operating cash generation.'),
 ('fundamental','Quality minus investment','Reward profitability combined with conservative asset expansion.'),
 ('sector','Industry-relative growth','Combine within-industry price leadership with sales and earnings growth.'),
 ('run','Steady cash leaders','Favor orderly price advances supported by cash flow yield.'),
 ('dip','Pullback and earnings','Buy short reversals with improving earnings inside a longer trend.'),
 ('lowrisk','Stable profitable leaders','Add low volatility and strong profit margins to momentum.'),
 ('fresh','Fresh financials','Require recent statements and strong operating margins.'),
 ('defense','Balance sheet resilience','Combine low leverage and high liquidity with smaller drawdowns.'),
 ('tone','News-confirmed growth','Test archived tone alongside momentum and sales growth.')]:
    add(title,idea,'quarterly',signal='mix_'+code,freq=4)


for code,title,idea in [
 ('short','Fast market warning','Halve risk below SPY’s 50-session moving average.'),
 ('cross','Moving average spread','Scale to 40% when the 50-day mean crosses below the 200-day mean.'),
 ('medium','Six-month market return','Cut to 35% if SPY posts a negative half year.'),
 ('adaptive','Adaptive trend','Scale continuously by the distance from the 200-day average in volatility units.'),
 ('tail','Extreme daily return','Cut to 50% after a daily market loss larger than 3% in the last month.'),
 ('asymmetric','Downside volatility','Reduce toward 10% annualized downside deviation using recent SPY losses.'),
 ('skew','Loss concentration','Trim a quarter when downside days explain over 60% of market squared returns.'),
 ('fragile','Volatility acceleration','Cut 40% if monthly SPY volatility exceeds quarterly volatility by 25%.'),
 ('implied','Implied premium','Reduce by half when VIX exceeds realized annualized volatility by ten points.'),
 ('fear','Fear shock','Halve on a 30% month-over-month VIX spike.'),
 ('breadth','Breadth deterioration','Cut by half if the share above trend drops by over 15 points in a month.'),
 ('fragility','Diverging market','Reduce by half if SPY is above trend but fewer than half of stocks are.'),
 ('sync','Crowded market risk','Trim 40% when the median 63-day stock correlation to SPY exceeds 0.6.'),
 ('diffusion','Earnings recession','Reduce by half when fewer than half of reporting firms grow earnings.'),
 ('recession','Macro slowdown','Halve on a year-over-year industrial decline and payroll growth below 1%.'),
 ('unemployment','Rising unemployment','Reduce by half if vintage unemployment rises 0.5 points above its trailing minimum.'),
 ('curve','Yield and trend','Scale to 35% if inversion coincides with a negative stock-market quarter.'),
 ('multi','Economic and market stress','Scale by the number of warnings across breadth, realized volatility and production.'),
 ('risk','Tail and breadth','Cut to 20% after a 2% down day in a month with breadth below 40%.'),
 ('rebound','Re-entry after panic','Keep only 30% below trend unless the last monthly market return was positive.')]:
    add(title,idea,regime=code)

for code,title,idea in [
 ('rank','Original rank size','Preserve initial rank weights through monthly resets.'),
 ('rescore','Updated rank size','Assign linear weights from current momentum every month.'),
 ('smooth','Damped conviction','Use the square root of initial rank weights to limit concentration.'),
 ('rankvol','Volatility-adjusted rank','Adjust initial rank weights for current volatility.'),
 ('downrank','Downside-adjusted rank','Adjust initial rank weights for downside deviation.'),
 ('capped','Capped leaders','Limit individual initial-rank weights to 12% at reviews.'),
 ('safety','Defensive quality','Weight current profitability relative to downside risk.'),
 ('speed','Weekly strength','Tilt toward the strongest five-session returns.'),
 ('reversal','Weekly reversal','Tilt toward short-term losers among the initial leaders.'),
 ('fresh','Recent breakout','Favor stocks closer to their annual high.'),
 ('stability','Return consistency','Allocate by positive-day frequency and historical drawdown.'),
 ('cov','Marginal risk','Reduce weights for high covariance with the equal-weight basket.'),
 ('diversity','Correlation discount','Favor positions less correlated with the other holdings.'),
 ('minvar','Shrinkage minimum variance','Estimate inverse covariance weights with a ridge and prohibit shorts.'),
 ('budget','Risk contributions','Iteratively balance estimated portfolio risk contributions.'),
 ('guard','Portfolio volatility cap','Scale current equal weights toward a 16% annual volatility limit.'),
 ('industry','Industry conviction','Split evenly among industries and by rank within each industry.'),
 ('cashflow','Cash earnings tilt','Tilt toward lower accruals and higher cash flow yield each month.'),
 ('quality','Fundamental conviction','Combine original rank with current earnings yield and ROA.'),
 ('deflate','Fading conviction','Gradually move from initial rank weights to equal weights.')]:
    add(title,idea,weight=code)


for i,m in enumerate(OBJECTIVES,1):
    if i<=5 or i>20:
        add(m.target,'Blend the forecast rank equally with momentum at each quarterly purchase.',
            'quarterly',signal='buy_'+m.model,freq=4)
    elif i<=10:
        add(m.target,'Tilt annual purchases by the forecast rank plus a 0.25 floor and normalize.',
            'annual',freq=1,weight=m.model)
    elif i<=15:
        add(m.target,'Reduce monthly slot weight by half in the lowest forecast quartile. Restore on recovery.',
            exit=m.model)
    else:
        add(m.target,'Tilt monthly holding weights toward the highest continuation ranks with a 0.25 floor.',
            weight=m.model)

for fund,name in [('BIL','Treasury bills'),('SHY','Short Treasuries'),('IEF','Intermediate Treasuries'),
                  ('TLT','Long Treasuries'),('GLD','Gold')]:
    add(name+' reserve','Invest a fixed 20% reserve and any unallocated stock slots in '+name.lower()+'.',
        'fixed_cash',reserve=.2,defense=fund)
    add(name+' during stress','Invest cash released by a two-warning market stress screen in '+name.lower()+'.',
        'stress_cash',regime='consensus',defense=fund)
for code,title,idea in [
    ('barbell','Bond barbell','Split reserves equally between bills and long Treasuries.'),
    ('split','Bonds and gold','Split reserves equally between intermediate Treasuries and gold.'),
    ('trend','Defensive rotation','Move reserves to the highest three-month return among five ETFs.'),
    ('conservative','Cautious rotation','Allocate to the best six-month bond ETF or bills when all lag.'),
    ('diversify','Diversified reserve','Allocate reserve equally across all five ETFs.')]:
    add(title,idea,'vol_cash',regime='target',defense=code)

for signal,weight,stop,regime,defense,control,title,idea in [
 ('momentum','rank','trail','none','none','reset','Protect leaders','Test initial rank weights with staged trailing reductions.'),
 ('momentum','rankvol','loss','none','none','reset','Risk-adjusted exits','Combine inverse risk conviction and two-stage loss control.'),
 ('momentum','capped','none','consensus','BIL','stress_cash','Capped market defense','Limit concentration and invest stress reserves in bills.'),
 ('momentum','budget','none','target','split','vol_cash','Balanced risk reserve','Balance stock risk and shelter volatility reductions in bonds and gold.'),
 ('momentum','smooth','persistent','multi','none','reset','Persistent lag and breadth','Trim persistent laggards under an economic risk budget.'),
 ('growth','p17','p13','none','none','growth_reset','Growth continuation','Size by reversal forecasts and trim weak normalized downside ranks.'),
 ('growth','industry','weak','none','none','growth_reset','Balanced growth','Weight by industry and trim weak profitability during underperformance.'),
 ('momentum','minvar','none','fragile','SHY','reset','Minimum risk and liquidity','Tilt away from variance and park volatility cuts in short Treasuries.'),
 ('momentum','p18','p11','consensus','BIL','stress_cash','Forecast stress buffer','Prioritize persistent gains, reduce expected losses and hold bills during stress.'),
 ('momentum','quality','elastic','none','none','reset','Quality and retreat','Use profitability and valuation while reducing retreating positions.'),
 ('momentum','rank','whipsaw','rebound','GLD','reset','Gold and recovery','Offset cuts from trend bands and negative markets with gold.'),
 ('momentum','guard','p14','none','none','reset','Risk limit with ML','Trim weak relative forecasts alongside the portfolio volatility limit.'),
 ('momentum','diversity','peer','risk','barbell','reset','Uncorrelated leaders','Penalize crowded names and weak peers with a bond reserve.'),
 ('growth','cashflow','cliff','multi','none','growth_reset','Cash-backed growth','Favor cash conversion and act on profit warnings across the cycle.'),
 ('momentum','downrank','vote','adaptive','trend','reset','Adaptive allocation','Combine rank, downside risk and warnings with trend-sensitive ETF rotation.')]:
    add(title,idea,control,signal=signal,weight=weight,exit=stop,regime=regime,defense=defense)
assert len(rules)==150 and len(set(tuple(t['spec'].values()) for t in rules))==150


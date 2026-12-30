"""Economic hypotheses and controls, locked before account evaluation."""
import json
from pathlib import Path

BASE=Path(__file__).resolve().parent
rules=[]
def spec(signal='momentum',freq=1,method='rotate',exit='none',weight='equal',size=12,
         regime='none',limit=2):
    return dict(signal=signal,freq=freq,method=method,exit=exit,weight=weight,size=size,regime=regime,limit=limit)

controls={'annual':spec(), 'growth':spec('growth'), 'lowvol':spec('quiet'),
    'reset':spec(freq=12,method='hold'), 'monthly':spec(freq=12),
    'quarterly':spec(freq=4),'semiannual':spec(freq=2),
    'quarter_growth':spec('growth',4),'quality':spec('quality'),
    'quarter_quality':spec('quality',4),'value':spec('value'),
    'monthly_growth':spec('growth',12),'month_growth_hold':spec('growth',12,'hold'),
    'mix':spec('growth_mom',4),'value_mom':spec('value_mom',4)}

def add(title,why,control,**kwargs):
    n=len(rules)+1
    section=next(label for end,label in [(20,'Selling'),(35,'Buying'),(55,'Machine learning'),
        (70,'Construction'),(85,'Regimes'),(100,'Combinations')] if n<=end)
    rules.append(dict(id=n,group=section,title=title,hypothesis=why,control=control,spec=spec(**kwargs)))


for code,title,why in [
    ('basis','Entry loss','A 15% loss from the opening fill may signal a failed investment.'),
    ('trail','Trailing stop','A 15% retreat from the best monthly signal since entry could limit reversals.'),
    ('atr','Volatility stop','Allow two months of volatility, floored at 8%, before exiting on a retreat.'),
    ('profit','Protect a gain','After gaining 25%, exit a 10% retreat from the observed high.'),
    ('harvest','Take profit','Realizing gains after a 50% advance tests whether momentum overshoots.'),
    ('ma','Break of trend','An irreversible break below the 200-day average could avoid repeated whipsaws.'),
    ('cross','Moving average cross','A 50-day average below the 200-day average may indicate a persistent decline.'),
    ('lag','Quarterly lag','A three-month shortfall of ten points versus SPY could identify weakening leaders.'),
    ('sector','Industry lag','A one-month shortfall of eight points against the historical group may signal issuer risk.'),
    ('rank','Rank decay','Exit when skip-month momentum falls below the universe median.'),
    ('shock','Volatility shock','Exit when one-month volatility exceeds twice the last six months of volatility.'),
    ('failed','Time stop','After three months, sell if the return since the original fill is negative.'),
    ('sales','Sales contraction','Sell when the most recently reported quarterly revenue declined year over year.'),
    ('earn','Earnings contraction','Sell when reported quarterly earnings growth turns negative.'),
    ('decel','Joint slowdown','Simultaneous negative sales and earnings acceleration may signal fading demand.'),
    ('leverage','Fragile balance sheet','High leverage combined with weak profitability may magnify downside.'),
    ('cash','Cash conversion','Exit negative trailing operating cash flow relative to assets.'),
    ('expensive','Expensive and fading','A bottom-quintile earnings yield and weak quarterly price action may warn of repricing.'),
    ('tone','Negative news with losses','Use bottom-decile archived monthly tone only with a negative monthly return.'),
    ('vote','Two warning signals','Wait for two of a trend break, relative lag and contracting sales before selling.')]:
    add(title,why,'reset',freq=12,method='hold',exit=code)


for signal,title,why,control in [
 ('high','Near the annual high','Near-high stocks may break through investor anchoring.','quarterly'),
 ('dip','Buy a pullback','A one-month dip may offer cheaper entry to established leaders.','quarterly'),
 ('revert','Industry reversal','Month-long losers relative to peers may reverse temporary price pressure.','quarterly'),
 ('strength','Recent strength','A fresh quarter of gains may be more informative than skip-month momentum.','quarterly'),
 ('quality_mix','Profitability and debt','Operating margins and leverage may separate durable profits from fragile ROA.','quarter_quality'),
 ('garp','Growth at a reasonable price','Combine sales, earnings yield and profitability to avoid overpaying for growth.','quarter_growth'),
 ('magic','Value and profitability','High earnings yield plus ROA may avoid value traps.','quarter_quality'),
 ('cashflow','Cash-backed value','High cash flow yield plus low accruals may select more reliable earners.','quarter_quality'),
 ('accelerate','Faster earnings','Acceleration of sales and earnings may strengthen the earnings growth signal.','quarter_growth'),
 ('leaders','Fundamental leaders','Strong sales and earnings near new highs may reinforce momentum.','quarterly'),
 ('confirmed','Growth confirmed by peers','Require strength relative to industry alongside sales growth.','quarter_growth'),
 ('qualitydip','Discounted quality','Prefer profitable businesses coming off a weak month.','quarter_quality'),
 ('steady','Orderly advances','Reward positive days and shallow drawdowns alongside momentum.','quarterly'),
 ('news','Tone and momentum','Archived news tone may help distinguish price jumps supported by coverage.','quarterly'),
 ('drift','Recent filing drift','Recent earnings growth accompanied by positive price action may persist.','quarter_growth')]:
    add(title,why,control,signal=signal,freq=4)

def learning():
    models=json.loads((BASE/'models/manifest.json').read_text())['models']
    for i,m in enumerate(models,1):
        code=m['model']
        title=m['target']
        if i<=5:
            add(title,'Sell momentum holdings in the bottom 40% by this forecast each month.',
                'reset',freq=12,method='hold',exit=code)
        elif i<=10:
            add(title,'Rank quarterly purchases by this forecast within the annual budget.',
                'quarterly',signal=code,freq=4)
        elif i<=15:
            add(title,'Cut growth holdings in the bottom 30% by this downside forecast.',
                'month_growth_hold',signal='growth',freq=12,method='hold',exit=code)
        else:
            delay=[1,3,6,1,3][i-16]
            add(title,f'After {delay} month(s), retain only above-median continuation forecasts at each review.',
                'reset',freq=12,method='hold',exit=code)
learning()


for n in (8,16,20):
    add(f'{n} holdings','Change concentration to test the tradeoff between dispersion and signal dilution.','annual',size=n)
add('One per industry','A strict one-per-industry rule may avoid clustered drawdowns.','annual',limit=1,size=10)
for weight,title,why in [
 ('vol','Inverse risk','Give less weight to volatile names using six months of returns.'),
 ('down','Downside scaling','Weight by inverse historical downside deviation to preserve upside.'),
 ('beta','Market sensitivity','Reduce exposure to high absolute betas to limit common shocks.'),
 ('conviction','Rank conviction','Tilt linearly toward leaders within the selected names.'),
 ('industry','Equal industries','Spread capital equally across represented industries before splitting across names.'),
 ('profit','Profitability tilt','Profitable momentum stocks may merit a larger allocation.'),
 ('value','Value tilt','Tilt weights toward the cheapest price to book proxies.'),
 ('consistency','Smoothness tilt','Give more capital to smaller historical drawdowns.'),
 ('cashflow','Cash generation','Increase allocations to stronger cash returns on assets.'),
 ('risk','Risk budget','Scale cash up if typical historical stock volatility exceeds 30%.'),
 ('parity','Industry and risk','Equalize industry budgets then allocate inversely to volatility within each.')]:
    add(title,why,'annual',weight=weight)

for regime,title,why in [
 ('trend','Market trend','Move to cash when SPY closes below its 200-day average.'),
 ('weak','Negative quarter','Halve exposure when SPY loses money over three months.'),
 ('breadth','Narrow participation','Halve allocations when fewer than 40% of stocks trade above trend.'),
 ('vix','Option stress','Halve positions when VIX exceeds 25.'),
 ('vol','Volatility target','Scale exposure down when quarterly realized SPY volatility exceeds 15%.'),
 ('spread','Yield inversion','Halve exposure when short rates exceed the ten-year yield proxy.'),
 ('dd','Market correction','Halve risk when SPY is 10% below its trailing annual peak.'),
 ('cpi','Inflation pressure','Halve risk when vintage annual inflation exceeds 4%.'),
 ('employment','Shrinking payrolls','Halve exposure during year-over-year payroll declines.'),
 ('jobs','Elevated unemployment','Halve exposure above 6% vintage unemployment.'),
 ('output','Industrial contraction','Halve exposure while industrial production is shrinking.'),
 ('stag','Stagflation risk','Halve exposure above 2% inflation if production growth is below 1%.'),
 ('dual','Joint confirmation','Cut to cash only when SPY trend is negative and breadth is below 40%.'),
 ('fear','Stress consensus','Halve allocations on any two warnings from VIX, trend and market drawdown.'),
 ('ramp','Breadth scaling','Size exposure continuously with participation, reaching full size at 60% breadth.')]:
    add(title,why,'reset',method='hold',freq=12,regime=regime)


for signal,code,title,control in [
 ('momentum','trail','Replace trailing stops','reset'),
 ('momentum','ma','Replace broken trends','reset'),
 ('momentum','rank','Replace fading leaders','reset'),
 ('growth','vote','Replace weakening growers','month_growth_hold'),
 ('growth','sales','Replace contracting growers','month_growth_hold'),
 ('momentum','ml04','Replace forecast laggards','reset'),
 ('growth','ml12','Replace downside risks','month_growth_hold')]:
    add(title,'Permanently exclude triggered names for the year and refill vacancies from current ranks as budget allows.',
        control,freq=12,method='replace',signal=signal,exit=code)
for signal,weight,regime,title,why,control in [
 ('growth_mom','vol','none','Risk-scaled growth leaders','Inverse volatility may diversify a sales and price momentum blend.','mix'),
 ('value_mom','industry','none','Balanced value leaders','Equal industry budgets could diversify value plus momentum.','value_mom'),
 ('growth','down','fear','Defensive growth','Downside weights and a stress screen may cushion sales growth.','quarter_growth'),
 ('quality','vol','spread','Yield-aware quality','Combining quality, low volatility sizing and curve protection may limit cyclical losses.','quarter_quality'),
 ('growth_tail','equal','none','Growth with tail filter','Blend growth and predicted six-month resilience to reduce false positives.','quarter_growth'),
 ('momentum_ml','equal','none','Momentum with ML','Combine leadership with a forecast of top-quintile return.','quarterly'),
 ('ml_pair','vol','none','Two-sided forecasts','Blend upside and resilience forecasts and weight by inverse risk.','quarterly'),
 ('leaders','industry','dual','Diversified breakouts','Add industry balance and joint market confirmation to fundamental leadership.','quarterly')]:
    add(title,why,control,signal=signal,freq=4,weight=weight,regime=regime)
assert len(rules)==100 and len({tuple(r['spec'].values()) for r in rules})==100


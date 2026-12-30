"""Research hypotheses and exact policy settings."""
from pathlib import Path
BASE=Path(__file__).resolve().parent
ROOT=BASE.parent
PROTOCOL='e8a5f70d76d6d1f779e7cece85437cb11a249f1012c7079ba412accd16195498'
def spec(signal='momentum',slots=12,weight='equal',exit='none',reentry='none',regime='none',defense='none',reserve=0.):
    return dict(signal=signal,slots=slots,weight=weight,exit=exit,reentry=reentry,regime=regime,defense=defense,
                reserve=reserve,limit=2,method='hold',size=20,freq=12)
controls={'reset':spec(),'conviction':spec(weight='rank')}
rules=[]
def add(title,idea,control='reset',**policy):
    i=len(rules)+1
    group=next(x for n,x in [(25,'Data quality'),(55,'Concentration'),(85,'Re-entry'),(110,'Market regimes'),
                 (140,'Machine learning'),(160,'Reserves'),(180,'News and filings'),(200,'Combinations')] if i<=n)
    assert control in controls
    rules.append(dict(id=i,group=group,title=title,hypothesis=idea,control=control,spec=spec(**policy)))

QUALITY={'quality':'asset returns','profit':'earnings growth','value':'cash yield','margin':'operating margins','sales':'sales growth'}
FILTERS={'complete':'Observed factor','recent':'Filing within 75 days','seasoned':'One year in index',
         'breadth':'Five reported measures','dated':'Reported float within 400 days'}
for factor,label in QUALITY.items():
    controls[factor]=spec(signal='raw_'+factor)
    for gate,rule in FILTERS.items():
        add(f'{rule} · {label}',f'{rule} may reduce missing-data bias in the momentum and {label} basket. '
            'Recheck availability each month and leave missing slots in cash.',factor,signal=f'dq_{factor}_{gate}')

SIZES=[10,12,14,16,18]
WEIGHTS={'blend':'Blend rank with equal weights','tail':'Reduce exposure to large drawdowns',
         'sectorvol':'Split industry risk using volatility','residual':'Reward low beta-adjusted volatility',
         'breadth':'Balance industry and momentum ranks','bound':'Cap each position at 1.25 equal slots'}
for n in SIZES:
    ref='reset' if n==12 else 'equal'+str(n)
    if n!=12:controls[ref]=spec(slots=n)
    for w,title in WEIGHTS.items():
        add(f'{n} stocks · {title.lower()}',title+' and compare with equal weights at the same portfolio size.',ref,slots=n,weight=w)

EXITS={'trend':'Price 4% below 200-day mean','lag':'Quarterly lag vs SPY above 9 points',
       'break':'Loss of 13% from the recent 63-session high','shock':'Monthly loss above 6% with elevated volatility',
       'peer':'Negative month and industry lag above 5 points'}
RETURN={'fast':'price back above its 50-day mean','dual':'two consecutive positive 21-session returns',
        'relative':'positive 21-session market and industry outperformance',
        'quiet':'a positive month as volatility falls below its 126-session rate',
        'wait':'two monthly reviews and a positive five-session return','high':'a close within 3% of the 63-day high'}
for code,why in EXITS.items():
    ref='sell_'+code
    controls[ref]=spec(exit=code)
    for key,how in RETURN.items():
        add(code.title()+' · '+how,why+'. Repurchase the eligible slot after '+how+
            ', only once the sell condition clears. Compare with the same exit held in cash.',ref,exit=code,reentry=key)

RISKS={'growth':'Macro slowdown','tails':'Abrupt market losses','trend':'Trend deterioration','split':'Narrow leadership','inflation':'Inflation pressure'}
ACTIONS={'phase':'Reduce a third per warning','switch':'Cut 65% on two warnings','gradual':'Average the past three signals',
         'wait':'Wait for two calmer observations','hedge':'Trim risk preemptively'}
for risk,name in RISKS.items():
    for a,how in ACTIONS.items():
        add(name+' · '+how.lower(),how+'. Use three dated indicators of '+name.lower()+' at monthly reviews.',regime=risk+'_'+a)

from .ml import OBJECTIVES
for i,obj in enumerate(OBJECTIVES,1):
    code,name=obj.model,obj.target
    if i<=6:add('Regime · '+name,'Scale monthly weights by the gated expert forecast rank.',weight=code)
    elif i<=12:add('Entry · '+name,'Blend the annual formation rank with the prediction at equal weight.',signal='entry_'+code)
    elif i<=18:add('Sell · '+name,'Exit below the bottom fifth of forecast ranks. Reopen above the median.',exit=code,reentry='median')
    elif i<=24:add('Reopen · '+name,'After a trend break, reopen once the sell condition clears and the forecast is in the top third.',
                   'sell_trend',exit='trend',reentry=code)
    else:add('Size · '+name,'Allocate by the square of the forecast rank plus a quarter-slot floor.',weight=code)

FUNDS={'BIL':'Treasury bills','SHY':'Short Treasuries','IEF':'Intermediate Treasuries','GLD':'Gold',
       'cushion':'75% bills and 25% gold','hedge':'75% short bonds and 25% gold','pair':'Bills and intermediate bonds',
       'ladder':'Three equal Treasury maturities','real':'Gold during inflation and bills otherwise',
       'safe':'Best positive quarter among bills, short bonds and gold, default to bills'}
for key,args in [('recovery',dict(exit='trend',reentry='relative',weight='rank')),
                 ('regime',dict(regime='trend_gradual',weight='rank'))]:
    controls['cash_'+key]=spec(**args)
    for f,name in FUNDS.items():
        add(key.title()+' · '+name,'Invest released capital in '+name.lower()+'. Compare against idle cash on the same trades.',
            'cash_'+key,defense=f,**args)

NEWS=['Tone with coverage shrinkage','Industry-relative tone','Tone confirmed by price','Tone versus prior month',
      'News within 14 days','Tone and filing agreement','Coverage and earnings growth','Repeated mentions',
      'Divergence from trailing returns','Tone and cash profitability','New filing drift','Earnings acceleration and margins',
      'Revenue acceleration and cash generation','Change in reported earnings growth','Earnings with conservative accruals',
      'Operating leverage','Sales growth and cash holdings','Earnings growth and price strength',
      'Asset discipline and profits','Low leverage and sales acceleration']
for i,label in enumerate(NEWS,1):
    add(label,'Tilt annual momentum selection toward '+label.lower()+'. Missing observations are neutral. '
        +('Use sampled GDELT coverage.' if i<=10 else 'Use already published filings.'),signal=f'event{i:02}')

for i,(name,settings) in enumerate([
    ('Balanced risk',dict(weight='sectorvol',exit='lag',reentry='quiet')),
    ('Earnings discipline',dict(signal='event15',weight='bound',exit='peer',reentry='dual')),
    ('Regime expert',dict(weight='m02',exit='shock',reentry='m21')),
    ('Defensive breadth',dict(weight='tail',regime='split_switch',exit='trend',reentry='high')),
    ('Forecast recovery',dict(weight='m30',regime='tails_gradual',exit='break',reentry='m24'))]):
    ref='mix'+str(i)
    controls[ref]=spec(**settings)
    for key in ['BIL','GLD','cushion','safe']:
        add(name+' · '+FUNDS[key],'Test the combined policy against the identical stock positions with cash reserves.',
            ref,defense=key,**settings)
assert len(rules)==200 and len({tuple(t['spec'].values()) for t in rules})==200

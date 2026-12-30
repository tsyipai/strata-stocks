"""The executable Phase 5 registry. Order of iteration defines the trial ID."""
import json
from pathlib import Path
from phase4.plan import spec, SIZES, WEIGHTS, RISKS, ACTIONS, EXITS, RETURN, FUNDS

BASE=Path(__file__).resolve().parent
ROOT=BASE.parent
PROTOCOL='a7b50ab3debad4585ac1fe7e9d96fee84374feb1460fe02e79e807a526c78ac1'
controls={'reset':spec(),'sell_trend':spec(exit='trend'),'combined':spec(signal='combined')}
rules=[]
groups={40:'Earnings and insiders',80:'News',120:'Machine learning',155:'Sales and re-entry',
        185:'Diversification',210:'Market regimes',230:'Economic environments',250:'Robustness'}

def add(title,idea,control='combined',**policy):
    i=len(rules)+1
    group=next(x for n,x in groups.items() if i<=n)
    assert control in controls
    rules.append(dict(id=i,group=group,title=title,hypothesis=idea,control=control,spec=spec(**policy)))

EARN={'growth':'Earnings growth','accel':'Earnings acceleration','cash':'Cash profitability',
      'margin':'Operating margin','quality':'Low accruals'}
DISCLOSURES={'net30':'30-day balance','net90':'90-day balance','net180':'180-day balance',
             'dollar90':'90-day dollar imbalance','officer90':'officers over 90 days',
             'direct180':'direct ownership over 180 days','cluster90':'multiple buyers over 90 days',
             'change':'30-day balance versus 180 days'}
for k,title in EARN.items():
    controls[k]=spec(signal='fund_'+k)
    for j,why in DISCLOSURES.items():
        add(title+' · '+why,'Tilt the momentum and '+title.lower()+' basket using Form 4 '+why+
            '. Require two full days after filing. Compare against the same ranks with the insider input removed.',
            k,signal='ins_'+k+'_'+j)

ADJUST={'signal21':'Monthly strength','profits':'Earnings growth','conservative':'Low accruals',
        'stable':'Low volatility','industry':'Industry-relative strength'}
TONE=['Tone rank','Industry tone rank','Change from prior month','Coverage shrinkage',
      'Two-month agreement','Tone with ten-day half-life','Momentum confirmation','Contrarian tone']
for k,title in ADJUST.items():
    controls[k]=spec(signal='covered_'+k)
    for j,why in enumerate(TONE):
        add(title+' · '+why.lower(),'Adjust momentum for '+title.lower()+' where sampled news exists. Test '+
            why.lower()+' versus the identical coverage and price or financial adjustment without tone.',
            k,signal=f'news_{k}_{j}')

for i,obj in enumerate(json.loads((BASE/'models/design.json').read_text())['models'],1):
    code=obj['model']
    title=obj['role']+' · '+obj['title']
    goal=obj['target']+' '
    assert code==f'm{i:02}'
    if i<=10:add(title,goal+'Blend forecast and momentum ranks equally at annual selection.','reset',signal='entry_'+code)
    elif i<=20:add(title,goal+'Weight by squared forecast rank plus a quarter-slot floor.','reset',weight=code)
    elif i<=30:add(title,goal+'Exit below the 20th percentile and reopen above the median.','reset',exit=code,reentry='median')
    else:add(title,goal+'After a trend exit clears, return on a top-third forecast.','sell_trend',exit='trend',reentry=code)

for code,why in EXITS.items():
    ref='cut_'+code
    controls[ref]=spec(signal='combined',exit=code)
    for key,how in {**RETURN,'m36':'a top-third follow-through forecast from the price and filings model'}.items():
        add(code.title()+' · '+how,why+'. Reopen the same composite slot after '+how+
            ' once the sell condition clears. Compare with holding cash after the exit.',ref,
            signal='combined',exit=code,reentry=key)

def equal(n):return 'combined' if n==12 else 'combined'+str(n)
for n in SIZES:
    ref=equal(n)
    controls[ref]=spec(signal='combined',slots=n)
    for w,title in WEIGHTS.items():
        add(f'{n} stocks · '+title.lower(),title+'. Compare with equal weights on the same composite basket.',
            ref,signal='combined',slots=n,weight=w)

for risk,name in RISKS.items():
    for a,how in ACTIONS.items():
        add(name+' · '+how.lower(),how+'. Reassess three indicators of '+name.lower()+
            ' monthly. Compare with full composite exposure.',signal='combined',regime=risk+'_'+a)

STATES={'curve':'Inverted yield curve','slump':'Falling production','jobs':'Unemployment up 0.3 points in three months',
        'squeeze':'Inflation over 3% with weak payroll growth','disinflation':'Inflation below 2%'}
for code,name in STATES.items():
    settings=dict(signal='combined',regime=code)
    controls[code]=spec(**settings)
    for k in ['BIL','GLD','IEF','hedge']:
        add(name+' · '+FUNDS[k],name+'. Halve equity targets in this environment. Invest free cash in '+
            FUNDS[k].lower()+' and compare against idle cash on identical stock trades.',code,defense=k,**settings)

REMOVALS={'noFund':'Omit fundamentals','noNews':'Omit news','noFilings':'Omit insider reports',
          'shrink':'Halve all non-momentum inputs','lagged':'Delay all non-momentum signals one month'}
for k,title in REMOVALS.items():
    for n in [10,12,14,16]:
        add(f'{n} stocks · '+title.lower(),title+'. Compare with the full composite at the same size, leaving the current momentum term unchanged.',
            equal(n),signal=k,slots=n)
assert len(rules)==250 and len({tuple(t['spec'].values()) for t in rules})==250

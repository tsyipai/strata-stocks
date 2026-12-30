"""Decisions mapped to first affected returns, two sessions after signal."""
from itertools import product
from .common import np, pd, require, read
from .quality import released
from .ml.models import MODEL_KEYS

CONTROLS = ['Full','139','140','139S','140S']
COUNTRIES = ['EWJ','EWG','EWU','EWC','EWZ']
CHECKS = ['Trend','Mean','Volatility','Breadth','Leadership','Credit','Rates','Volume','Term','Majority']
PROFILES = ['139','140','139S','140S','139H']


def registry():
    rows = []
    for family,checks in [('R',CHECKS),('M',MODEL_KEYS)]:
        for n,(signal,profile) in enumerate(product(checks,PROFILES),1):
            rows.append(dict(id=f'{family}{n:03}',family=family,title=f'{signal} · {profile}',
                             signal=signal,profile=profile))
    for n,(profile,sell,buy) in enumerate(product(['139','140'],[.2,.4,.6,.8,1],[.25,.5,.75,1]),1):
        rows.append(dict(id=f'G{n:03}',family='G',title=f'{profile} · sell {sell:.0%} · buy {buy:.0%}',
                         signal='Majority',profile=profile,sell=sell,buy=buy))
    return rows

def features(r,ind,pred):
    require(ind.index.equals(r.index),'Industry dates')
    price = (1+r).cumprod()
    g5,g21,g63 = [price.pct_change(n,fill_method=None) for n in [5,21,63]]
    vol = {n:r.rolling(n).std() for n in [10,21,63,126]}
    f = pd.DataFrame(dict(exit=g21<=-.06, shock=g5<=-.05,
         original=(g63>0)&(vol[21]<vol[126]), rebound=(g5>0)&(price>price.rolling(10).mean())))
    f['Trend'] = g21>0
    f['Mean'] = price>price.rolling(50).mean()
    f['Volatility'] = vol[10]<vol[63]
    levels = (1+ind).cumprod().shift(21)
    f['Breadth'] = levels.pct_change(21,fill_method=None).gt(0).sum(axis=1)>=8
    rotation = levels.pct_change(63,fill_method=None)
    f['Leadership'] = rotation[['Durbl','Manuf','BusEq']].mean(axis=1)>rotation[['NoDur','Hlth','Utils']].mean(axis=1)
    macro = read('data/context.csv')
    # Yields are published to 0.01 percentage point. Subtract integer basis points.
    bp = (macro*100).round()
    credit = released(bp.DBAA-bp.DAAA,r.index)
    rates = released(bp.DGS10-bp.DTB3,r.index)
    def positive(x):
        return (x>0).astype(float).where(x.notna())
    f['Credit'] = positive(-credit.value.diff(21))
    f['Rates'] = positive(rates.value)
    spy = read('external/prices.csv')
    f['Volume'] = positive((np.sign(spy.SPY.diff())*spy.volume).rolling(10).sum().shift())
    vix = read('external/vix.csv')
    f['Term'] = positive((vix.VIX3M-vix.VIX).shift())
    votes = f[CHECKS[:-1]].astype(float)
    n = votes.count(axis=1)
    f['Majority'] = (votes.sum(axis=1)>n/2)&(n>=4)
    for key in MODEL_KEYS:
        f[key] = (pred[key]-pred.base>=.05).astype(float)
    f['creditAsOf'] = credit.seen
    f['ratesAsOf'] = rates.seen
    return f

def schedule(f):
    dates = f.index
    k = np.arange(2,len(f))
    monthly = dates[k].month!=dates[k-1].month
    weekly = dates[k-2].day_of_week==3
    keep = (dates[k].year>=1980)&(monthly|weekly)
    return k[keep], monthly[keep]


def path(row,monthly,flags):
    profile = row['profile']
    floor = .2 if profile.startswith('139') else .6
    staged, half = profile.endswith(('S','H')), profile.endswith('H')
    gradual = row['family']=='G'
    target = deepest = 1.
    persistent = False
    for month,(exit_now,shock,original,confirmed) in zip(monthly,flags,strict=True):
        old = target
        if exit_now:
            if month:
                if gradual:
                    target = max(floor,round(target-row['sell']*(1-floor),10))
                elif staged and not shock and not persistent:
                    target = min(target,(floor+1)/2)
                else:
                    target = floor
                deepest = min(deepest,target)
        elif target<1 and ((month and original) or confirmed):
            if gradual:
                target = min(1.,round(target+row['buy']*(1-floor),10))
            elif half and not (month and original):
                target = max(target,(1+deepest)/2)
            else:
                target = 1.
            if target==1:
                deepest = 1.
        if month:
            persistent = exit_now
        yield target if month or old!=target else np.nan


def orders(f):
    k,monthly = schedule(f)
    flags = f.iloc[k-2]
    rows = [dict(id=p,family='control',profile=p,signal=None) for p in CONTROLS[1:]]+registry()
    o = pd.DataFrame(np.nan,index=f.index,columns=['Full',*[r['id'] for r in rows]])
    o['Full'] = 1.
    common = flags[['exit','shock','original']].to_numpy(bool)
    for row in rows:
        signal = row['signal']
        confirmed = flags.rebound & flags[signal].eq(1.) if signal else np.zeros(len(flags),bool)
        o.loc[f.index[k],row['id']] = list(path(row,monthly,np.column_stack([common,confirmed])))
    return o.loc['1980':]

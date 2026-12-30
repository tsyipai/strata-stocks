"""Decisions based on closes through each signal. Orders indexed by first affected return."""
from itertools import product
from .common import np, pd, require

FLOORS = {139: .2, 140: .6}
FREQ = ('monthly', 'weekly', 'daily')
SALES = ('direct', 'partial', 'staged')
RECOVERY = ('original', 'short', 'fast', 'split')
BASE = 'full'


def code(parent, frequency='monthly', sale='direct', recovery='original'):
    return f'{parent}-{frequency}-{sale}-{recovery}'


def registry(ml=True):
    rows = list(product(FLOORS, FREQ, SALES, RECOVERY))
    if ml:
        rows.extend(product(FLOORS, FREQ, ['direct'], ['model']))
    return pd.DataFrame([dict(id=code(*v), parent=v[0], frequency=v[1], sale=v[2],
                              recovery=v[3], original=code(*v)==code(v[0])) for v in rows])


def signals(r, pred=None):
    require(r.index.is_unique and r.index.is_monotonic_increasing, 'Signal order')
    require(np.isfinite(r).all() and r.min()>-1, 'Missing or invalid signal return')
    p = (1+r).cumprod()
    g5, g21, g63 = (p.pct_change(n, fill_method=None) for n in (5,21,63))
    vol = {n:r.rolling(n).std() for n in (10,21,63,126)}
    f = pd.DataFrame(dict(exit=g21<=-.06, shock=g5<=-.05,
                          original=(g63>0)&(vol[21]<vol[126]),
                          short=(g21>0)&(vol[10]<vol[63]),
                          fast=(g5>=.02)&(p>p.rolling(10).mean())))
    f['model'] = False
    if pred is not None:
        require(pred.index.equals(r.loc['1980':].index), 'Forecast dates')
        require(np.isfinite(pred).all().all(), 'Incomplete forecasts')
        f.loc[pred.index,'model'] = (pred.fast<=pred.base_fast)&(pred.slow<=pred.base_slow)
    return f


def decisions(index, frequency, first):
    k = np.arange(2,len(index))
    if frequency == 'monthly':
        k = k[index[k].month!=index[k-1].month]
    elif frequency == 'weekly':
        k = k[index[k-2].day_of_week==3]
    else:
        require(frequency=='daily','Frequency')
    return k[index[k].year>=first]

def path(flags, positions, floor, sale, recovery):
    target = deepest = 1.
    triggered = None
    for k in positions:
        exit_now, shock, original, short, fast, model = flags[k-2]
        if exit_now:
            if triggered is None:
                triggered = k
            fraction = 1.
            if sale == 'partial':
                fraction = 2/3
            if sale == 'staged' and k-triggered<5 and not shock:
                fraction = .5
            target = min(target, 1-(1-floor)*fraction if fraction<1 else floor)
            deepest = min(deepest, target)
        else:
            triggered = None
            if (original or (short and recovery in ('short','split'))
                    or (fast and (recovery=='fast' or (recovery=='model' and model)))):
                target = deepest = 1.
            elif fast and recovery=='split':
                target = max(target, (1+deepest)/2)
        yield target


def orders(r, first, pred=None):
    f = signals(r, pred)
    x = f[['exit','shock','original','short','fast','model']].to_numpy()
    reg = registry(pred is not None)
    out = pd.DataFrame(np.nan, index=r.index, columns=[BASE,*reg.id])
    out[BASE] = 1.
    for freq in FREQ:
        k = decisions(r.index, freq, first)
        require(k[0]>=127, 'Insufficient warm-up')
        for row in reg[reg.frequency==freq].itertuples():
            out.loc[r.index[k],row.id] = list(path(x,k,FLOORS[row.parent],row.sale,row.recovery))
    return out.loc[str(first):]

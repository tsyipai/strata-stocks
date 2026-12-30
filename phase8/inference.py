"""Time-block resampling on fixed historical predictions and daily portfolio returns."""
from .common import np,pd,require,CRISES,SEED,DRAWS

def blocks(n):
    starts=np.random.default_rng(SEED).integers(n,size=(DRAWS,(n+11)//12))
    indices=(starts[:,:,None]+np.arange(12)).reshape(DRAWS,-1)[:,:n]%n
    return starts,indices

def drawdowns(daily,months,starts):
    """Join precomputed 12-month segments with their highs, lows and internal drawdowns."""
    bymonth=[daily[months==m] for m in np.unique(months)]
    require(len(bymonth)==starts.shape[1]*12,'Bootstrap length')
    segments=[]
    for i in range(len(bymonth)):
        x=np.concatenate((bymonth+bymonth)[i:i+12])
        v=np.vstack([np.zeros((1,x.shape[1])),np.log1p(x).cumsum(axis=0)])
        segments.append([v[-1],v.max(axis=0),v.min(axis=0),(np.maximum.accumulate(v,axis=0)-v).max(axis=0)])
    segments=np.array(segments)
    val=np.zeros((len(starts),daily.shape[1]))
    peak,dd=val.copy(),val.copy()
    for loc in starts.T:
        part=segments[loc]
        dd=np.maximum(np.maximum(dd,part[:,3]),peak-val-part[:,2])
        peak=np.maximum(peak,val+part[:,1])
        val+=part[:,0]
    return -np.expm1(-dd)

def ci(v):
    return np.quantile(v,[.025,.975]).tolist()


def evaluate(daily, ids, focus, test):
    """Single-step max statistic. All alternatives and benchmarks share each block draw."""
    from .rules import CONTROLS
    monthly = np.log1p(daily).groupby(daily.index.to_period('M')).sum()
    n = len(monthly)
    require(n in (60,180) and len(ids) in (40,130,170),'Comparison population')
    starts, ix = blocks(n)
    freq = np.zeros((DRAWS,n))
    for col in ix.T:
        freq[np.arange(DRAWS),col] += 1
    paths = CONTROLS+focus
    draw = drawdowns(daily[paths].to_numpy(),daily.index.to_period('M').asi8,starts)
    means = monthly.mean(axis=0)*12
    resampled = freq@monthly.to_numpy()*(12/n)
    draws = pd.DataFrame(resampled,columns=monthly.columns)
    rows = []
    for k,control in enumerate(CONTROLS):
        estimates = means.loc[ids]-means[control]
        observed = draws[ids].sub(draws[control],axis=0).to_numpy()
        maxima = np.sort((observed-estimates.to_numpy()).max(axis=1))
        adjusted = (1+DRAWS-np.searchsorted(maxima,estimates.to_numpy()-1e-12))/(DRAWS+1)
        low,high = np.quantile(observed,[.025,.975],axis=0)
        for j,key in enumerate(ids):
            row = dict(test=test,id=key,control=control,n=len(ids),logAdvantage=estimates[key],
                       low=low[j],high=high[j],adjustedP=adjusted[j],
                       support=bool(adjusted[j]<.05 and low[j]>0))
            if key in focus:
                idx = paths.index(key)
                row['lossLow'],row['lossHigh'] = ci(draw[:,k]-draw[:,idx])
            rows.append(row)
    return pd.DataFrame(rows)

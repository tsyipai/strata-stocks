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


def compare(b, finalists):
    from .rules import code, registry, BASE
    n = len(b.monthly)
    require(n==180,'Expected 15 years')
    starts, ix = blocks(n)
    log = np.log1p(b.monthly)
    # All strategies see exactly the same sampled months and block boundaries.
    freq = np.zeros((DRAWS,n))
    for col in ix.T:
        freq[np.arange(DRAWS),col] += 1
    reg = registry(False)
    trials = reg[~reg.original]
    require(len(trials)==70, 'Search population')
    diff = log[:,b.columns.get_indexer(trials.id)]-log[:,b.columns.get_indexer(trials.parent.map(code))]
    means = diff.mean(axis=0)
    null_max = (freq @ (diff-means)/n).max(axis=1)
    search = dict(n=len(means), draws=DRAWS, best=trials.id.iloc[means.argmax()],
                  logGain=float(12*means.max()), maxMeanP=float((1+(null_max>=means.max()).sum())/(DRAWS+1)))
    chosen = [BASE,code(139),code(140),*finalists.values()]
    idx = b.columns.get_indexer(chosen)
    require((idx>=0).all(),'Unknown strategy')
    growth = np.expm1(freq@log[:,idx]/(n/12))
    dd = drawdowns(b.returns[:,idx],b.index.to_period('M').asi8,starts)
    records = []
    for parent, nominee in finalists.items():
        j = chosen.index(nominee)
        for control in [BASE, code(int(parent))]:
            k = chosen.index(control)
            row = dict(id=nominee, control=control)
            for key, v in [('growth',growth[:,j]-growth[:,k]), ('relief',1-dd[:,j]/dd[:,k])]:
                for name, val in zip(['AdjustedLow','Low','High','AdjustedHigh'],
                                     np.quantile(v,[.0125,.025,.975,.9875]),strict=True):
                    row[key+name] = float(val)
            records.append(row)
    return records, search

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

def economic(report,sim,selected):
    idx=report.id.tolist().index(selected)
    n=len(sim.monthly)
    starts,ix=blocks(n)
    log=np.log1p(sim.monthly)
    excess=log-log[:,0:1]
    diff=excess[ix,idx].mean(axis=1)*12
    dd=drawdowns(sim.returns[:,[0,idx]],sim.dates.to_period('M').asi8,starts)
    relief=1-dd[:,1]/dd[:,0]
    # Recenter each rule under zero relative log growth and reuse the same time draws.
    freq=np.zeros((DRAWS,n))
    for col in ix.T:freq[np.arange(DRAWS),col]+=1
    candidate=excess[:,2:]
    means=candidate.mean(axis=0)
    null=(freq@(candidate-means)/n).max(axis=1)
    require(len(means)==300,'Unexpected multiplicity')
    q=report.iloc[idx]
    growth=ci(diff)
    draw=ci(relief)
    return dict(id=int(selected),growthDiff=float(excess[:,idx].mean()*12),
        logGrowth95=growth,drawdownRelief95=draw,pointPass=bool(q.meetsTarget),
        intervalPass=bool(growth[0]>0 and draw[0]>=.20),candidatesPassing=int(report.iloc[2:].meetsTarget.sum()),
        maxMeanP=float((1+(null>=means.max()).sum())/(1+DRAWS)),
        exPostBestGrowthId=int(report.id.iloc[2+means.argmax()]),
        exPostBestLogAdvantage=float(means.max()*12))

def probability(p,y):
    complete=y.event.reindex(p.index).notna()
    p=p[complete]
    truth=y.event.loc[p.index]
    sq=p.sub(truth,axis=0).pow(2)
    samples={'history':(1980,2025),'development':(1980,1999),'validation':(2000,2010),
             'test':(2011,2025),'without2022':(2011,2025),**CRISES}
    bounds={}
    rows=[]
    for label,(a,b) in samples.items():
        mask=(p.index.year>=a)&(p.index.year<=b)
        if label=='without2022':mask &= p.index.year!=2022
        loss=sq[mask]
        actual=truth[mask]
        avg=loss.mean()
        if label=='test':
            _,ix=blocks(len(actual))
            freq=np.zeros((DRAWS,len(actual)))
            for col in ix.T:freq[np.arange(DRAWS),col]+=1
            pooled=freq@loss.to_numpy()
            ci_values=np.quantile(1-pooled/pooled[:,0:1],[.00125,.99875],axis=0)
            bounds={k:ci_values[:,i] for i,k in enumerate(p.columns)}
        for name in p:
            q=p.loc[mask,name]
            alert=q>=.25
            bins=np.minimum((q*10).astype(int),9)
            rows.append(dict(period=label,forecast=name,months=len(q),crashes=int(actual.sum()),risk=q.mean(),
                observed=actual.mean(),brier=avg[name],skill=1-avg[name]/avg.frequency,
                ece=(q-actual).groupby(bins).sum().abs().sum()/len(q),alerts=int(alert.sum()),
                falseAlerts=int((alert & (actual==0)).sum()),hits=int((alert & (actual==1)).sum()),
                adjustedLow=bounds[name][0] if label=='test' else np.nan,
                adjustedHigh=bounds[name][1] if label=='test' else np.nan))
    out=pd.DataFrame(rows)
    crises=out[out.period.isin(CRISES)].pivot(index='forecast',columns='period',values='skill')
    good=(crises.gt(0).sum(axis=1)>=3) & crises[['2020','2022']].gt(0).any(axis=1)
    out['passes']=(out.period=='test') & out.adjustedLow.gt(0) & out.forecast.map(good)
    return out

"""Fixed family sizes. Each candidate produces tradable monthly target weights."""
from .common import np,pd,require,FAMILIES
from .learn import SETS,MAPS

def policies(f,p):
    f=f.loc[p.index]
    records=[]
    weights={0:np.ones(len(f)),-1:np.full(len(f),.8)}
    def add(group,title,v,**spec):
        w=np.asarray(v,dtype=float)
        k=len(records)+1
        require(len(w)==len(f) and np.isfinite(w).all() and w.min()>=0 and w.max()<=1,'Invalid weights')
        records.append(dict(id=k,family=FAMILIES[group],title=title,params=spec))
        weights[k]=w
    floors=[.0,.4,.7]
    for n in [63,126,189,252]:
        levels={'Price below mean':f[f'ma{n}']<0,
            'Negative momentum':f[f'gain{n}']<0,
            'Weak industry breadth':f[f'breadth{n}']<.5,
            'Mean and breadth':(f[f'ma{n}']<0)&(f[f'breadth{n}']<.5),
            'Return or breadth':(f[f'gain{n}']<0)|(f[f'breadth{n}']<.5)}
        for key,flag in levels.items():
            for floor in floors:
                add(0,f'{key} · {n} days · {floor:.0%} floor',np.where(flag,floor,1),signal=key,days=n,floor=floor)
    for key,label,levels,low in [
        ('vol21','Realized volatility',[.15,.20,.25,.30],False),
        ('dd','Trailing drawdown',[-.05,-.10,-.15,-.20],True),
        ('term','Treasury curve',[-.5,0.,.5,1.],True),
        ('credit','Corporate spread',[.8,1.,1.2,1.5],False),
        ('vix','VIX',[18.,22.,26.,30.],False)]:
        for level in levels:
            flag=(f[key]<=level if low else f[key]>=level).fillna(False)
            unit=f'{level:.0%}' if key in ['vol21','dd'] else f'{level:g}'+(' pp' if key in ['credit','term'] else '')
            for floor in floors:
                add(1,f'{label} {"≤" if low else "≥"} {unit} · {floor:.0%} floor',np.where(flag,floor,1),
                    signal=key,threshold=level,below=low,floor=floor,firstAvailable=str(f[key].first_valid_index()))
    exits={'10% drawdown':f.dd<=-.10,'6% monthly loss':f.gain21<=-.06,
           'Volatility above 25%':f.vol21>.25,'Below 200-day mean':f.ma200<0,
           'Weak 63-day breadth':f.breadth63<.34}
    resets={'21-day rebound':f.gain21>0,'Above 63-day mean':f.ma63>0,
            'Breadth above 58%':f.breadth63>.58,'Volatility below 18%':f.vol21<.18,
            '63-day gain and falling volatility':(f.gain63>0)&(f.pressure<1)}
    for label,exit_flag in exits.items():
        for name,reset in resets.items():
            paused=False
            path=[]
            for stop,start in zip(exit_flag,reset,strict=True):
                if stop: paused=True
                elif start: paused=False
                path.append(paused)
            for floor in [.2,.6]:
                add(2,f'{label} → {name} · {floor:.0%} floor',np.where(path,floor,1),
                    exit=label,reentry=name,floor=floor)
    for model in SETS:
        for method in MAPS:
            col=model+'_'+method
            for scale in [1.5,3.]:
                v=1-np.clip((p[col]-.1)*scale,0,.9)
                add(3,f'{model.title()} · {method} · {scale:g}× risk',v,forecast=col,scale=scale)
    for n in [10,21,42,63,126]:
        for target in [.08,.10,.12,.15,.18]:
            for floor in [.0,.5]:
                v=np.clip(target/f[f'vol{n}'],floor,1)
                add(4,f'{target:.0%} volatility · {n} days · {floor:.0%} floor',v,
                    days=n,target=target,floor=floor)
    # Diversify between rules drawn from different mechanisms. No return-based selection.
    for left,right in [(2,215),(17,198),(48,222),(83,188),(140,207)]:
        for mix in [.2,.4,.6,.8]:
            for speed in [1.,.10]:
                v=weights[left]*mix+weights[right]*(1-mix)
                for i in range(1,len(v)):
                    v[i]=min(v[i],v[i-1]+speed)
                add(5,f'{mix:.0%} #{left} + {1-mix:.0%} #{right} · '+('gradual' if speed<1 else 'immediate'),
                    v,left=left,right=right,mix=mix,maxMonthlyIncrease=speed)
    require([sum(r['family']==g for r in records) for g in FAMILIES]==[60,60,50,40,50,40],'Family counts')
    return records,pd.DataFrame(weights,index=f.index)


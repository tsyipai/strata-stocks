"""Select chronologically, seal the choices, then compare with all five controls."""
from hashlib import sha256
from .common import HERE, OUT, read, put, json, np, pd, require, digest, CRISES
from .engine import simulate
from .rules import CONTROLS, COUNTRIES
from .quality import check
from .inference import evaluate
from .stocks.study import run as stocks


def frame(b):
    return pd.DataFrame(b.returns,index=b.index,columns=b.columns)


def stats(d,rf):
    require(d.index.is_unique and np.isfinite(d).all().all() and d.min().min()>-1,'Daily returns')
    v = (1+d).cumprod()
    years = d.index.to_period('M').nunique()/12
    e = d.sub(rf.loc[d.index],axis=0)
    loss = (1-v/v.cummax().clip(lower=1)).max()
    s = pd.DataFrame(dict(cagr=v.iloc[-1]**(1/years)-1,drawdown=loss,terminal=v.iloc[-1]*10000,
                          sharpe=np.sqrt(252)*e.mean()/e.std(),worstDay=d.min()))
    s['target'] = (s.cagr>=.16)&(s.drawdown<=.20)&(s.sharpe>=.90)
    s['path'] = [sha256(d[k].to_numpy(dtype='<f8').tobytes()).hexdigest() for k in d]
    return s.rename_axis('id')


def summary(base,stress,rf):
    require(base.index.equals(stress.index) and base.columns.equals(stress.columns),'Scenario mismatch')
    tab = stats(base,rf)
    for k,v in stats(stress,rf)[['sharpe','cagr','drawdown']].items():
        tab['stress_'+k] = v
    tab['rankSharpe'] = tab[['sharpe','stress_sharpe']].min(axis=1)
    return tab


def rank(table,ids,count):
    order = table.loc[ids].reset_index().sort_values(['target','rankSharpe','cagr','id'],
                                                      ascending=[False,False,False,True])
    return order.drop_duplicates('path').id.head(count).tolist()


def select(tape,orders,d,stress,reg):
    stock_ids = [r['id'] for r in reg if r['family']=='S']
    proposals = {k:[r['id'] for r in reg if r['family']==k] for k in 'RGM'}
    proposals['S'] = stock_ids
    for stage,start,end,y0,y1 in [('development',1980,1999,2011,2015),('validation',2000,2010,2016,2020)]:
        t = tape.loc[str(start):str(end)]
        market = summary(frame(simulate(t,orders)),frame(simulate(t,orders,rate=.005)),tape.rf)
        subset = summary(d.loc[str(y0):str(y1),stock_ids],stress.loc[str(y0):str(y1),stock_ids],tape.rf)
        table = pd.concat([market.assign(start=start,end=end),subset.assign(start=y0,end=y1)])
        put(OUT/(stage+'.csv'),table.reset_index())
        proposals = {k:rank(table,ids,(8 if k=='S' else 6) if stage=='development' else 2)
                     for k,ids in proposals.items()}
        put(OUT/(stage+'.json'),proposals)
    require(all(len(x)==2 for x in proposals.values()),'Not enough distinct validation paths')
    files = ['registry.json','orders.csv','development.csv','validation.csv','development.json','validation.json']
    hashes = {f:digest(OUT/f) for f in files}
    slots = {k+str(j+1):id_ for k,ids in proposals.items() for j,id_ in enumerate(ids)}
    put(OUT/'locked.json',dict(slots=slots,hashes=hashes))
    print('Validation choices',slots,flush=True)
    return slots


def overlay(t,orders,stress_t=None):
    b = simulate(t,orders)
    d = frame(b)
    high = frame(simulate(stress_t if stress_t is not None else t,orders,rate=.005))
    delayed = frame(simulate(t,orders,delay=1))
    opened = np.vstack([np.full(len(b.columns),10000.),b.nav[:-1]])
    info = pd.DataFrame(dict(exposure=b.exposure.mean(axis=0),
        tradedPerYear=b.traded.sum(axis=0)*12/len(b.monthly),fees=(b.fee*opened).sum(axis=0)),
        index=b.columns)
    info['delay_cagr'] = stats(delayed,t.rf).cagr
    return d,high,info


def save_daily(name,d):
    put(OUT/(name+'.parquet'),d.rename_axis('date').reset_index().to_parquet(index=False,compression='zstd'))

def case_records(tab,reg,slots):
    data = tab.set_index(['period','book','id']).sort_index()
    rows = []
    for r in reg:
        family = r['family']
        test = family=='V'
        key = slots[r['slot']] if test else r['id']
        book = r['country'] if test else ('J' if family=='S' else 'us')
        period = '2021-25' if family=='S' else '2011-25'
        q = data.loc[(period,book,key)]
        sub = data.loc[(period,book),:]
        row = dict(id=r['id'],family=family,policy=key,title=r['title'],book=book,period=period,
                   locked=key in slots.values(),**q.to_dict())
        for b in CONTROLS:
            row['growthVs'+b] = q.cagr-sub.loc[b,'cagr']
            row['lossSavedVs'+b] = sub.loc[b,'drawdown']-q.drawdown
        rows.append(row)
    return pd.DataFrame(rows)


def decision(tab,tests,trials,slots):
    scores = tab.set_index(['period','book','id']).sort_index()
    results = []
    for slot,key in slots.items():
        stock = slot.startswith('S')
        period = '2021-25' if stock else '2011-25'
        economic = True
        for name in (['J'] if stock else ['us','J']):
            t = scores.loc[(period,name),:]
            s = t.loc[key]
            economic &= (s.target and s.cagr>t.loc[CONTROLS,'cagr'].max() and s.drawdown<=t.loc['Full','drawdown'])
        support = tests[tests.id==key]
        require(len(support)==(10 if stock else 15),'Inference coverage')
        passed = bool(support.support.all())
        transfer = trials[(trials.policy==key)&(trials.family=='V')]
        wins = int(((transfer.growthVsFull>0)&(transfer.lossSavedVsFull>0)).sum())
        results.append(dict(slot=slot,id=key,economic=bool(economic),statistical=passed,
            countries=len(transfer),wins=wins,advance=bool(economic and passed and (stock or wins>=3))))
    return pd.DataFrame(results)


def research():
    check()
    frozen = json.loads((OUT/'registry.json').read_bytes())
    for f,h in frozen['sources'].items():
        require(digest(HERE/f)==h,'Registry mismatch '+f)
    reg = frozen['experiments']
    t = read('data/daily.csv')
    o = pd.read_csv(OUT/'orders.csv',index_col=0,parse_dates=True)
    ref = read('data/reference.csv')
    require(o.index.equals(t.loc['1980':].index),'Order coverage')
    d,metrics = stocks()
    high,_ = stocks(.005)
    require(d.index.equals(ref.index) and metrics.maxNames.max()<=20,'Stock constraints')
    slots = select(t,o,d,high,reg)
    market = list(o.columns[len(CONTROLS):])
    individual = list(d.columns[:-1])
    finalists = [v for k,v in slots.items() if k[0]!='S']
    chosen = [slots['S1'],slots['S2']]
    put(OUT/'stock-trades.csv',metrics)
    secondary = t.loc['2011':]
    books = dict(us=secondary,J=secondary.assign(market=d.Aligned),
                 spy=secondary.assign(market=ref.spy),history=t.loc['1980':])
    external = read('external/prices.csv')[COUNTRIES].pct_change(fill_method=None)
    for name in COUNTRIES:
        books[name] = secondary.assign(market=external[name])
    tables,stress,tests,account = [],[],[],[]
    for name,prices in books.items():
        selected = o[CONTROLS+finalists] if name in COUNTRIES else o
        actual,expensive,info = overlay(prices,selected,prices.assign(market=high.Aligned) if name=='J' else None)
        if name=='J':
            actual = actual.join(d[individual])
            expensive = expensive.join(high[individual])
        save_daily(name,actual)
        account.append(info.rename_axis('id').reset_index().assign(book=name))
        windows = ['1980-25'] if name=='history' else ['2011-25','2021-25']
        for label in windows:
            a,b = actual.loc[label[:4]:],expensive.loc[label[:4]:]
            s = summary(a,b,t.rf)
            tables.append(s.reset_index().assign(period=label,book=name))
            if label=='2011-25' and name in ['us','J']:
                tests.append(evaluate(a,market,finalists,name+'-market'))
            if label=='2021-25' and name=='J':
                tests.append(evaluate(a,individual,chosen,'J-stock'))
                tests.append(evaluate(a,market+individual,finalists+chosen,'J-joint'))
        if name in ['history','J']:
            for label,(first,last) in CRISES.items():
                if first<prices.index[0].year:
                    continue
                window = actual.loc[str(first):str(last)]
                s = stats(window,t.rf)
                s['net'] = s.terminal/10000-1
                low = (1+window.Full).cumprod()
                trough = (low/low.cummax().clip(lower=1)).idxmin()
                s['trough'] = trough
                s['rebound21'] = (1+actual.loc[trough:].iloc[1:22]).prod()-1
                stress.append(s.reset_index().assign(book=name,event=label))
    tab = pd.concat(tables,ignore_index=True).sort_values(['period','book','id'])
    inference = pd.concat(tests,ignore_index=True)
    trials = case_records(tab,reg,slots)
    decision_table = decision(tab,inference,trials,slots)
    for f,data in [('scores',tab),('inference',inference),('assessment',decision_table),
                   ('crises',pd.concat(stress)),('overlay-costs',pd.concat(account))]:
        put(OUT/(f+'.csv'),data)
    put(HERE/'Trials.csv',trials)
    print(len(trials),'experiments completed. Advancement',int(decision_table.advance.sum()),flush=True)
    check()


if __name__=='__main__':
    research()

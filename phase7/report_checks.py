"""Additional attribution after selection. These diagnostics do not feed the policy grid."""
import json
from .common import HERE, OUT, read, put, require, np, pd
from .engine import simulate
from .rules import code, BASE


def attribution(b):
    # log(1+net) = log(1+gross) + log(1-fee), per trading day.
    net = np.log1p(b.returns)
    costs = np.log1p(-b.fee)
    gross = net-costs
    up = gross[:,0]>=np.log1p(b.rf)
    years = len(b.monthly)/12
    rows = []
    for i,name in enumerate(b.columns):
        if name==BASE:
            continue
        for control in (BASE,code(int(name[:3]))):
            j = b.columns.get_loc(control)
            delta = gross[:,i]-gross[:,j]
            good, bad = delta[up].sum()/years, delta[~up].sum()/years
            fee = (costs[:,i]-costs[:,j]).sum()/years
            total = (net[:,i]-net[:,j]).sum()/years
            require(abs(good+bad+fee-total)<1e-11,'Attribution reconciliation')
            rows.append(dict(id=name,control=control,up=good,down=bad,costs=fee,net=total,
                             grossCagr=np.expm1(gross[:,i].sum()/years)))
    return pd.DataFrame(rows)


def run():
    t = read('data/daily.csv').loc['2011':]
    ref = read('data/reference.csv')
    data = {'us':t,'J':t.assign(market=ref.J),'spy':t.assign(market=ref.spy)}
    for name,r in read('international/prices.csv').pct_change(fill_method=None).items():
        data[name] = t.assign(market=r)
    trials = pd.read_csv(HERE/'Trials.csv')
    ints = pd.read_csv(OUT/'intervals.csv')
    picks = json.loads((OUT/'selection.json').read_text())['picks']
    audit,parts = {},[]
    for name,prices in data.items():
        path = name if name in ('EFA','EEM') else 'history'
        o = pd.read_csv(OUT/f'{path}-orders.csv',index_col=0,parse_dates=True)
        b = simulate(prices,o)
        tab = trials[trials.book==name].set_index('id')
        require(np.allclose(b.nav[-1],tab.loc[b.columns,'terminal'],atol=1.e-6,rtol=0),'Orders drift')
        parts.append(attribution(b).assign(book=name))
        audit[name] = {}
        for k,pick in picks.items():
            id_ = pick['id']
            ci = ints[(ints.book==name)&(ints.id==id_)]
            require(len(ci)==2,'Intervals')
            support = (ci.growthAdjustedLow>0).all() and ci[ci.control==BASE].reliefAdjustedLow.item()>=.2
            audit[name][k] = dict(id=id_,pointPass=bool(tab.loc[id_,'improved']),statisticalPass=bool(support))
    result = {k:all(audit[n][k]['pointPass'] and audit[n][k]['statisticalPass']
                     for n in ['us','J']) for k in picks}
    put(OUT/'assessment.json',dict(passes=result,detail=audit))
    put(OUT/'attribution.csv',pd.concat(parts,ignore_index=True))


if __name__=='__main__':
    run()

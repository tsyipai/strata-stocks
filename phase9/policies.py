"""Fixed policy register and signal-only annual allocations."""
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd

from .ml.models import SPEC, fit

HERE = Path(__file__).resolve().parent
FAMILIES = dict(E='Earnings', Q='Revenue and quality', V='Valuation', R='Relative strength',
                C='Construction', M='Machine learning', T='Issuer transfer')
CORES = {
    'E': ['Earnings acceleration','Earnings growth','Earnings trend',
          'Acceleration and cash flow','Growth and margin'],
    'Q': ['Sales growth','Sales acceleration','Profitability','Balance sheet'],
    'V': ['Book / float','Earnings / float','Sales / float','Cash flow / float'],
    'R': ['12–1 momentum','Six-month gain','Sector-relative momentum','Sector and six-month gain'],
    'C': ['Earnings trend','Profitability','Value mix','12–1 momentum','Four-factor mix'],
}
CONFIRM = ['12–1 momentum','ROA','Low accruals','Sales growth','Low volatility']


def registry():
    rows = []
    for group, factors in {**CORES,'M':list(SPEC)}.items():
        i = 0
        for factor in factors:
            if group == 'C':
                profiles = [('',n,'equal') for n in (10,15,20)] + [
                    ('',10,'inverse vol'),('',20,'inverse vol'),('',20,'sector cap')]
            else:
                profiles = [(s,n,'equal') for s in ([''] if group=='M' else CONFIRM) for n in (10,20)]
            for signal, size, kind in profiles:
                i += 1
                rows.append(dict(id=group+str(i).zfill(3),family=group,core=factor,confirm=signal,
                                 names=size,weight=kind,description=SPEC.get(factor,factor)))
    return pd.DataFrame(rows).set_index('id')


def bucket(issuer):
    return int(sha256(issuer.encode()).hexdigest(),16) % 10


def read_panel():
    x = pd.read_parquet(HERE/'prices/features.parquet')
    panel = x.merge(pd.read_parquet(HERE/'finance/panel.parquet'),on=['date','ticker'],
                    how='left',validate='one_to_one')
    if len(panel)!=8045 or panel.issuer_id.isna().any() or panel.duplicated(['year','ticker']).any():
        raise ValueError('Missing or duplicate identities')
    age = (pd.to_datetime(panel.date)-pd.to_datetime(panel.filing_date)).dt.days
    if (age<2).any() or (pd.to_datetime(panel.date).dt.year+1!=panel.year).any():
        raise ValueError('Signal clock failed')
    return panel.assign(bucket=panel.issuer_id.map(bucket))


def rank(x):
    return (x.rank()-.5)/x.count()


def mix(*xs):
    x = pd.concat(xs,axis=1)
    return x.fillna(.5).mean(axis=1).where(x.notna().any(axis=1))


def factors(frame):
    def p(field):
        return rank(frame[field])
    ea, eg, cf = p('f_earnings_accel'),p('f_earnings_yoy'),p('f_cashflow_assets')
    roa, margin = p('f_roa'), p('f_operating_margin')
    annual, half = p('skip21'),p('gain126')
    sec = frame.skip21.groupby(frame.sector)
    enough = frame.sector.ne('Unknown') & sec.transform('count').ge(3)
    median = sec.transform('median').where(enough,frame.skip21.median())
    trend = mix(ea,eg)
    quality = mix(roa,margin,cf)
    val = [p('v_'+f+'_float') for f in ['book','earnings','sales','cashflow']]
    value = mix(*val)
    scores = dict(zip(CORES['E'],[ea,eg,trend,mix(ea,cf),mix(eg,margin)]))
    scores.update(zip(CORES['Q'],[p('f_sales_yoy'),p('f_sales_accel'),quality,
                                  mix(1-p('f_leverage'),p('f_cash_assets'),1-p('f_asset_growth'))]))
    scores.update(zip(CORES['V'],val))
    scores.update(zip(CORES['R'],[annual,half,rank(frame.skip21-median),mix(rank(median),half)]))
    scores.update(zip(CORES['C'],[trend,quality,value,annual,mix(trend,quality,value,annual)]))
    scores.update(zip(CONFIRM,[annual,roa,1-p('f_accruals'),p('f_sales_yoy'),1-p('vol126')]))
    scores.update({key:frame[key] for key in SPEC if key in frame})
    return scores


def allocate(frame, rules):
    """Annual signal frame indexed and sorted by ticker. Never query execution coverage."""
    if not frame.index.is_monotonic_increasing or not frame.index.is_unique:
        raise ValueError('Invalid tie order')
    scores = factors(frame)
    inverse = 1/frame.vol126.fillna(.30).clip(lower=.10).to_numpy()
    identifiers, sectors = frame.issuer_id.to_numpy(), frame.sector.to_numpy()
    weights = np.zeros((len(frame),len(rules)))
    for j, rule in enumerate(rules.itertuples()):
        score = scores[rule.core]
        if rule.confirm:
            score = (2*score+scores[rule.confirm].fillna(.5))/3
        chosen, seen, counts = [], set(), {}
        # Equivalent rank fractions can differ by one floating-point unit.
        vals = score.to_numpy(dtype=float).round(13)
        for k in np.argsort(-vals,kind='stable'):
            if not np.isfinite(vals[k]):
                break
            issuer, sector = identifiers[k], sectors[k]
            if issuer in seen or (rule.weight=='sector cap' and counts.get(sector,0)>=4):
                continue
            chosen.append(k)
            seen.add(issuer)
            counts[sector] = counts.get(sector,0)+1
            if len(chosen)==rule.names:
                break
        if chosen:
            w = inverse[chosen] if rule.weight=='inverse vol' else np.ones(len(chosen))
            weights[chosen,j] = w / w.sum() * (len(chosen)/rule.names)
    if (weights.sum(0)>1+1e-10).any() or ((weights>0).sum(0)>20).any():
        raise ValueError('Portfolio constraints failed')
    return pd.DataFrame(weights,index=frame.index,columns=rules.index)


def train(panel, outcomes, through):
    sample = panel[panel.bucket.ge(4) & panel.year.le(through)]
    known = outcomes.loc[outcomes.year.le(through)].merge(sample[['year','ticker']],validate='one_to_one')
    if len(known)!=len(sample):
        raise ValueError('Missing training records')
    scores,folds,metrics = fit(sample,known)
    return sample.merge(scores,on=['year','ticker'],validate='one_to_one'),folds,metrics

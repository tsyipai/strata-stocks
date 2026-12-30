"""Build the compressed offline research explorer after verifying all run records."""
import base64
import gzip
import json
import pandas as pd
from .plan import BASE,ROOT,EARN,EXITS,ADJUST,STATES
from bundle import bundle

def compact(records):
    for t in records:
        output=t['output']
        output['nav']=[round(x,2) for x in output['nav']]
        if 'id' not in t:
            del output['reviews']
            continue
        for o in output['reviews']:
            o['picks']=[dict(ticker=p['ticker'],security=p['security'],sector=p['sector'],
                 weight=round(p['weight'],9),gross=round(p['gross'],9),status=p['status'],
                 unresolved=p['unresolved']) for p in o['picks']]
            for k in ['opening','closing','cash','fees','net','turnover']:
                o[k]=round(o[k],9)
            for k in ['stress','zero','free','reserved','exposure','budget']:o.pop(k,None)
    return records


def describe(controls):
    names,policies={},{}
    for k,c in controls.items():
        n=c['spec']['slots']
        if k=='reset':
            name='Monthly equal-weight momentum'
            text=f'Select {n} momentum leaders annually. Reset eligible weights equally each month.'
        elif k in EARN:
            name='Momentum and '+EARN[k].lower()
            text='Weight price momentum at 65% and the financial rank at 35%. Omit the Form 4 adjustment.'
        elif k in ADJUST:
            name=ADJUST[k]+' without tone'
            text='Keep the same news coverage and underlying adjustment. Give every covered stock neutral tone.'
        elif k.startswith(('sell_','cut_')):
            exit_rule=EXITS[k.split('_',1)[1]]
            name=('Momentum' if k=='sell_trend' else 'Composite')+' · '+k.split('_',1)[1]+' exit'
            text=exit_rule+'. Leave the slot in cash until annual reselection.'
        elif k in STATES:
            name=STATES[k]+' · cash'
            text='Reproduce the same equity targets. Leave released capital in cash instead of buying reserve ETFs.'
        elif k.startswith('combined'):
            name=f'{n} stocks · full composite'
            text='Start with momentum. Add 0.12 times each of earnings growth and cash profitability, 0.16 times news tone and 0.08 times the 90-day insider balance. Reset to equal weights monthly.'
        else:
            raise ValueError(f'Unknown control {k}')
        names[k],policies[k]=name,text
    return names,policies


def attach_forecasts(trials):
    from hashlib import sha256
    path=BASE/'models/diagnostics.csv'
    manifest=json.loads((BASE/'models/manifest.json').read_text())
    assert sha256(path.read_bytes()).hexdigest()==manifest['artifacts'][path.name]
    models=pd.read_csv(path).set_index('model')
    for t in trials:
        if t['group']!='Machine learning':continue
        key=f"m{t['id']-80:02}"
        assert key in [str(v).removeprefix('entry_') for v in t['spec'].values()]
        item=models.loc[key]
        assert t['title'].endswith(item.title)
        t['forecast']=dict(model=key,**item[['method','target','paired','unavailable','error',
            'baseline_error','skill','recent_skill','calibration_error']].to_dict())
    assert sum('forecast' in t for t in trials)==40


def build():
    from .analysis import records
    trials,controls,reviews=records()
    assert len(trials)==250 and len(reviews)==25
    assert all(t['control'] in controls for t in trials)
    for t in [*trials,*controls.values()]:
        assert [r['year'] for r in t['output']['annual']]==list(range(2011,2026))
    attach_forecasts(trials)
    compact(trials)
    compact(controls.values())
    from frequency.market import Market
    price=Market().px.loc['2010-12-31':'2025-12-31',['SPY','QQQ']]
    funds=price/price.iloc[0]*10000
    assert len(funds)==len(trials[0]['output']['nav']) and funds.notna().all().all()
    for name in ('SPY','QQQ'):
        assert abs(funds[name].iloc[-1]/1e4-1-trials[0]['output']['summary'][name.lower()])<1e-10
    from .run import sha,read
    assert sha(BASE/'summary.csv')==read(BASE/'stress-verification.json')['summary_sha256']
    assert read(BASE/'verification.json')['trials']==250
    stats=pd.read_csv(BASE/'summary.csv',engine='c').set_index('id')
    fields=['rank','worstGap','omit','omitStress','redistributed','redistributedStress','zeroCagr','stressCagr']
    assert sorted(stats.index)==sorted(stats['rank'])==list(range(1,251))
    for t in trials:
        t['output']['summary'].update(stats.loc[t['id'],fields].to_dict())
    names,policies=describe(controls)
    obj=dict(names=names,policies=policies,trials=trials,controls=controls,reviews=reviews,dates=list(price.index),
             csv=(BASE/'summary.csv').read_text(),
             spy=funds.SPY.round(2).tolist(),qqq=funds.QQQ.round(2).tolist())
    data=json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
    encoded=base64.b64encode(gzip.compress(data,compresslevel=6,mtime=0)).decode()
    code=(BASE/'view.js').read_text().replace('/* Scenario details */',(BASE/'stress.js').read_text())+'\n'+(BASE/'load.js').read_text().replace('__PHASE5_GZIP__',encoded)
    assert '</script>' not in code and encoded in code
    (ROOT/'web/phase5.js').write_text(code)
    page="""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Signal and portfolio tests · Strata</title>
<style>@font-face{font-family:Inter;src:url(data:font/woff2;base64,"""+base64.b64encode((ROOT/'web/inter.woff2').read_bytes()).decode()+""")}
body{background:#f6f8fc;font:14px Inter,Arial,sans-serif;color:#141f35;margin:0 auto;padding:12px clamp(12px,4vw,60px) 45px;max-width:1260px}
header{font-size:21px;letter-spacing:-.6px;font-weight:730;padding-top:8px}header span{margin-left:14px;color:#536580;font-size:13px;font-weight:460;letter-spacing:0}</style>
</head><body><header>Strata <span>Portfolio research</span></header><main></main>
<script>"""+code+"""\nshowPhase5(document.querySelector('main'));</script></body></html>"""
    (ROOT/'Phase5.html').write_text(page+'\n<!-- Inter font license\n'+(ROOT/'web/OFL.txt').read_text()+'\n-->\n')
    bundle(ROOT/'Strata.html')


if __name__=='__main__':build()


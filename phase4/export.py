"""Build the compressed offline research explorer after verifying all run records."""
import base64
import gzip
import json
import pandas as pd
from .analysis import records,BASE,ROOT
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
            for k in ['stress','zero','free','reserved','exposure','budget']:o.pop(k)
    return records


def build():
    trials,controls,reviews=records()
    compact(trials)
    compact(controls.values())
    from frequency.market import Market
    price=Market().px.loc['2010-12-31':'2025-12-31',['SPY','QQQ']]
    funds=price/price.iloc[0]*10000
    assert len(funds)==len(trials[0]['output']['nav']) and funds.notna().all().all()
    for name in ('SPY','QQQ'):
        assert abs(funds[name].iloc[-1]/1e4-1-trials[0]['output']['summary'][name.lower()])<1e-10
    from .plan import QUALITY,EXITS
    from .run import sha,read
    assert sha(BASE/'summary.csv')==read(BASE/'stress-verification.json')['summary_sha256']
    assert read(BASE/'verification.json')['trials']==200
    stats=pd.read_csv(BASE/'summary.csv',engine='c').set_index('id')
    fields=['rank','worstGap','omit','omitStress','redistributed','redistributedStress','zeroCagr','stressCagr','restores']
    for t in trials:
        t['output']['summary'].update(stats.loc[t['id'],fields].to_dict())
    names=dict(reset='Monthly equal-weight momentum',conviction='Ranked momentum',
            cash_recovery='Recovery with cash',cash_regime='Trend rule with cash')
    names.update({k:'Momentum and '+v for k,v in QUALITY.items()})
    names.update({'sell_'+k:'Stay out after '+k+' exit' for k in EXITS})
    names.update({f'equal{n}':f'{n} equal slots' for n in [10,14,16,18]})
    for i,v in enumerate(['Balanced risk','Earnings discipline','Regime expert','Defensive breadth','Forecast recovery']):
        names['mix'+str(i)]=v+' with cash'
    policies={}
    for k,c in controls.items():
        policies[k]=('Select '+str(c['spec']['slots'])+' momentum leaders annually. Reset eligible weights equally each month.')
        if k in QUALITY:policies[k]='Combine the momentum rank (60%) and factor rank (40%). Give missing observations neutral values.'
        if k.startswith('sell_'):policies[k]=EXITS[k[5:]]+'. Leave the slot in cash until annual reselection.'
        if k.startswith(('cash','mix')):policies[k]='Replicate the stock trades and leave all released capital in cash.'
        if k=='conviction':policies[k]='Assign higher weights to leaders using their opening ranks.'
    assert set(names)==set(controls)
    

    obj=dict(names=names,policies=policies,boundary=pd.read_csv(BASE/'boundary.csv').to_dict('records'),
             matched=pd.read_csv(BASE/'exposure.csv').to_dict('records'),trials=trials,controls=controls,reviews=reviews,dates=list(price.index),
             csv=(BASE/'summary.csv').read_text(),
             spy=funds.SPY.round(2).tolist(),qqq=funds.QQQ.round(2).tolist())
    data=json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
    encoded=base64.b64encode(gzip.compress(data,compresslevel=6,mtime=0)).decode()
    code=(BASE/'view.js').read_text().replace('/* Scenario details */',(BASE/'stress.js').read_text())+'\n'+(BASE/'load.js').read_text().replace('__PHASE4_GZIP__',encoded)
    assert '</script>' not in code and encoded in code
    (ROOT/'web/phase4.js').write_text(code)
    page="""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Strategy leaderboard · Strata</title>
<style>@font-face{font-family:Inter;src:url(data:font/woff2;base64,"""+base64.b64encode((ROOT/'web/inter.woff2').read_bytes()).decode()+""")}
body{background:#f6f8fc;font:14px Inter,Arial,sans-serif;color:#141f35;margin:0 auto;padding:12px clamp(12px,4vw,60px) 45px;max-width:1260px}
header{font-size:21px;letter-spacing:-.6px;font-weight:730;padding-top:8px}header span{margin-left:14px;color:#536580;font-size:13px;font-weight:460;letter-spacing:0}</style>
</head><body><header>Strata <span>Portfolio research</span></header><main></main>
<script>"""+code+"""\nshowPhase4(document.querySelector('main'));</script></body></html>"""
    (ROOT/'Phase4.html').write_text(page+'\n<!-- Inter font license\n'+(ROOT/'web/OFL.txt').read_text()+'\n-->\n')
    bundle(ROOT/'Strata.html')


if __name__=='__main__':build()


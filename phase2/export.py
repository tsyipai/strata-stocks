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
    notes=json.loads((BASE/'notes.json').read_text())
    for r,n in zip(reviews,notes,strict=True):r['note']=n+' '+r['note']
    cash=pd.read_csv(BASE/'matched_cash.csv')
    assert len(cash)==35 and (cash.actualExposure-cash.matchedExposure).abs().max()<1e-10
    issuer=pd.read_csv(BASE/'concentration.csv').iloc[0]
    assert issuer.symbols=='NVDA'
    obj=dict(trials=trials,controls=controls,reviews=reviews,dates=list(price.index),
             matched=cash.set_index('id').to_dict('index'),omit=issuer.to_dict(),
             csv=(BASE/'summary.csv').read_text(),
             spy=funds.SPY.round(2).tolist(),qqq=funds.QQQ.round(2).tolist())
    data=json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
    encoded=base64.b64encode(gzip.compress(data,compresslevel=6,mtime=0)).decode()
    code=(BASE/'view.js').read_text()+'\n'+(BASE/'load.js').read_text().replace('__PHASE2_GZIP__',encoded)
    assert '</script>' not in code
    (ROOT/'web/phase2.js').write_text(code)
    page="""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>100 trials · Strata</title>
<style>@font-face{font-family:Inter;src:url(data:font/woff2;base64,"""+base64.b64encode((ROOT/'web/inter.woff2').read_bytes()).decode()+""")}
body{background:#f6f8fc;font:14px Inter,Arial,sans-serif;color:#141f35;margin:0 auto;padding:12px clamp(12px,4vw,60px) 45px;max-width:1260px}
header{font-size:21px;letter-spacing:-.6px;font-weight:730;padding-top:8px}header span{margin-left:14px;color:#536580;font-size:13px;font-weight:460;letter-spacing:0}</style>
</head><body><header>Strata <span>Portfolio research</span></header><main></main>
<script>"""+code+"""\nshowPhase2(document.querySelector('main'));</script></body></html>"""
    (ROOT/'Phase2.html').write_text(page+'\n<!-- Inter font license\n'+(ROOT/'web/OFL.txt').read_text()+'\n-->\n')
    bundle(ROOT/'Strata.html')


if __name__=='__main__':build()


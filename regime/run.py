"""Recreate the study. No network requests or portfolio write operations."""
import json
from observatory.run import digest,encode,put
from . import evaluate as ev
from .models import HERE,ROOT,history,fit,scoreable,valid,MODELS

OUT = HERE/'study'
DESIGN = 'b27bb2b3e8e27b411d2c2973858c89b59a47018d336d09036f5ea1cd8d3a94c4'

def plan():
    hashes = {p:digest((ROOT/p).read_bytes()) for p in [
        'phase2/inputs.parquet','phase2/ml.py','phase3/ml.py','phase5/ml.py',
        'phase5/insiders/panel.parquet','phase5/models/predictions.parquet',
        'alternatives/comparison/forecasts.parquet','regime/market.csv','regime/market.json',
        'regime/market.py','regime/DESIGN.md','regime/run.py','regime/models.py','regime/evaluate.py']}
    meta = json.loads((HERE/'market.json').read_bytes())
    for p,h in meta['hashes'].items():
        valid(digest((ROOT/p).read_bytes())==h,p+' changed')
    valid(hashes['regime/DESIGN.md']==DESIGN and meta['output']==hashes['regime/market.csv'],'Design or state changed')
    return dict(hashes=hashes,models=MODELS,seed=ev.SEED,blocks=ev.BLOCK,draws=ev.DRAWS)

def run():
    spec = plan()
    put(OUT/'plan.json',encode(spec))
    d = history()
    preds,folds,f,clocks = fit(d)
    a = scoreable(d,f)
    m,bins = ev.summarize(a)
    months,detector = ev.by_month(a)
    results = ev.compare(a,m)
    valid(plan()==spec,'Input changes')
    outputs = {name+'.parquet':frame.to_parquet(index=False,compression='zstd')
               for name,frame in [('raw',preds),('issued',f),('scored',a)]}
    for name,frame in [('annual',folds),('calibration',clocks),('metrics',m),('bins',bins),
                       ('months',months),('detector',detector),('results',results)]:
        outputs[name+'.csv'] = frame.to_csv(index=False).encode()
    for name,body in outputs.items():
        put(OUT/name,body)
    put(OUT/'manifest.json',encode({name:digest(body) for name,body in outputs.items()}))
    print(results.to_string(index=False))
    print(detector.to_string(index=False))

if __name__=='__main__':
    run()

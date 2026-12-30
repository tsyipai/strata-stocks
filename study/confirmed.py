"""Sensitivity on the 50 fixed rules with confirmed filing dates, outside the registry."""
import os
import json
import subprocess
from pathlib import Path

os.environ["OMP_WAIT_POLICY"]="PASSIVE"
os.environ["OPENBLAS_NUM_THREADS"]="1"
from evidence.refit import start, rerank, apply_fundamentals, K
from campaign.train import prepare, blend, alternatives
from campaign.bridge import verify, ranks
from threadpoolctl import threadpool_limits
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RUN = ROOT/'campaign/runs/research-01'


def main():
    before=verify()
    plan=json.loads((ROOT/'campaign/plan.json').read_text())
    x,z,raw,reference=start()
    x_new,changed=rerank(x,raw,'confirmed')
    years={year:z.loc[z.date.str.startswith(str(year-1)+'-12'),'date'].unique().item()
           for year in range(2017,2026)}
    scores=pd.read_csv(ROOT/'evidence/refit_scores.csv.gz',float_precision='round_trip')
    dat={}
    for policy,db in [('original',raw),('confirmed',apply_fundamentals(raw,'confirmed'))]:
        pred=scores[scores.policy==policy].drop(columns='policy')
        signal=pred.merge(db[K+['f_roa','v_book_float','f_sales_yoy']],on=K,how='left',validate='1:1')
        assert len(signal)==len(reference)==2483
        for f,k in [('f_roa','roa'),('v_book_float','book'),('f_sales_yoy','growth')]:
            signal[k]=signal.groupby('date')[f].transform(ranks)
            signal=signal.drop(columns=f)
        dat[policy]=json.loads(signal.to_json(orient='records',double_precision=15))
    models={}
    for trial in plan[20:30]:
        rule=trial['spec']['rule']
        features=prepare(x_new,rule)
        if features.equals(prepare(x,rule)):
            print('Identical inputs, using registered predictions for',rule,flush=True)
            models[rule]=json.loads((RUN/f'fit-{rule}.json').read_text())['results'][rule]
        else:
            print('Refitting',rule,flush=True)
            models[rule]=blend(rule,features,z,years)
    print('Refitting all alternative models',flush=True)
    models.update(alternatives(x_new,z,years))
    assert len(models)==20 and verify()==before
    payload=json.dumps(dict(models=models,signals=dat,state=before),allow_nan=False)
    report=subprocess.run(['node',str(HERE/'confirmed.cjs')],input=payload,text=True,check=True,
                          stdout=subprocess.PIPE)
    results=json.loads(report.stdout)
    assert verify()==before and len(results)==50
    frame=pd.DataFrame(results)
    frame.to_csv(HERE/'confirmed.csv',index=False)
    print('Trials above SPY in both replays',frame[frame.both_above_spy].id.tolist())


if __name__=='__main__':
    with threadpool_limits(limits=1,user_api='blas'):
        main()

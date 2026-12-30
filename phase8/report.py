"""Local interactive results with no runtime data requests."""
from .common import HERE, OUT, pd, pack, put, digest, json


def report():
    cases = pd.read_csv(HERE/'Trials.csv')
    payload = dict(cases=cases[['id','title','family','policy','period','book','locked']].set_index('id').to_dict('index'),
                   slots=json.loads((OUT/'locked.json').read_bytes())['slots'],books={})
    scores = pd.read_csv(OUT/'scores.csv')
    for (name,period),t in scores.groupby(['book','period']):
        r = pd.read_parquet(OUT/f'{name}.parquet').set_index('date').loc[period[:4]:]
        v = (1+r).cumprod()
        d = v/v.cummax().clip(lower=1)-1
        months = v.index.to_period('M')
        values = (v.groupby(months).last()*10000).round().astype(int)
        losses = (d.groupby(months).min()*10000).round().astype(int)
        columns = ['cagr','drawdown','sharpe','terminal','stress_cagr','target']
        payload['books'][name+period] = dict(months=values.index.astype(str).tolist(),
            wealth=values.to_dict('list'),loss=losses.to_dict('list'),
            stats=t.set_index('id')[columns].round(9).to_dict('index'))
    html = (HERE/'explorer.html').read_text().replace('/*DATA*/',pack(payload).decode().replace('<','\\u003c'))
    put(HERE/'Results.html',html.encode())
    files = [p for p in OUT.iterdir() if p.is_file() and p.name!='checksums.json']
    files += [HERE/f for f in ['Results.html','Trials.csv','explorer.html','inputs.json','requirements.txt']]
    files += list(HERE.rglob('*.py'))
    put(OUT/'checksums.json',{str(p.relative_to(HERE)):digest(p) for p in files})


if __name__=='__main__':
    report()

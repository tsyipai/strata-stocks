"""Self-contained explorer. Store month-end values and the deepest daily loss of each month."""
from .common import HERE, OUT, pd, digest, put, pack


def payload():
    tables = pd.read_csv(HERE/'Trials.csv')
    five = pd.read_csv(OUT/'last-five.csv')
    payload = {}
    for book,rows in tables.groupby('book'):
        r = pd.read_parquet(OUT/f'{book}-daily.parquet').set_index('date')
        dates = r.index.to_period('M')
        value = (1+r).cumprod()
        dd = value/value.cummax().clip(lower=1)-1
        v = (value.groupby(dates).last()*10000).round(0).astype(int)
        d = (dd.groupby(dates).min()*10000).round(0).astype(int)
        payload[book] = dict(months=v.index.astype(str).tolist(),
            wealth=v.to_dict('list'),loss=d.to_dict('list'),
            stats=rows.set_index('id').round(9).to_dict('index'),
            five=five[five.book==book].set_index('id').round(9).to_dict('index'))
    payload['events'] = {str(k):g.set_index('id').round(9).to_dict('index') for k,g in
                         pd.read_csv(OUT/'crises.csv').groupby('period',sort=False)}
    return payload


def run():
    template = (HERE/'explorer.html').read_text()
    page = template.replace('/*DATA*/',pack(payload()).decode().replace('<','\\u003c'))
    put(HERE/'Results.html',page.encode())
    files = [p for p in OUT.iterdir() if p.is_file() and p.name!='checksums.json']
    files.extend([HERE/f for f in ['Results.html','Trials.csv','inputs.json','explorer.html','report.py',
                                    'report_checks.py','pipeline.py','requirements.txt']])
    put(OUT/'checksums.json',{str(f.relative_to(HERE)):digest(f) for f in files})


if __name__=='__main__':
    run()

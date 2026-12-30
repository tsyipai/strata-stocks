"""Portable trial explorer built from saved test results. No external dependencies."""
import json
from .common import HERE,OUT,digest,require,put,pd,np

def create():
    for f,h in json.loads((OUT/'checksums.json').read_bytes()).items():
        require(digest(OUT/f)==h,f+' mismatch')
    spec=json.loads((OUT/'registry.json').read_bytes())['trials']
    leader=json.loads((OUT/'finalist.json').read_bytes())['id']
    names=pd.DataFrame(spec).drop(columns='params')
    master=names.copy()
    data={'trials':spec,'leader':leader,'books':{}}
    for key in ['us','spy','J','history']:
        frame=pd.read_csv(OUT/(key+'.csv'))
        cols=['id','cagr','drawdown','sharpe','terminal','exposure','fees','cagr50bp','cagrZeroCash',
              'ddRelief','meetsTarget','hits','misses','falseAlerts','missedRallies']
        returns=pd.read_parquet(OUT/(key+'-returns.parquet')).set_index('month')
        wealth=(10000*(1+returns).cumprod()).round(2).T
        np.testing.assert_allclose(wealth.iloc[:,-1].values,frame.terminal,atol=.006,rtol=0)
        data['books'][key]={'metrics':json.loads(frame[cols].set_index('id').to_json(orient='index')),
            'dates':returns.index.tolist(),'curves':{k:row.tolist() for k,row in wealth.iterrows()}}
        master=master.merge(frame[cols].rename(columns={k:key+'_'+k for k in cols if k!='id'}),on='id',validate='1:1')
    for n in ['development','validation']:
        m=pd.read_csv(OUT/(n+'.csv'))[['id','cagr','drawdown','sharpe']]
        master=master.merge(m.rename(columns={k:n+'_'+k for k in m if k!='id'}),on='id',validate='1:1')
    master['lockedFinalist']=master.id==leader
    put(HERE/'Trials.csv',master)
    c=pd.read_csv(OUT/'crises.csv')
    data['crises']=json.loads(c[['id','period','drawdown','net']].to_json(orient='records'))
    shell=(HERE/'explorer.html').read_text()
    put(HERE/'Results.html',shell.replace('__DATA__',json.dumps(data,separators=(',',':'),ensure_ascii=False)).encode())

if __name__=='__main__': create()

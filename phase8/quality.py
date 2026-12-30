"""Verify session calendars and quantify data disagreements before strategy selection."""
from .common import HERE, OUT, np, pd, json, require, put, digest, read
from .external.source import verify


def check():
    p = HERE/'inputs.json'
    require(digest(p)=='71e48cdda02ac45fe75eed19e368bdb3805e65262bf1c18087742892aef2bce2',
            'Input register changed')
    for f,h in json.loads(p.read_bytes()).items():
        require(digest(HERE/f)==h,'Input changed '+f)


def compare(daily, monthly):
    observed = (1+daily).groupby(daily.index.to_period('M')).prod()-1
    monthly.index = monthly.index.to_period('M')
    require(observed.index.equals(monthly.index) and observed.columns.equals(monthly.columns),'Monthly coverage')
    require(np.isfinite(monthly).all().all(), 'Incomplete monthly values')
    gap = (observed-monthly).abs()*10000
    return dict(n=gap.size, meanBp=float(gap.values.mean()), maxBp=float(gap.values.max()),
                above20bp=int((gap>20).sum().sum()), minCorrelation=float(monthly.corrwith(observed).min()))


def audit():
    check()
    ext = verify()
    tape, ind, ref = [read('data/'+n+'.csv') for n in ('daily','industries','reference')]
    for x in [tape,ind,ref]:
        require(x.index.is_unique and x.index.is_monotonic_increasing and x.index[-1]==pd.Timestamp('2025-12-31'),
                'Invalid dates')
        require(np.isfinite(x).all().all() and x.min().min()>-1, 'Invalid returns')
    require(tape.loc['1960':].index.equals(ind.index) and ind.shape==(16610,12),'Breadth coverage')
    require(tape.loc['2011':].index.equals(ref.index) and len(ref)==3772,'Stock and SPY dates')
    require(np.allclose(read('data/spy.csv').SPY.pct_change().loc['2011':],ref.spy,atol=1e-12,rtol=0),
            'Prior daily SPY')
    data = dict(sessions=len(tape.loc['1980':]), paired=len(ref), external=ext,
        market=compare(tape[['market']],read('data/market-monthly.csv')[['market']]),
        industries=compare(ind,read('data/industry-monthly.csv')))
    require(data['industries']['above20bp']==43,'Industry discrepancies changed')
    put(OUT/'quality.json',data)
    return tape, ind, ref


def released(series,dates):
    # Match the actual observation before lagging; never join the two legs separately.
    valid = series.dropna().rename('value').rename_axis('seen').reset_index()
    merged = pd.merge_asof(pd.DataFrame({'cutoff':dates-pd.Timedelta(days=7)}),
                           valid,left_on='cutoff',right_on='seen',tolerance=pd.Timedelta(days=14))
    merged.index = dates
    age = (dates-merged.seen).dt.days.dropna()
    require(age.between(7,21).all(), 'Release lag')
    return merged


if __name__=='__main__':
    audit()

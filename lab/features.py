"""Build a monthly, as-of feature store. Labels are downstream of eligibility."""
import pandas as pd
import numpy as np
import duckdb
from lab.universe import D

R=D.parent/'results'
R.mkdir(exist_ok=True)
STORE=D/'research.duckdb'
# Approximate sectors for former constituents. Never model inputs.
SECTORS={
'Health Care':'ABC ABMD ALXN ANTM BIO CERN CTLT HOLX KVUE MOH OGN PKI PRGO TECH TFX VAR XRAY',
'Financials':'BK CMA DFS FI FRC LNC MKTX MMC PBCT RE SBNY SIVB UNM WLTW WU ZION',
'Consumer Staples':'CAG CPB K LW TAP WBA',
'Information Technology':'ANSS CDAY CTXS DAY DXC ENPH EPAM FLT IPGP JNPR MXIM NLOK PAYC QRVO SEDG XLNX XRX',
'Consumer Discretionary':'AAP BBWI BWA CZR ETSY FBHS GPS HBI KMX LB LEG LKQ MHK NWL PENN PVH TIF UA UAA VFC WHR',
'Communication Services':'ATVI DISCA DISCK DISH EA FB IPG LUMN MTCH NLSN PARA PSKY SATS TTD TWTR VIAC WBD',
'Real Estate':'ARE AVB DRE EQR PEAK SLG VNO',
'Industrials':'AAL ALK AMTM BLDR FLIR FLS INFO KSU POOL RHI VNT',
'Materials':'BLL CE CTVA EMN FMC MOS SEE SOLS WRK',
'Energy':'COG CTRA CXO FTI HES HFC MRO NOV PXD',
'Utilities':'AES'}
CLASS={t:k for k,v in SECTORS.items() for t in v.split()}

def price_block(prices, market):
    """Use exactly 253 closes. Do not fill missing quotes."""
    x=np.asarray(prices,dtype='float64')
    y=np.asarray(market,dtype='float64')
    if len(x)!=253 or not np.isfinite(x).all() or (x<=0).any():raise ValueError('invalid history')
    r=x[1:]/x[:-1]-1
    m=y[1:]/y[:-1]-1
    out={}
    for w in [5,10,21,42,63,126,189,252]:
        out[f'p_ret{w}']=x[-1]/x[-1-w]-1
    for w in [21,63,126,252]:
        a=r[-w:]
        v=x[-w:]
        vol=a.std(axis=0)
        out[f'p_sma{w}']=x[-1]/v.mean(axis=0)-1
        out[f'p_high{w}']=x[-1]/v.max(axis=0)-1
        out[f'p_low{w}']=x[-1]/v.min(axis=0)-1
        out[f'p_vol{w}']=vol*np.sqrt(252)
        out[f'p_down{w}']=np.sqrt(252*np.mean(np.minimum(a,0)**2,axis=0))
        out[f'p_win{w}']=(a>0).mean(axis=0)
        out[f'p_worst{w}']=a.min(axis=0)
        out[f'p_best{w}']=a.max(axis=0)
        out[f'p_draw{w}']=(v/np.maximum.accumulate(v,axis=0)-1).min(axis=0)
        out[f'p_adjusted{w}']=out[f'p_ret{w}']/(vol*np.sqrt(w)+1e-6)
        if w>21:
            centered=m[-w:]-m[-w:].mean()
            beta=np.mean(a*centered[:,None],axis=0)/(centered.var()+1e-12)
            out[f'p_beta{w}']=beta
            out[f'p_resid{w}']=(a-beta*centered[:,None]).std(axis=0)*np.sqrt(252)
            out[f'p_skip{w}']=x[-22]/x[-1-w]-1
    out['p_accel']=out['p_ret63']-(x[-64]/x[-127]-1)
    out['p_vol_change']=out['p_vol21']/(out['p_vol252']+1e-6)
    return pd.DataFrame(out,index=prices.columns)

def build_month(px, frame, date, end=None):
    i=px.index.get_loc(date)
    past=px.iloc[i-252:i+1][frame.ticker]
    valid=past.notna().all() & (past>0).all()
    cols=valid.index[valid]
    if len(cols)<250:raise ValueError('insufficient coverage '+date)
    features=price_block(past[cols],px.SPY.iloc[i-252:i+1])
    entry=frame.entry.iloc[0]
    if not date<entry:raise ValueError('same-day trading')
    f=frame.set_index('ticker').loc[cols].join(features)
    f['outcome_day']=end
    if end:
        window=px.loc[entry:end,cols]
        # Censored outcomes stay missing. This filter never controls eligibility.
        f['forward']=((window.iloc[-1]/window.iloc[0])-1).where(window.notna().all())
        f['spy_forward']=px.at[end,'SPY']/px.at[entry,'SPY']-1
    return f.reset_index(names='ticker')

def assemble_features(px,members):
    dates=dict(zip(members.date.str[:7],members.date))
    batches=[]
    for day,group in members.groupby('date',sort=True):
        end=dates.get(str(int(day[:4])+1)+day[4:7])
        batches.append(build_month(px,group,day,end))
    frame=pd.concat(batches,ignore_index=True)
    market=px[['SPY','TLT','IWM','GLD','HYG','LQD','USO','^VIX','^IRX','^TNX']].ffill(limit=3)
    context=market[['^VIX','^TNX','^IRX']].rename(columns={'^VIX':'vix','^TNX':'tenyear','^IRX':'short'})
    context['spread']=context.tenyear-context.short
    for k in ['SPY','TLT','IWM','GLD','HYG','LQD','USO']:
        context[k]=market[k].pct_change(63,fill_method=None)
    context['credit']=context.HYG-context.LQD
    context['breadth']=frame.groupby('date').p_ret63.apply(lambda g: (g>0).mean())
    return frame.join(context.add_prefix('m_'),on='date')


def guard(frame):
    if frame.duplicated(['date','ticker']).any():raise ValueError('Duplicate decision rows')
    if not (frame.date<frame.entry).all():raise ValueError('No same-day fills')
    for key in ['cpi_screen','payroll_screen','unemployment_screen','production_screen','news_date','filing_date']:
        known=frame[key].notna()
        if not (frame.loc[known,key]<frame.loc[known,'date']).all():raise ValueError('Look-ahead in '+key)
    age=(pd.to_datetime(frame.date)-pd.to_datetime(frame.filing_date)).dt.days
    if (age.dropna()<2).any():raise ValueError('Insufficient filing lag')
    if frame.loc[frame.news_date.isna(),'n_tone'].notna().any():raise ValueError('Undated news')
    if frame.loc[frame.filing_date.isna(),'f_roa'].notna().any():raise ValueError('Undated financials')

def enrich(market,fin,news,vintages):
    frame=market.merge(fin,on=['date','ticker'],validate='1:1').merge(news,on=['date','ticker'],validate='1:1').merge(vintages,on='date',validate='m:1')
    if len(frame)!=len(market):raise ValueError('Incomplete archive join')
    guard(frame)
    frame['sector']=frame.ticker.map(CLASS).fillna(frame.sector)
    for k in ['n_tone','n_market_tone','n_log_clusters']:
        frame[k+'_trailing']=frame.groupby('ticker')[k].transform(lambda v:v.rolling(3,min_periods=2).mean().round(7))
        # Never carry a statistic across a break in membership.
        day=pd.to_datetime(frame.date)
        frame.loc[(day-day.groupby(frame.ticker).shift(2)).dt.days.fillna(1000)>75,k+'_trailing']=np.nan
    return frame

def build():
    px=pd.read_parquet(D/'quotes.parquet')
    members=pd.read_csv(D/'members.csv')
    market=assemble_features(px,members)
    print('Monthly price rows',len(market),flush=True)
    fin=pd.read_csv(D/'fundamentals.csv.gz',dtype={'cik':'str'})
    news=pd.read_csv(D/'news.csv.gz')
    vintages=pd.read_csv(D/'vintages.csv').rename(columns={k:'m_'+k for k in ('cpi','unemployment','payroll','production')})
    frame=enrich(market,fin,news,vintages)
    frame['label']=frame.groupby('date').forward.rank(pct=True)-.5
    eligible=frame.groupby('date').agg(eligible=('ticker','size'),observable=('label','count'),sec=('filing_date','count'),news=('n_tone','count'))
    coverage=members.groupby('date').size().rename('index_names').to_frame().join(eligible)
    coverage.to_csv(R/'coverage.csv')
    print('Annual signals',coverage.loc[coverage.index.str.contains('-12-')].tail(8))
    # Persist audit keys with source metadata, micro and macro inputs, and labels.
    with duckdb.connect(str(STORE)) as db:
        for name,values in [('panel',frame),('roster',members),('vintages',vintages),('filings',fin),('news',news)]:
            db.register('stage',values)
            db.execute(f'CREATE OR REPLACE TABLE {name} AS SELECT * FROM stage')
            db.unregister('stage')
        db.execute('''CREATE OR REPLACE VIEW training AS SELECT * FROM panel
                      WHERE date >= '2010-12' AND outcome_day < '2020-12-30' AND label IS NOT NULL''')
        print('Training rows',db.sql('SELECT count(*),count(distinct ticker),min(date),max(date) FROM training').fetchall()[0])

def load():
    with duckdb.connect(str(STORE),read_only=True) as db:
        return db.sql('SELECT * FROM panel ORDER BY date,ticker').df()

if __name__=='__main__':build()


"""Offline evidence report, isolated from every training and paper workflow."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from evidence.repairs import (D,R,ROOT,K,RESEARCH_SNAPSHOT,require,save,digest,
                               sec_repairs,valuation_repairs,research_outcomes)
import json
import numpy as np
import pandas as pd
from lab.identity import crosswalk
from lab.news import make_features
from lab.price_review import DISPUTED

WINDOW_START='2010-12'
WINDOW_STOP='2025-12'
FAMILIES=['cpi','unemployment','payroll','production']


def verify():
    manifest=json.loads((R/'manifest.json').read_text())
    for parent,category in [(D,'sources'),(R,'artifacts')]:
        for filename,expected in manifest[category].items():
            require(digest(parent/filename)==expected,'Changed input '+filename)
    protocol=D.parent/'target_protocol.json'
    require(digest(protocol)==manifest['protocol_sha256'],'Changed portfolio specification')
    return json.loads(protocol.read_text())


def check_snapshots(roster):
    # Compare historical snapshots to intervals, never current membership.
    history=pd.read_csv(D/'history.csv').set_index('date').tickers
    ids=pd.read_csv(D/'identity.csv.gz',dtype={'historical_sic':str})
    require(not ids.duplicated(['date','security_id']).any(),'Duplicate share class')
    require(ids.identity_status.isin(['sec','fdic']).all(),'Unmapped issuer')
    age=(pd.to_datetime(ids.date)-pd.to_datetime(ids.classification_date)).dt.days
    keep=ids.classification_date.notna()
    require(age[keep&ids.identity_status.eq('sec')].between(2,550).all(),'Invalid sector clock')
    require(age[keep&ids.identity_status.eq('fdic')].ge(90).all(),'Bank clock')
    require(keep.eq(ids.historical_sector.ne('Unknown')).all(),'Undated industry')
    intervals=pd.read_csv(D/'intervals.csv',keep_default_na=False)
    coverage=roster.merge(intervals[['ticker','start_date','end_date']],
                          on=['ticker','start_date'],how='left',validate='m:1')
    require(coverage.end_date.notna().all() and coverage.start_date.le(coverage.date).all()
            and ((coverage.end_date=='')|coverage.end_date.gt(coverage.date)).all(),'Inactive member')
    for day,g in roster.groupby('date'):
        require(sorted(g.ticker)==sorted(history.loc[:day].iloc[-1].split(',')), 'Roster mismatch '+day)
    coverage=coverage.merge(ids[K+['issuer_id','security_id','classification_date']],on=K,
                            how='left',validate='1:1')
    require(coverage.security_id.notna().all(),'Unidentified class')
    return coverage


def publications(roster):
    n=pd.read_csv(D/'news.csv.gz')
    archive=pd.read_csv(D/'news_archives.csv')
    clusters=pd.read_csv(D/'news_clusters.csv.gz')
    rebuilt=make_features(roster,archive,clusters)
    pd.testing.assert_frame_equal(n,rebuilt,rtol=0,atol=5.1e-8)
    source=archive.set_index(archive.gkg_day.str[:7])
    n['source_day']=n.date.str[:7].map(source.gkg_day)
    n['premember_hit']=n.n_tone.notna()&n.source_day.lt(roster.start_date)
    require((n.news_date.isna()|n.news_date.lt(n.date)).all(),'News future')
    require(n.n_tone.notna().eq(n.n_coverage.eq(1)).all(),'Inconsistent text coverage')
    stats=[]
    v=pd.read_csv(D/'vintages.csv')
    require(sorted(roster.date.unique())==list(v.date),'Missing macro input month')
    for key in FAMILIES:
        code=v[key+'_vintage'].str.extract(r'(\d{2})([MQ])(\d+)$')
        month=code[2].astype(int)*np.where(code[1].eq('M'),1,3)
        past=pd.to_datetime(dict(year=2000+code[0].astype(int),month=month,day=1))+pd.offsets.MonthEnd()
        expected=past+pd.Timedelta(days=7)
        reveal=pd.to_datetime(v[key+'_screen'])
        gap=(pd.to_datetime(v.date)-reveal).dt.days
        period=pd.to_datetime(v[key+'_period'].str.replace(':','-')+'-01')
        require(np.isfinite(v[key]).all() and gap.between(1,180).all()
                and reveal.eq(expected).all() and period.le(past).all(),'Vintage chronology '+key)
        require(v.groupby(key+'_vintage')[key].nunique().max()==1,'Vintage value changed')
        stats.append(dict(source=key,observations=len(v),unique_releases=code.drop_duplicates().shape[0],
                          first=v.date.min(),last=v.date.max(),minimum_days=int(gap.min()),
                          maximum_days=int(gap.max()),rule='vintage end + seven days'))
    g=n.dropna(subset=['news_date']).drop_duplicates('date')
    gap=(pd.to_datetime(g.date)-pd.to_datetime(g.news_date)).dt.days
    stats.append(dict(source='gdelt',observations=len(g),unique_releases=archive.gkg_day.nunique(),
                      first=g.date.min(),last=g.date.max(),minimum_days=int(gap.min()),
                      maximum_days=int(gap.max()),rule='archive modification + 48 hours'))
    save(pd.DataFrame(stats),'release_clocks.csv')
    save(n.loc[n.premember_hit,K+['source_day','news_date']].merge(roster[K+['start_date']],on=K),
         'pre_membership_news.csv')
    return n


def panel_audit(roster,z,market):
    # Recompute market eligibility on the price calendar. Never count a cash payout as a quote.
    calendar=market.index
    require(calendar.is_unique and calendar.is_monotonic_increasing,'Invalid calendar')
    closes=pd.Series(calendar,index=calendar).groupby(calendar.str[:7]).last()
    frame=check_snapshots(roster)
    loc=calendar.get_indexer(frame.date)
    col=market.columns.get_indexer(frame.ticker)
    require(loc.min()>=252 and col.min()>=0,'Insufficient calendar')
    require((calendar[loc+1]==frame.entry).all() and
            frame.date.str[:7].map(closes).eq(frame.entry).all(),'Ineligible trade day')
    prices=market.to_numpy()
    counts=np.cumsum(np.isfinite(prices)&(prices>0),axis=0,dtype='int32')
    frame['history_sessions']=counts[loc,col]-np.where(loc>=253,counts[loc-253,col],0)
    frame['priced']=frame.history_sessions.eq(253)
    require(pd.MultiIndex.from_frame(frame.loc[frame.priced,K]).sort_values().equals(
        pd.MultiIndex.from_frame(z[K]).sort_values()),'History test differs from eligible keys')
    frame['entry_observed']=~np.isnan(prices[loc+1,col])
    next_month=(frame.date.str[:4].astype(int)+1).astype(str)+frame.date.str[4:7]
    frame['horizon']=next_month.map(closes).where(next_month<calendar[-1][:7])
    frame=frame.merge(z,on=K+['entry'],how='left',validate='1:1')
    mature=frame.priced&frame.horizon.notna()
    require(frame.loc[mature,'end'].eq(frame.loc[mature,'horizon']).all(),'Wrong endpoint')
    require(frame.loc[mature,'available'].ge(frame.loc[mature,'end']).all(),'Early outcome')
    require(frame.loc[~mature,['total','beat','loss','available']].isna().all().all(),'Pending label')
    require(frame.loc[frame.total.notna(),'entry_observed'].all(),'Untradeable outcome')
    require(frame.loss.dropna().between(0,1).all() and frame.total.dropna().ge(-1).all(),'Invalid return or loss')
    require(frame.loss.isna().eq(frame.total.isna()|frame.missing_sessions.ne(0)).all(),'Gapped drawdown')
    require(frame.beat.notna().equals(frame.total.notna()) and
            frame.beat.dropna().eq(frame.total.gt(frame.spy)[frame.beat.notna()].astype(float)).all(),'Wrong winner')
    m=frame[mature]
    require(np.allclose(m.spy,m.end.map(market.SPY)/m.entry.map(market.SPY)-1),'Benchmark mismatch')
    # A symbol change is not always an issuer exit. Check actual month-end membership on CIK.
    mapping=crosswalk()
    members=pd.read_csv(D/'history.csv').set_index('date').tickers
    issuer_at_end={}
    for end in frame.horizon.dropna().unique():
        keep=mapping.start.le(end)&(mapping.end.eq('')|mapping.end.gt(end))
        group=mapping[keep]
        require(sorted(group.ticker)==sorted(members.loc[:end].iloc[-1].split(',')),
                'Month-end interval coverage mismatch '+end)
        require(group.issuer_id.notna().all(),'Unknown horizon identity')
        issuer_at_end[end]=set(group.issuer_id)
    frame['issuer_exit']=[uid not in issuer_at_end[end] if pd.notna(end) else None
                          for uid,end in zip(frame.issuer_id,frame.horizon)]
    frame['symbol_exit']=frame.end_date.ne('')&frame.end_date.le(frame.horizon)
    return frame


def compare_groups(frame):
    windows={
        'all_completed':frame.horizon.notna(),
        '15_years':frame.date.between(WINDOW_START,WINDOW_STOP,inclusive='left'),
        'five_annual_decisions':frame.date.str[5:7].eq('12')&frame.date.str[:4].between('2020','2024')
    }
    allrows=[]
    for label,mask in windows.items():
        segment=frame.loc[mask].copy()
        require(segment.horizon.notna().all(),'Pending outcome in completed cohort')
        segment['return_observed']=segment.total.notna()
        segment['path_observed']=segment.loss.notna()
        segment['sec']=segment.filing_date.notna()
        segment['tone']=segment.n_tone.notna()
        cols=['priced','return_observed','path_observed','sec','tone','candidate']
        issuer=segment.groupby(['date','issuer_id','issuer_exit'])[cols].max().reset_index()
        for level,exit_var,table in [('symbol','symbol_exit',segment),
                                     ('security_by_issuer','issuer_exit',segment),
                                     ('issuer','issuer_exit',issuer)]:
            for exited,g in table.groupby(exit_var):
                count=len(g)
                priced=int(g.priced.sum())
                valid=int(g.return_observed.sum())
                paths=int(g.path_observed.sum())
                allrows.append(dict(window=label,unit=level,at_horizon='exited' if exited else 'active',
                    roster=count,entities=g.issuer_id.nunique(),priced=priced,missing_history=count-priced,
                    missing_history_pct=100*(1-priced/count),returns=valid,missing_returns=priced-valid,
                    missing_returns_pct=100*(1-valid/priced),paths=paths,missing_paths=priced-paths,
                    missing_paths_pct=100*(1-paths/priced),missing_overall_pct=100*(1-valid/count),
                    filings=int(g.sec.sum()),tone=int(g.tone.sum()),
                    added_if_candidate_accepted=int((~g.return_observed&g.candidate).sum())))
    result=pd.DataFrame(allrows)
    save(result,'attrition.csv')
    return result


def missing(frame,market):
    eligible=frame[frame.horizon.notna()&frame.priced&frame.total.isna()].copy()
    eligible["issuer_exit"]=eligible.issuer_exit.astype(int)
    def classify(r):
        if not r.entry_observed:return 'No tradable entry'
        if r.ticker in DISPUTED and any(r.entry<=d<=r.end for d in DISPUTED[r.ticker]):
            return 'Disputed adjustment'
        if r.candidate:return 'Candidate supplement'
        if r.ticker=='DRE':return 'DRE dividend review'
        if r.ticker in ('SBNY','SIVB','FRC'):return 'Bank recovery unverified'
        if pd.isna(market.at[r.end,r.ticker]):return 'Missing end price or proceeds'
        return 'Incomplete path or continuity'
    eligible['reason']=[classify(r) for r in eligible.itertuples()]
    save(eligible[K+['issuer_id','security_id','entry','end','missing_sessions','reason']],
         'unresolved.csv')
    save(eligible.groupby(['reason','ticker','issuer_id']).agg(rows=('date','size'),first=('date','min'),
         last=('date','max'),exited=('issuer_exit','sum')).reset_index().sort_values(
         ['rows','ticker'],ascending=[False,True]),'repair_queue.csv')
    save(frame[~frame.priced].groupby(['issuer_id','ticker']).agg(
         rows=('date','size'),first=('date','min'),last=('date','max'),
         best_history=('history_sessions','max')).reset_index().sort_values(
         ['rows','ticker'],ascending=[False,True]),'history_queue.csv')
    return eligible.reason.value_counts()


def training_audit(z,frame,protocol,candidates):
    fits=pd.read_csv(R/'fits.csv')
    flags=frame.set_index(K).reindex(pd.MultiIndex.from_frame(z[K])).reset_index(drop=True)
    rows=[]
    for r in fits.itertuples():
        eligible=z.date.ge(WINDOW_START)&z.end.notna()&z.end.lt(r.cutoff)&z.date.lt(r.cutoff)
        dates=sorted(z.date[eligible].unique())[-protocol['training_months']:]
        mask=eligible&z.date.isin(dates)&z.available.lt(r.cutoff)
        part=z[mask]
        require((part.date.min(),part.date.max(),part.end.max(),part.available.max(),
                 part.date.nunique(),part.total.count(),part.loss.count())==(
                 r.first,r.last,r.through,r.available,r.months,r.terminal_rows,r.risk_rows),
                'Training cohort mismatch '+str(r.year))
        prior=fits[fits.year<r.year]
        mature=prior[prior.signal.isin(z.loc[mask&z.beat.notna(),'date'])]
        size=protocol['calibration_folds']
        needed=mature.year.tolist()[-size:] if len(mature)>=size else []
        require(json.loads(r.calibration_years)==needed,'Calibration year mismatch')
        possible=candidates[candidates.date.isin(dates)&candidates.end.lt(r.cutoff)&
                            candidates.available.lt(r.cutoff)]
        require(possible.use_after.ge(r.cutoff).all(),'Supplement chronology changed')
        rows.append(dict(year=r.year,cutoff=r.cutoff,months=r.months,latest_outcome=r.through,
                         latest_available=r.available,returns=r.terminal_rows,paths=r.risk_rows,
                         publication_conflicts=int(flags.loc[mask&z.total.notna(),'early'].sum()),
                         corrected_rows=int(flags.loc[mask&z.total.notna(),'corrected'].sum()),
                         matured_supplement_rows=len(possible),admitted_supplements=0))
    result=pd.DataFrame(rows)
    save(result,'cohorts.csv')
    return result


def accounting(market,marks,events,protocol):
    """Re-price the ledger from observed entries and documented holding proceeds.

    The published ledger supplies the trades. This validates their conservation,
    execution and valuation independently of the original ledger simulator.
    """
    ledger=pd.read_csv(R/'ledger.csv')
    picks=pd.read_csv(R/'picks.csv')
    accounts=pd.read_csv(R/'accounts.csv')
    daily=pd.read_csv(R/'daily.csv',index_col='date')
    rate=protocol['trade_cost_bps']/10000
    rows=[]
    for model,periods in accounts.groupby('model'):
        holdings={}
        cash=10000.
        for account in periods.sort_values('year').itertuples():
            start,stop=account.trade,account.end
            g=ledger.loc[(ledger.model==model)&(ledger.year==account.year)].set_index('ticker')
            p=picks.loc[(picks.model==model)&(picks.year==account.year)]
            held=g.loc[g.selected]
            require(held.index.is_unique and set(held.index)==set(p.ticker)
                    and len(held)==protocol['size']<=20 and p.issuer_id.is_unique and
                    p.sector.value_counts().max()<=protocol['max_per_industry'],'Invalid portfolio')
            require((p.date<p.trade).all() and p.trade.eq(start).all() and
                    np.allclose(p.weight,1/len(p)),'Order dates and weights')
            require(set(g.index)==set(holdings)|set(held.index),'Incorrect carryover')
            require(np.allclose(g.opening,g.index.map(lambda name:holdings.get(name,0.)),atol=1e-8)
                    and np.allclose(g.traded,g.invested-g.opening,atol=1e-8),'Trade reconciliation')
            opening=cash+sum(holdings.values())
            fees=float(g.traded.abs().sum()*rate)
            require(np.isclose(opening,account.opening) and np.isclose(cash,account.cash_before)
                    and np.isclose(daily.at[start,model],opening) and
                    np.allclose(g.fee,g.traded.abs()*rate) and np.isclose(fees,account.fees)
                    and np.isclose(g.traded.abs().sum(),account.traded),'Funding or fee error')
            require(np.allclose(held.invested,(opening-fees)/len(held)) and
                    np.allclose(held.trade_price,market.loc[start,held.index])
                    and np.allclose(held.units*held.trade_price,held.invested),'Invalid fill')
            px=marks.loc[start:stop,held.index].copy()
            gaps=int(px.isna().sum().sum())
            if gaps:
                require(px.columns[px.isna().any()].tolist()==['SIVB'] and
                        px.index[px.SIVB.isna()].min()=='2023-03-10','Undocumented price gaps')
                px.loc['2023-03-10':,'SIVB']=0.
            require(np.isfinite(px.to_numpy()).all(),'Missing daily mark')
            value=px.mul(held.units,axis=1)
            nav=value.sum(axis=1)
            nav.iloc[0]=opening
            actual=daily.loc[start:stop,model]
            require(nav.index.equals(actual.index) and np.allclose(value.iloc[-1],held.ending),
                    'Incomplete NAV or wrong settlement')
            error=float(np.max(np.abs(nav-actual)))
            require(error<1e-6 and abs(nav.iloc[-1]-account.closing)<1e-6,'NAV drift')
            holdings=value.iloc[-1].to_dict()
            cash=0.
            for event in events.itertuples():
                if event.ticker in holdings and start<event.effective<=stop:
                    conversion=holdings.pop(event.ticker)
                    if event.action=='cash':
                        cash+=conversion
                    else:
                        require(not pd.notna(event.cash_component) or event.cash_component==0,
                                'Mixed-consideration settlement needs a component audit')
                        holdings[event.successor]=holdings.get(event.successor,0)+conversion
            rows.append(dict(model=model,year=account.year,end=stop,picks=len(p),opening=opening,
                             fees=fees,closing=nav.iloc[-1],sessions=len(px)-1,
                             unavailable_marks=gaps,max_error_usd=error))
    for symbol in ['SPY','QQQ']:
        reference=market.loc[daily.index,symbol]
        require(np.allclose(10000*reference/reference.iloc[0],daily[symbol.lower()],
                            atol=.01,rtol=0),'ETF benchmark mismatch')
    result=pd.DataFrame(rows)
    save(result,'account_checks.csv')
    return result


def check_valuations(z,candidates):
    pd.testing.assert_frame_equal(research_outcomes(z,RESEARCH_SNAPSHOT),z)
    following=research_outcomes(z,'2026-12-28')
    expected=candidates.quality.eq('candidate').sum()
    require((following.total.count()-z.total.count())==expected and
            (following.loss.count()-z.loss.count())==expected,'Research-only label increment')
    for key in ['total','loss','beat']:
        keep=z[key].notna()
        require(np.array_equal(z.loc[keep,key],following.loc[keep,key]),'Revised baseline outcome')


def run():
    protocol=verify()
    roster=pd.read_csv(D/'members.csv')
    z=pd.read_parquet(R/'outcomes.parquet')
    n=publications(roster)
    candidates,market,marks,events=valuation_repairs(z)
    from evidence.sensitivity import ranks,annual
    annual(z,candidates)
    check_valuations(z,candidates)
    print('Reproduced',len(z),'target rows from the unmodified market and settlement files.',flush=True)
    frame=panel_audit(roster,z,market)
    financials=pd.read_csv(D/'fundamentals.csv.gz')
    log,audit=sec_repairs(financials)
    ranks(z,financials)
    fields=['filing_date','period_end','float_date','f_roa','f_sales_yoy','v_earnings_float']
    frame=frame.merge(financials[K+fields],on=K,validate='1:1').merge(
        log[K+['early','corrected','confirmed','rule']],on=K,validate='1:1').merge(
        n[K+['news_date','n_tone','n_market_tone']],on=K,validate='1:1').merge(
        candidates[K+['quality']],on=K,how='left',validate='1:1')
    require(len(frame)==len(roster),'Roster join dropped rows')
    require((pd.to_datetime(frame.date)-pd.to_datetime(frame.filing_date)).dt.days.dropna().ge(2).all(),
            'Original filing lag')
    for key,days in [('period_end',210),('float_date',610)]:
        dates=frame[key].notna()
        require((frame.loc[dates,key]<=frame.loc[dates,'filing_date']).all()
            and (pd.to_datetime(frame.date)-pd.to_datetime(frame[key])).dt.days.dropna().between(0,days).all(),
            'Future or stale source '+key)
    frame['candidate']=frame.quality.eq('candidate')
    frame['unresolved']=frame.status.eq('unresolved')
    frame['mature']=frame.priced&frame.horizon.notna()
    frame['unmatched']=frame.rule.eq('no_acceptance_record')
    series=frame.groupby('date').agg(roster=('ticker','size'),issuers=('issuer_id','nunique'),
        classified=('classification_date','count'),history=('priced','sum'),mature=('mature','sum'),
        measured=('total','count'),drawdown=('loss','count'),unresolved=('unresolved','sum'),
        filings=('filing_date','count'),roa=('f_roa','count'),sales_growth=('f_sales_yoy','count'),
        earnings_float=('v_earnings_float','count'),release_conflicts=('early','sum'),
        unmatched_acceptance=('unmatched','sum'),adjusted_financial_rows=('corrected','sum'),
        news_snapshot=('news_date','count'),tone=('n_tone','count'),market_tone=('n_market_tone','count'),
        candidate=('candidate','sum')).reset_index()
    save(series,'monthly.csv')
    groups=compare_groups(frame)
    reasons=missing(frame,market)
    train=training_audit(z,frame,protocol,candidates)
    accounts=accounting(market,marks,events,protocol)
    verify()
    sources=[D/'news_clusters.csv.gz',R/'manifest.json',R/'valuation_sources.json',
             R/'daily.csv',R/'ledger.csv',R/'picks.csv',R/'accounts.csv',D.parent/'target_protocol.json']
    save(pd.DataFrame([{'input':str(path.relative_to(ROOT)),'sha256':digest(path)} for path in sources]),
         'dependencies.csv')
    print(groups.query("unit=='issuer'").to_string(index=False))
    print(series.drop(columns='date').sum().to_string())
    print(reasons.to_string(),train.to_string(index=False))
    print('Maximum account error',accounts.max_error_usd.max())


if __name__=='__main__':run()

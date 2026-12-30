"""Post-hoc checks for coverage effects, kept outside the primary study."""
from .compare import (np,pd,ml,threadpool_limits,hashes,digest,put,encode,valid,
                      HERE,OUT,KEY,TESTS,inputs,fit,reduction)
import json

def main():
    lock=json.loads((OUT/'plan.json').read_text())
    valid(lock['hashes']==hashes(),'Research inputs changed')
    d=ml.clean(ml.data())
    primary=inputs(d)['primary']
    calendar=HERE/'surprise/calendar.parquet'
    wide=inputs(d,{'surprise':calendar})['primary'].add_suffix('_calendar')
    seen=primary.notna().astype(float).add_suffix('_seen')
    # Indicators only. Keep one flag when both measures are always observed together.
    flags={'revisions':['rev_shift_seen'],'surprise':['surprise_sign_seen'],
           'ownership':['own_active_seen','own_change_seen'],
           'options':['options_log_adv_seen','options_surge_seen']}
    flags['combined']=sum(flags.values(),[])
    tests={'calendar':list(wide)}
    for k,fields in TESTS.items():
        tests[k+'_availability']=flags[k]
        tests[k+'_valuesAndAvailability']=fields+flags[k]
    data=pd.concat([primary,seen,wide],axis=1)
    with threadpool_limits(limits=1):
        a,_,coverage=fit(d,{'check':data},tests)
    valid(coverage.available.all(),'Constant fields')
    ref=pd.read_parquet(OUT/'forecasts.parquet')
    valid(a[KEY].equals(ref[KEY]) and np.array_equal(a.event,ref.event),'Unmatched diagnostic')
    same=ref.primary_surprise_seen
    valid(a.loc[same,'check_calendar_seen'].all(),'Missing common observations')
    rows=[]
    for period,x in [('pooled',a),*a.groupby('year')]:
        for k in TESTS:
            availability='check_'+k+'_availability'
            augmented='check_'+k+'_valuesAndAvailability'
            v=reduction(x,availability)
            both=reduction(x,augmented)
            rows.append(dict(period=period,group=k,coverageOnly=v,coverageAndValues=both,
                             incrementalReduction=1-(1-both)/(1-v)))
    diagnostics=pd.DataFrame(rows)
    cal=[]
    for sample,mask in [('all',a.event.notna()),('dated',same),('calendar',a.check_calendar_seen)]:
        cal.append(dict(sample=sample,rows=int(mask.sum()),calendarReduction=reduction(a[mask],'check_calendar'),
                        datedReduction=reduction(ref[mask],'primary_surprise')))
    calendar_results=pd.DataFrame(cal)
    target=HERE/'diagnostics'
    files={'availability.csv':diagnostics.to_csv(index=False).encode(),
           'calendar.csv':calendar_results.to_csv(index=False).encode(),
           'forecasts.parquet':a.to_parquet(index=False,compression='zstd')}
    for name,b in files.items():
        put(target/name,b)
    put(target/'manifest.json',encode(dict(plan=digest((OUT/'plan.json').read_bytes()),
          script=digest((HERE/'diagnostics.py').read_bytes()),calendar=digest(calendar.read_bytes()),
          outputs={k:digest(b) for k,b in files.items()})))
    print(diagnostics.head().to_string(index=False))
    print(calendar_results.to_string(index=False))

if __name__=='__main__':
    main()

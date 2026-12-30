"""Point-in-time access to public data as actually captured, never backdated."""
import argparse,gzip,json
from . import run
from .parse import instant,valid

def asof(cutoff,allow_partial=False):
    """Latest completed capture no later than a timezone-aware ISO cutoff.

    Raising on a partial capture prevents a silent rollback to favorable data.
    The current capture may correspond to an older trading session.
    """
    when=instant(cutoff)
    if when>run.now():raise ValueError('Cutoff is still in the future')
    files=sorted(f for f in run.SNAPS.glob('*.json.gz')
                 if f.name<=when.strftime('%Y%m%dT%H%M%S%fZ.json.gz'))
    if not files:raise LookupError('No snapshot had been captured at the requested time')
    prior=None
    months={}
    for f in files:
        raw=gzip.decompress(f.read_bytes())
        s=json.loads(raw)
        valid(f.name==run.filename(s) and instant(s['asOf'])<=when,'Snapshot filename or time mismatch')
        valid(s['previous']==prior,'Broken chain')
        run.month_add(months,s)
        prior=run.digest(raw)
    run.validate_records(s,set(),True)
    data=run.publish(s,prior,months,len(files))
    if not allow_partial and (data['warnings'] or any(x['status']!='ok' for x in data['sources'])):
        raise ValueError('Incomplete snapshot. Inspect source status before using it.')
    return data

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('cutoff',help='ISO 8601 timestamp with a numeric offset or Z')
    p.add_argument('--allow-partial',action='store_true',help='Expose failures for review')
    a=p.parse_args()
    print(run.encode(asof(a.cutoff,a.allow_partial)).decode(),end='')


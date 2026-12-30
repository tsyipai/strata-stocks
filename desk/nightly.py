"""Run only the Phase 5 tasks and refresh the separate market desk."""
import argparse,fcntl,json,os,subprocess,sys
from pathlib import Path
from datetime import datetime,timezone
from forward27.prices import NY
from .publish import HERE,ROOT,WEB,check,publish

def execute(module,action):
    r=subprocess.run([sys.executable,'-B','-m',module,action],cwd=ROOT,stdout=subprocess.PIPE,
        env={**os.environ,'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1'},text=True)
    if r.returncode:raise RuntimeError(module+' '+action+' failed')
    return json.loads(r.stdout)

def update(verify_only=False):
    old=execute('next27.run','check')
    check(old['mandate']==json.loads((HERE/'mandate.json').read_text())['seal'],'H–J mandate changed')
    failures=[]
    last=old
    if not verify_only:
        try:
            execute('next27.run','sync')
        except RuntimeError:
            # The command enforces real time and skips completed decisions on retry.
            try:execute('next27.run','sync')
            except RuntimeError:failures.append('H–J sync failed twice. Check quotes and outstanding decisions.')
        last=execute('next27.run','check')
        check(last['mandate']==old['mandate'],'Mandate drift')
        try:execute('observatory.run','collect')
        except RuntimeError:failures.append('Collection failed. Showing latest verified market archive.')
        for name in ('enrichment.daily','enrichment.finra.live'):
            try:execute(name,'collect')
            except RuntimeError:failures.append(name+' failed. Review the last verified timestamp.')
    audit=execute('observatory.run','check')
    publish()
    data=json.loads((WEB/'desk.json').read_text())
    check(audit['snapshot']==data['feed']['snapshot'],'Archive changed during publication')
    print(json.dumps(dict(asOf=data['asOf'],newDecisions=last['decisions']-old['decisions'],
        decisions=last['decisions'],marks=last['marks'],last=last['last'],
        warnings=data['warnings']+audit['warnings']+failures,
        attention={a['id']:a['warnings'] for a in data['accounts'] if a['id'] in 'HIJ' and a['warnings']},
        reports=[r['month'] for r in data['reports'] if r['closed'] and r['end']==data['due']])))
    if failures:raise SystemExit(1)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--publish-only',action='store_true',help='Validate and export without issuing decisions or fetching quotes.')
    a=parser.parse_args()
    with (HERE/'.lock').open('a') as handle:
        fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
        update(a.publish_only)

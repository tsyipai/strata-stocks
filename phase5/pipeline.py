"""Replay Phase 5, verify all seals and check scores before building the website."""
import argparse
from pathlib import Path
import os,subprocess,sys,json
HERE=Path(__file__).resolve().parent

def step(name,*arguments,expected=None):
    print(f'Running {name}', *arguments,flush=True)
    out=subprocess.run([sys.executable,'-B','-m',name,*arguments],check=True,cwd=HERE.parent,
        stdout=subprocess.PIPE if expected else None,env={**os.environ,'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1'})
    if expected:
        if json.loads(out.stdout)!=json.loads((HERE/expected).read_text()):
            raise ValueError(f'Verification differs from {expected}')
        print('Matched',expected,flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--retrain',action='store_true',help='Replay the 600 policy cohorts and compare model files.')
    p.add_argument('--rebuild',action='store_true',help='Reproduce accounts and follow-up analyses, then refresh the study pages.')
    a=p.parse_args()
    step('lab.target_paper','check')
    step('forward27.run','check')
    step('phase4.quality.check')
    step('phase4.quality.audit_extra')
    step('next27.verify')
    step('observatory.run','audit')
    step('phase5.insiders.check')
    step('unittest','phase5.test_ml','phase5.test_check','phase5.insiders.test_insiders',
         'desk.test_desk','next27.test_run','observatory.test_run')
    if a.retrain:step('phase5.ml')
    if a.rebuild:step('phase5.run','--replay')
    step('phase5.check',expected='verification.json')
    if a.rebuild:step('phase5.analysis')
    step('phase5.stress_check',expected='stress-verification.json')
    if a.rebuild:
        for name in ['periods','reconcile','export']:step('phase5.'+name)
    step('forward27.run','check')
    step('lab.target_paper','check')
    step('next27.run','check')
    print('Study verified.',flush=True)

if __name__=='__main__':main()

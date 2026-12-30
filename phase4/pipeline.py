"""Replay Phase 4, verify both seals and check scores before building the website."""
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
    p.add_argument('--retrain',action='store_true',help='Replay the 450 fitted policy cohorts and compare model files.')
    p.add_argument('--rebuild',action='store_true',help='Reproduce accounts and follow-up analyses, then refresh the study pages.')
    a=p.parse_args()
    step('lab.target_paper','check')
    step('forward27.run','check')
    step('phase4.quality.check')
    step('phase4.quality.audit_extra')
    step('unittest','phase4.test_ml','phase4.test_check','phase4.test_engine')
    if a.retrain:step('phase4.ml')
    if a.rebuild:step('phase4.run','--replay')
    step('phase4.check',expected='verification.json')
    if a.rebuild:step('phase4.analysis')
    step('phase4.stress_check',expected='stress-verification.json')
    if a.rebuild:
        for name in ['boundary','attribution','reconcile','export']:step('phase4.'+name)
    step('forward27.run','check')
    step('lab.target_paper','check')
    print('Study verified.',flush=True)

if __name__=='__main__':main()

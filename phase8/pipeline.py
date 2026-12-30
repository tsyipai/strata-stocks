"""Run offline checks, estimation, selection and the locked comparisons."""
import os
import subprocess
import sys
from .common import HERE


def run():
    env = {**os.environ,'OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','OMP_NUM_THREADS':'1'}
    steps = ['unittest phase8.external.test_external phase8.stocks.test_study phase8.ml.test_models',
             'phase8.prepare','phase8.research','phase8.diagnostics','unittest phase8.test_research','phase8.report']
    for step in steps:
        print('Running',step,flush=True)
        subprocess.run([sys.executable,'-B','-m',*step.split()],cwd=HERE.parent,env=env,check=True)
    print('Phase 8 complete. Open phase8/Results.html.')


if __name__=='__main__':
    run()

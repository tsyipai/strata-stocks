"""Run a complete offline research replay. No external calls or live portfolio code."""
import os
import subprocess
import sys
from .common import HERE


def run():
    env = {**os.environ,'OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','OMP_NUM_THREADS':'1'}
    steps = ['unittest phase7.international.test_international phase7.test_learn phase7.test_engine',
             'phase7.research','phase7.report_checks','unittest phase7.test_results','phase7.report']
    for step in steps:
        print('Running',step,flush=True)
        subprocess.run([sys.executable,'-B','-m',*step.split()],cwd=HERE.parent,env=env,check=True)
    print('Phase 7 verified. Open phase7/Results.html.')


if __name__=='__main__':
    run()

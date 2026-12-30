"""Single-command offline audit, chronological trial run and report generation."""
import os,subprocess,sys
from .common import HERE

def run():
    env={**os.environ,'OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','OMP_NUM_THREADS':'1'}
    for step in ['unittest phase6.market.test_market phase6.breadth.test_breadth phase6.context.test_context phase6.test_engine',
                 'phase6.research','unittest phase6.test_research','phase6.diagnostics','phase6.report']:
        print('Running',step,flush=True)
        subprocess.run([sys.executable,'-B','-m',*step.split()],cwd=HERE.parent,env=env,check=True)
    print('Completed 300 experiments. Open phase6/Results.html.')
if __name__=='__main__': run()

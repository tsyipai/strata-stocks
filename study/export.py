"""Build app resources only from complete published replays."""
import csv
import json
import subprocess
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent


def table(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


def build():
    earlier={int(float(d['trial'])):d for d in table(ROOT/'checks/earlier_summary.csv') if d['trial']}
    refits=table(ROOT/'evidence/refit_summary.csv')
    strict=table(HERE/'confirmed.csv')
    trials=table(HERE/'results.csv')
    assert len(strict)==len(trials)==50
    for i,(s,t) in enumerate(zip(strict,trials,strict=True),1):
        assert int(s['id'])==int(t['id'])==i and s['rule']==t['rule']
        assert abs(float(s['original'])-float(t['total']))<1e-10
        for yr in range(2021,2026):
            names=s['picks_'+str(yr)].split()
            assert 0<len(names)==len(set(names))<=20
    for f in refits:
        if f['rule']=='level_utility' and f['policy']=='confirmed':
            assert abs(float(strict[3]['confirmed'])-float(f['net']))<1e-10
    notes=(HERE/'REVIEWS.md').read_text().split('\n## ')[1:]
    assert len(notes)==5
    supplement=dict(earlier=earlier,strict=strict,notes=notes)
    subprocess.run(['node',str(HERE/'publish.cjs')],input=json.dumps(supplement),text=True,check=True)
    subprocess.run(['python','-B',str(ROOT/'bundle.py')],check=True)


if __name__=='__main__':
    build()

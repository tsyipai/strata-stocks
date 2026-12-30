"""Check the public research release using only the Python standard library."""
import ast
import csv
import hashlib
import json
import math
from datetime import date
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent


class Index(HTMLParser):
    def __init__(self):
        super().__init__()
        self.pages = set()

    def handle_starttag(self, name, attrs):
        if name == 'a' and dict(attrs)['href'].endswith('.html'):
            self.pages.add(dict(attrs)['href'])


def check():
    entries = (ROOT / 'PUBLIC.sha256').read_text(encoding='utf-8').splitlines()
    for entry in entries:
        expected, rel = entry.split('  ', 1)
        f = ROOT / rel
        if hashlib.sha256(f.read_bytes()).hexdigest() != expected:
            raise ValueError(f'Unexpected file content in {rel}')
        if f.suffix == '.py':
            ast.parse(f.read_bytes(), filename=rel)
    idx = Index()
    idx.feed((ROOT / 'index.html').read_text(encoding='utf-8'))
    if len(idx.pages) != 11 or not all((ROOT / p).is_file() for p in idx.pages):
        raise ValueError('Missing report')
    with (ROOT / 'phase8/Trials.csv').open(encoding='utf-8', newline='') as f:
        trials = list(csv.DictReader(f))
    counts = Counter(t['family'] for t in trials)
    if counts != dict(R=50, G=40, M=40, S=40, V=30) or len({t['id'] for t in trials}) != 200:
        raise ValueError('Unexpected trial register')
    with (ROOT / 'phase9/Trials.csv').open(encoding='utf-8', newline='') as f:
        new = list(csv.DictReader(f))
    if (Counter(t['family'] for t in new) != dict(E=50,Q=40,V=40,R=40,C=30,M=30,T=20)
            or len({t['id'] for t in new}) != 250 or max(int(t['names']) for t in new)>20
            or sum(t['finalist']=='True' for t in new)!=6):
        raise ValueError('Unexpected Phase 9 register')
    status=json.loads((ROOT/'dashboard/status.json').read_text())
    through=date.fromisoformat(status['through'])
    if set(status)!={'through','accounts'} or len(status['accounts'])!=10:
        raise ValueError('Unexpected public snapshot')
    for mark,ret,state in status['accounts']:
        if mark is None:
            if ret is not None or state not in ('pending','selected','missed'):
                raise ValueError('Invalid unmarked status')
        elif not (state in ('live','complete') and date(2026,12,31)<=date.fromisoformat(mark)<=through
                  and type(ret) in (int,float) and math.isfinite(ret) and ret>=-1):
            raise ValueError('Invalid mark')
    print(f'Checked {len(entries)} files, {len(idx.pages)} reports and {len(trials)+len(new)} Phase 8–9 experiments.')


if __name__ == '__main__':
    check()

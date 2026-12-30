"""Check the public research release using only the Python standard library."""
import ast
import csv
import hashlib
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent


class Index(HTMLParser):
    def __init__(self):
        super().__init__()
        self.pages = set()

    def handle_starttag(self, name, attrs):
        if name == 'a':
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
    if len(idx.pages) != 10 or not all((ROOT / p).is_file() for p in idx.pages):
        raise ValueError('Missing report')
    with (ROOT / 'phase8/Trials.csv').open(encoding='utf-8', newline='') as f:
        trials = list(csv.DictReader(f))
    counts = Counter(t['family'] for t in trials)
    if counts != dict(R=50, G=40, M=40, S=40, V=30) or len({t['id'] for t in trials}) != 200:
        raise ValueError('Unexpected trial register')
    print(f'Checked {len(entries)} files, {len(idx.pages)} reports and {len(trials)} experiments.')


if __name__ == '__main__':
    check()

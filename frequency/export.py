"""Package only complete, hash-checked review logs. Works offline in modern browsers."""
import base64
import csv
import gzip
import json
from pathlib import Path
from hashlib import sha256
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
DATA=HERE/'results'


def records(filename):
    textual={'window','rule','mode','signal','entry','end','names','buys','sells','security','tickers','control'}
    with (DATA/(filename+'.csv')).open() as f:
        for r in csv.DictReader(f):
            yield {k:(v if k in textual else int(v) if v.isdigit() else float(v)) for k,v in r.items()}


def build():
    state=json.loads((DATA/'manifest.json').read_text())
    for name,h in state['files'].items():
        assert sha256((DATA/name).read_bytes()).hexdigest()==h
    key=lambda r:(r['window'],r['rule'],r['mode'],r['freq'])
    rows={key(r):dict(**r,years=[],reviews=[]) for r in records('summary')}
    for file,k in [('annual','years'),('ledger','reviews')]:
        for r in records(file):
            rows[key(r)][k].append({a:v for a,v in r.items() if a not in ('window','rule','mode','freq')})
    benchmarks={(b['window'],b['rule']):dict(**b,years=[]) for b in records('benchmarks')}
    for y in records('benchmark_years'):
        benchmarks[y['window'],y['rule']]['years'].append(dict(year=y['year'],net=y['net']))
    assert len(rows)==288 and len(benchmarks)==8
    for r in rows.values():
        assert len(r['reviews'])==r['freq']*len(r['years'])
    cash=list(records('cash_comparison'))
    attribution=list(records('attribution'))
    assert len(cash)==108 and len(attribution)>0
    payload=json.dumps(dict(rows=list(rows.values()),benchmarks=list(benchmarks.values()),
        cash=cash,attribution=attribution),separators=(',',':'),allow_nan=False)
    packed=base64.b64encode(gzip.compress(payload.encode(),compresslevel=7,mtime=0)).decode()
    code=(HERE/'view.js').read_text()+'\n'+(HERE/'load.js').read_text().replace('__FREQUENCY_GZIP__',packed)
    assert '</script>' not in code
    (ROOT/'web/frequency.js').write_text(code)
    page="""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Trading frequency · Strata</title>
<style>body{background:#f6f8fc;font:14px Arial,sans-serif;color:#141f35;margin:0 auto;padding:12px clamp(12px,4vw,60px) 45px;max-width:1260px}
header{font-size:20px;letter-spacing:-.6px;font-weight:bold;padding-top:7px}header span{margin-left:14px;color:#536580;font-size:13px;font-weight:400;letter-spacing:0}</style>
</head><body><header>Strata <span>Historical research · 2011–2025</span></header><main></main>
<script>"""+code+"""\nshowFrequency(document.querySelector('main'));</script></body></html>"""
    (ROOT/'Trading-frequency.html').write_text(page)
    subprocess.run([sys.executable,'-B',str(ROOT/'bundle.py')],check=True)


if __name__=='__main__':build()

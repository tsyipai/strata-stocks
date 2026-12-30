"""Publish the read-only, printable offline tracker and the website assets."""
import base64,json
from pathlib import Path
from .run import BASE,ROOT,atomic


def export(payload):
    raw=json.dumps(payload,allow_nan=False,ensure_ascii=False).replace('<',r'\u003c')
    js=(BASE/'view.js').read_text()+'\n'+(BASE/'load.js').read_text().replace('__SNAPSHOT__',raw)
    if '</script>' in js:raise ValueError('Unexpected script tag')
    atomic(ROOT/'web/forward27.js',js)
    font=base64.b64encode((ROOT/'web/inter.woff2').read_bytes()).decode()
    page="""<!DOCTYPE html><html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>2027 paper portfolios · Strata</title>
<style>@font-face{font-family:Inter;src:url(data:font/woff2;base64,"""+font+""")}
body{background:#f6f8fc;margin:0 auto;max-width:1260px;padding:18px clamp(12px,4vw,60px) 45px;color:#122345;font:14px Inter,sans-serif}
header{font-size:21px;letter-spacing:-.6px;font-weight:740}header span{margin-left:12px;font-size:13px;font-weight:480;letter-spacing:0;color:#536580}</style>
</head><body><header>Strata <span>Portfolio research</span></header><main></main><script>
window.OFFLINE_PAPER=true;
"""+js+""";
showForward27(document.querySelector('main'));</script></body></html>"""
    atomic(ROOT/'Paper2027.html',page+'\n<!-- Inter license\n'+(ROOT/'web/OFL.txt').read_text()+'\n-->\n')


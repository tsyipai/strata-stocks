"""Publish the ten-account view without updating A–G."""
from collections import defaultdict
from datetime import datetime,timezone
from pathlib import Path
from math import sqrt,prod,isclose,isfinite
from base64 import b64encode
import json,csv,os,tempfile
from forward27 import run as prior
from forward27.prices import sessions,last_session
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
WEB=ROOT/'web'
BG='467264f6f92cd958eb6dc95dbd4e5ea6ecb56708064d140d3d945f552165e511'
RULES={
'A':'Annual ranking by predicted outperformance, upside and downside. Only original snapshots are shown.',
'B':'12 momentum leaders. Higher initial ranks get larger weights.',
'C':'Eight equally weighted momentum leaders, held for the year.',
'D':'Quarterly review of cash yield and accruals with a fixed statement snapshot.',
'E':'Sales growth leaders. Exit when the downside model ranks a holding in the bottom 30%.',
'F':'Buy and hold the S&P 500 ETF without simulated fees.',
'G':'Buy and hold the Nasdaq-100 ETF without simulated fees.',
'H':'Rank momentum leaders with both news tone and 21-session strength where news was available.',
'I':'Keep the identical coverage and price adjustment, setting the news tone to neutral.',
'J':'Exit after a 6% monthly loss with a volatility spike. Return once the shock clears and the stock beats both its industry and SPY over 21 sessions.'}

def check(ok,msg):
    if not ok:raise ValueError(msg)

def csv_rows(path):
    with (ROOT/path).open() as f:return list(csv.DictReader(f))

def stats(net,spy,source):
    n=len(net)
    k=sum(a>b for a,b in zip(net,spy,strict=True))
    s=1.95996398454
    x=k/n
    width=s*sqrt(x*(1-x)/n+s*s/(4*n*n))/(1+s*s/n)
    mid=(x+s*s/(2*n))/(1+s*s/n)
    return dict(years=n,wins=k,lo=max(0.,mid-width),hi=min(1.,mid+width),
                cagr=prod(1+r for r in net)**(1/n)-1,source=source)

def evidence():
    s={}
    for phase,items in [(2,{'B':63,'C':56,'D':28,'E':49}),(4,{'H':163,'J':76})]:
        panel=csv_rows(f'phase{phase}/annual.csv')
        for key,num in items.items():
            r=sorted([x for x in panel if int(x['id'])==num],key=lambda x:x['year'])
            assert len(r)==15
            spy=[float(x['spy']) for x in r]
            s[key]=stats([float(x['net']) for x in r],spy,f'Phase {phase} · trial {num}')
    h=next(x for x in csv_rows('phase4/attribution.csv') if x['version']=='price' and x['period']=='2011–25')
    s['I']=stats([float(h[str(y)]) for y in range(2011,2026)],spy,'Phase 4 · matched price comparison')
    a=[float(x['closing'])/float(x['opening'])-1 for x in csv_rows('lab/results/targets/accounts.csv')
       if x['model']=='blend' and int(x['year']) in range(2021,2026)]
    assert len(a)==5
    s['A']=stats(a,spy[-5:],'Original annual model · 2021–25')
    return s

def contributions(raw,key):
    prev={}
    charges=0.
    pnl=defaultdict(float)
    monthly={}
    for r in raw['history']:
        x=r['accounts'].get(key)
        if not x:continue
        end={t:p['value'] for t,p in x['holdings'].items()}
        m=monthly.setdefault(r['date'][:7],dict(fees=0.,attribution=defaultdict(float)))
        m['through']=r['date']
        m['fees']+=x['charged']
        for t in sorted(set(prev)|set(end)|set(x['trades'])):
            gain=end.get(t,0.)-prev.get(t,0.)-x['trades'].get(t,0.)
            pnl[t]+=gain
            m['attribution'][t]+=gain
        prev=end
        charges+=x['charged']
        check(isclose(10000+sum(pnl.values())-charges,x['value'],abs_tol=.0001),'Unbalanced '+key)
    def table(net):
        return [dict(ticker=t,pnl=v) for t,v in sorted(net.items(),key=lambda a:-a[1])]
    return table(pnl),[dict(month=k,through=m['through'],fees=m['fees'],attribution=table(m['attribution']))
                       for k,m in monthly.items()]

def months(accounts,feed,due):
    if due<'2026-12-31':return []
    closes={d[:7]:d for d in sessions('2026-12-31','2027-12-31')}
    reports=[]
    for month,end in closes.items():
        if month>due[:7]:break
        previous=reports[-1]['end'] if reports else None
        date=min(end,due)
        items=[]
        for a in accounts:
            values={x['date']:x['value'] for x in a['history']}
            basis=values.get(previous) if previous else 10000
            value=values.get(date)
            net=value/basis-1 if value is not None and basis else None
            attr=next((x for x in a.get('monthly',[]) if x.get('month')==month and x.get('through')==date),{})
            leading=sorted(attr.get('attribution',[]),key=lambda x:-abs(x['pnl']))
            if attr and basis is not None and value is not None:
                check(isclose(basis+sum(x['pnl'] for x in leading)-attr['fees'],value,abs_tol=.0001),'Monthly mismatch '+a['id'])
            items.append(dict(id=a['id'],value=value,net=net,fees=attr.get('fees'),driver=leading[0] if leading else None))
        match=next((s for s in feed.get('monthly',[]) if s['month']==month),None)
        mapped={r['id']:r['net'] for r in items}
        delta=mapped['H']-mapped['I'] if None not in (mapped['H'],mapped['I']) else None
        reports.append(dict(month=month,end=date,closed=end<=due,rows=items,spread=delta,archive=match,
            jVsSpy=mapped['J']-mapped['F'] if None not in (mapped['J'],mapped['F']) else None))
    return reports

def snapshot():
    from next27 import run as more
    raw=prior.audit()
    old=prior.view(raw)
    check(old['mandate']==BG,'Frozen B–G digest')
    new=more.view(more.audit())
    feed=json.loads((ROOT/'observatory/latest.json').read_text())
    at=datetime.now(timezone.utc)
    check(datetime.fromisoformat(feed['asOf'])<=at,'Future archive time')
    ac=sorted(old['accounts']+new['accounts'],key=lambda a:a['id'])
    check([a['id'] for a in ac]==list('ABCDEFGHIJ'),'Account count')
    due=last_session(at)
    for a in ac:
        key=a['id']
        check(a['verified'] and len(a['holdings'])<=20,'Account verification')
        a['rule']=RULES[key]
        if key in 'BCDEFG':a['attribution'],a['monthly']=contributions(raw,key)
        dates=[p['date'] for p in a['history']]
        check(dates==sorted(set(dates)) and all(p['date']<=due and isfinite(p['value']) for p in a['history']),'Mark clock')
    from enrichment.desk import verified
    extra,notices=verified(feed,due)
    return dict(asOf=at.isoformat(),due=due,accounts=ac,feed=feed,history=evidence(),sources=extra,
        mandates=[old['mandate'],new['mandate']],warnings=list(dict.fromkeys(old['warnings']+new['warnings']+notices)),
        reports=months(ac,feed,due))

def render(data):
    body=json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':'))
    code=(HERE/'view.js').read_text().replace('/*SOURCES*/',(HERE/'sources.js').read_text()).replace('/*STYLE*/',(HERE/'style.css').read_text().replace(chr(10),' ')).replace('/*PAYLOAD*/',body.replace('<',r'\u003c'))
    check('</script>' not in code.lower(),'Unsafe embed')
    font=b64encode((WEB/'inter.woff2').read_bytes()).decode()
    page='''<!doctype html><html lang=en><meta charset=utf-8><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Market desk · Strata</title><style>@font-face{font-family:Inter;src:url(data:font/woff2;base64,'''+font+''')}
    body{font:14px Inter,Arial;background:#f6f8fc;color:#17263c;max-width:1300px;margin:0 auto;padding:24px 4%}
    strong{font-size:21px;letter-spacing:-.6px}</style><strong>Strata</strong><main></main>
    <script>window.DESK_COPY=true;'''+code+'''\nshowDesk(document.querySelector('main'));</script></html>'''
    prior.atomic(WEB/'desk.json',body)
    prior.atomic(WEB/'desk.js',code)
    prior.atomic(ROOT/'MarketDesk.html',page+'\n<!-- Inter license\n'+(WEB/'OFL.txt').read_text()+'\n-->\n')
    for report in data['reports']:
        if not report['closed']:continue
        folder=HERE/'reports'
        folder.mkdir(exist_ok=True)
        prior.atomic(folder/(report['month']+'.json'),json.dumps(report,indent=2,allow_nan=False))

def publish():
    data=snapshot()
    render(data)
    print(json.dumps(dict(published=data['asOf'],session=data['due'],alerts=data['warnings'],
        portfolios=len(data['accounts']),reports=[r['month'] for r in data['reports'] if r['closed']])))

if __name__=='__main__':publish()

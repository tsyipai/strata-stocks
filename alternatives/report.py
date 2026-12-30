"""Build a portable, self-contained report from the audited score tables."""
import csv,json
from .compare import HERE, OUT, put

def table(p):
    with p.open(encoding='utf-8') as f:
        return list(csv.DictReader(f))

def render():
    data=dict(scores=table(OUT/'metrics.csv'),summary=table(OUT/'results.csv'),
              checks=table(HERE/'diagnostics/availability.csv'))
    return TEMPLATE.replace('__DATA__',json.dumps(data,ensure_ascii=False,separators=(',',':')))

TEMPLATE=r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Strata · Four sources for downside risk</title>
<style>
*{box-sizing:border-box}
:root{--ink:#112c39;--muted:#4e646b;--sea:#096958;--line:#cddad9;--rust:#a4432f;--paper:#f5f6f2}
body{margin:0;color:var(--ink);background:var(--paper);font:16px/1.5 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main,header{width:min(1080px,92%);margin:auto}
header,.row,.bar,.flex{display:flex;align-items:center;justify-content:space-between;gap:16px}
header{padding:25px 0;border-bottom:1px solid var(--line)}
b#brand{font-weight:750;letter-spacing:.18em;font-size:17px;display:flex;gap:10px;align-items:center}
.eyebrow,small,.cap{font-size:11px;letter-spacing:.13em;font-weight:700;text-transform:uppercase}
.eyebrow{color:var(--sea);margin:36px 0 14px}
small,.cap,p{color:var(--muted)}
h1,h2{font-family:Georgia,serif;letter-spacing:-.032em;font-weight:400;line-height:1.09;text-wrap:balance}
h1{margin:0 0 14px;font-size:clamp(38px,5vw,62px)}
h2{margin:0;font-size:clamp(26px,3vw,34px)}
p{margin:10px 0}.intro{font-size:18px;max-width:850px}
.dials{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;background:#103644;color:white;padding:22px 28px;margin:28px 0 32px;border-radius:10px}
.dials span{color:#c4dedc;font-size:13px}
.dials strong{display:block;font:normal 32px Georgia,serif;line-height:1.26}
section{margin-bottom:24px;padding:25px 28px;background:white;border:1px solid var(--line);border-radius:10px}
.row{flex-wrap:wrap}.switch{display:flex;flex-wrap:wrap;gap:4px}
button{font:600 13px system-ui;padding:9px 14px;color:var(--muted);background:#eef3f2;border:0;cursor:pointer;border-radius:6px}
button[aria-pressed=true]{background:var(--ink);color:white}button:hover{box-shadow:inset 0 0 0 1px var(--ink)}
.grid{display:grid;grid-template-columns:210px 1fr 91px 83px;gap:12px;align-items:center;padding:14px 0;border-bottom:1px solid #e0e9e7}
.grid>:nth-child(n+3),td{text-align:right}
.plot{height:23px;background:linear-gradient(90deg,transparent 49.84%,#9aafaf 49.84%,#9aafaf 50.16%,transparent 50.16%);position:relative}
.plot i{position:absolute;top:9px;height:5px;border-radius:5px;background:currentColor;opacity:.4}
.plot em{position:absolute;top:6px;height:11px;width:11px;transform:translateX(-50%);background:currentColor;border-radius:50%;box-shadow:0 0 0 2px white}
.plot span{position:absolute;top:9px;height:5px;min-width:1px;background:currentColor}
.axis{display:flex;justify-content:space-between;align-items:center}
.pos{color:var(--sea)}.neg{color:var(--rust)}
.tip,.note{font-size:14px}.tip{min-height:22px}.note{margin:19px 0 0;background:#edf5f3;border-left:3px solid var(--sea);padding:14px 18px}
details{margin-top:16px;color:var(--muted);font-size:14px}
summary{cursor:pointer;font-weight:650;color:var(--ink)}
table{border-collapse:collapse;width:100%;margin:12px 0;font-size:14px}
td,th{white-space:nowrap;padding:10px 9px;border-bottom:1px solid var(--line)}
th{text-align:right;color:var(--muted);font-size:12px}
th:first-child,td:first-child{text-align:left;padding-left:0}
.wrap{max-width:100%;overflow:auto}
.split{display:grid;grid-template-columns:1fr 1fr;gap:20px}
.split section{margin:0 0 22px}
p strong{color:var(--ink)}a{color:var(--sea);font-weight:650}
footer{font-size:13px;color:var(--muted);padding:2px 0 36px}
@media(max-width:850px){.split{grid-template-columns:1fr;gap:0}.grid{grid-template-columns:175px 1fr 72px 68px;font-size:14px}.cap{font-size:10px}.dials{grid-template-columns:1fr 1fr;gap:17px}.split section{min-width:0}}
@media(max-width:600px){section{padding:20px 15px}.grid{grid-template-columns:1fr 68px 56px;gap:7px}.grid>:nth-child(2){grid-column:1/-1;grid-row:2}.axis{padding-top:5px}.grid>:nth-child(3){grid-column:2}.grid>:nth-child(4){grid-column:3}.dials{padding:20px 16px}.dials strong{font-size:26px}.dials span{font-size:12px}.grid b{font-size:13px}.grid .plot{height:20px}.eyebrow{margin-top:25px}header small{text-align:right;font-size:10px;max-width:135px}.intro{font-size:16px}.tip{font-size:13px}.switch button{padding:8px 9px}.note{padding:10px 12px}td,th{padding:9px 5px}}
@media print{body{background:white}section{break-inside:avoid}.switch{display:none}.dials{print-color-adjust:exact}.split{display:block}}
</style></head>
<body><header><b id="brand"><svg width="26" height="26" viewBox="0 0 26 26" fill="#0b715f" aria-hidden="true"><path d="M0 22V15L8 9V16ZM9 22V10L17 4V16ZM18 22V6L26 0V16Z"/></svg>STRATA</b><small>Research &nbsp;/&nbsp; December 2026</small></header>
<main><div class="eyebrow">Downside risk &nbsp; · &nbsp; 2021–2025 portfolio years</div>
<h1>Four new sources, no clear winner</h1>
<p class="intro">Analyst revisions produced the largest drop in forecast error. The advantage disappeared after a one-month delay. Only the ownership measure stayed positive at both timings, and its uncertainty interval still includes zero.</p>
<div class="dials"><div><strong>28,733</strong><span>Stock-months scored</span></div><div><strong>58</strong><span>Monthly decisions</span></div><div><strong>6,746</strong><span>Loss events</span></div><div><strong>0 of 5</strong><span>Tests met the criteria</span></div></div>
<section>
<div class="row"><h2>Change in forecast error</h2>
<div class="switch" aria-label="Comparison" role="group"><button data-view="reduction" aria-pressed="true">Primary</button><button data-view="delayedReduction" aria-pressed="false">Delay 1 month</button><button data-view="sharedReduction" aria-pressed="false">Shared sample</button></div></div>
<p id="caption" class="tip"></p>
<div class="grid cap"><span>Added inputs</span><div class="axis"><span>← Worse</span><span>0</span><span>Better →</span></div><span>Reduction</span><span>Coverage</span></div>
<div id="plots" aria-live="polite"></div>
<p id="legend" class="tip"></p>
<details><summary>View uncertainty ranges and exact scores</summary>
<div class="wrap"><table><thead><tr><th>Primary model</th><th>Brier loss</th><th>95% interval</th><th>99% interval</th><th>Better years</th></tr></thead><tbody id="ci"></tbody></table></div>
<p>Baseline Brier loss was 0.177666. The score averages the squared difference between forecast probability and the observed outcome. The percentage reduction divides the improvement by baseline loss. The chart uses a fixed scale from −0.4% to +0.4%.</p>
<p>20,000 paired samples draw blocks of six consecutive months with wraparound. Each block keeps all stocks together. The decision rule required the 99% interval to stay above zero, improvement in three or more years and a positive delayed result. Only the primary tests contribute to the decision.</p>
</details>
</section>
<section>
<h2>What changed each year?</h2>
<p class="tip">Relative reduction in Brier loss. A positive number means a more accurate downside probability. These figures measure forecast quality, not investment returns.</p>
<div class="wrap"><table><thead><tr><th>Inputs</th><th>2021</th><th>2022</th><th>2023</th><th>2024</th><th>2025*</th></tr></thead><tbody id="years"></tbody></table></div>
<p class="tip">* Each portfolio year starts with the previous December’s signal. The 2025 column has ten decisions through September with both outcomes available by year end.</p>
</section>
<div class="split">
<section><h2>How often did losses occur?</h2>
<p class="tip">A loss event means a stock fell at least 7% at one month or 12% at three months, measured from the next execution close.</p>
<div class="wrap"><table><thead><tr><th>Year</th><th>Baseline forecast</th><th>Actual rate</th></tr></thead><tbody id="cal"></tbody></table></div>
<p class="note">The baseline underestimated risk most in 2022. It predicted 17.2% on average and 36.4% of cases met the loss threshold. Testing how the model adjusts to broad market stress is a priority.</p>
</section>
<section><h2>What the data cover</h2>
<p class="tip"><a href="https://huggingface.co/datasets/siddharthmb/stocks-earnings-eps_estimate">Analyst revisions</a> compare consensus EPS estimates for the same quarter about a month apart. The first usable pairs arrived in late 2017.</p>
<p class="tip"><a href="https://api.nasdaq.com/api/calendar/earnings?date=2025-07-31">Earnings surprises</a> require a matching pre-report forecast and a same-day SEC filing. The sample favors busy reporting dates.</p>
<p class="tip"><a href="https://www.sec.gov/data-research/sec-markets-data/form-13f-data-sets">Ownership</a> compares the long positions disclosed by FMR, Dodge &amp; Cox and PRIMECAP with Vanguard’s. Those four managers represent only part of institutional ownership.</p>
<p class="tip"><a href="https://www.cboe.com/us/options/market_statistics/historical_data/">Options activity</a> measures contract volume and changes on one Cboe exchange. The reports do not separate bullish and bearish trades.</p>
<p class="tip"><strong>Historical limits</strong> &nbsp; Archives retrieved in 2026 can include revisions. Only 25.2% of scored cases had all nine inputs present.</p></section>
</div>
<section><h2>What could explain the results?</h2>
<p>In a follow-up test, the model learned whether each field was available. With those flags in place, adding the actual revision values increased error by 0.084%. Availability can reveal the era or the type of company, especially when an archive begins midway through training.</p>
<details><summary>View the missing-data check</summary>
<div class="wrap"><table><thead><tr><th>Inputs</th><th>Flags vs baseline</th><th>Flags and values vs baseline</th><th>Values vs flags alone</th></tr></thead><tbody id="diagnostics"></tbody></table></div>
<p>The comparison uses the same annual fitting rules. All columns show relative error reduction. These exploratory checks were added after the primary test. A broader earnings sample using calendar estimates without separate dated confirmation covered 11,961 cases. Its model increased error by 0.006% across the full sample.</p></details>
<details><summary>Training and data controls</summary>
<p>An annual logistic regression used the last 108 eligible monthly cohorts, ending before each decision. Both outcome horizons had to be known. The baseline reproduced the archived m26 forecasts. Each additional model used the same features as that baseline plus one source or all four. Missing inputs used medians from that training window. The extra-delay check shifts the added fields one monthly decision within an uninterrupted security history.</p>
<p>The same evaluation period has been used in previous studies. Overlapping outcomes, retrospective history and the limited number of independent months warrant a fresh forward test. No trading rules or paper accounts were changed.</p></details>
</section>
<footer>Strata Research &nbsp; / &nbsp; Historical simulation &nbsp; / &nbsp; All ten 2027 paper portfolios remain frozen.</footer>
</main>
<script>
const {scores,summary,checks}=__DATA__;
const label={revisions:'Analyst revisions',surprise:'Earnings surprises',ownership:'Ownership',options:'Options activity',combined:'All four sources'};
const byId=id=>document.getElementById(id);
const rate=(x,n=1)=>(Number(x)*100).toFixed(n)+'%';
const pct=x=>(+x>0?'+':+x<0?'−':'')+rate(Math.abs(x),3);
const shade=x=>+x>0?'pos':'neg';
const cell=x=>'<td class="'+shade(x)+'">'+pct(x)+'</td>';
const row=(k,x)=>'<tr><td>'+k+'</td>'+x+'</tr>';
const loc=x=>50+Number(x)*12500;
const base=scores.filter(d=>d.mode==='primary'&&d.group==='reference');
function show(mode){
 const main=mode==='reduction', common=mode==='sharedReduction';
 document.querySelectorAll('button').forEach(el=>el.setAttribute('aria-pressed',String(el.dataset.view===mode)));
 byId('caption').textContent=main?'Dots show relative error reduction. Lines show the 99% uncertainty interval for each comparison.':common?'Only the 7,239 cases with all four sources observed are scored here. Training stays unchanged.':'The model uses each new input one decision later. The original features retain their timing.';
 byId('plots').innerHTML=summary.map(d=>{
   const v=Number(d[mode]),k=d.group,m=scores.find(r=>r.period==='pooled'&&r.group===k&&r.mode===(main||common?'primary':'delay'));
   const interval=main?'<i style="left:'+loc(d.low99)+'%;width:'+(loc(d.high99)-loc(d.low99))+'%"></i>':'<span style="left:'+Math.min(50,loc(v))+'%;width:'+Math.abs(loc(v)-50)+'%"></span>';
   const cov=common?Number(m.shared)/Number(m.rows):m.coverage;
   return '<div class="grid"><b>'+label[k]+'</b><div class="plot '+shade(v)+'" aria-hidden="true">'+interval+'<em style="left:'+loc(v)+'%"></em></div><b class="'+shade(v)+'">'+pct(v)+'</b><span>'+rate(cov)+'</span></div>'
 }).join('');
 byId('legend').textContent=common?'Coverage is the share of the original test cases retained in the shared sample.':'Coverage is the share of 28,733 cases with every input in that row available. The model uses training medians for missing values.';
}
document.querySelectorAll('button').forEach(el=>el.addEventListener('click',()=>show(el.dataset.view)));
show('reduction');
byId('ci').innerHTML=summary.map(d=>row(label[d.group],'<td>'+Number(d.brier).toFixed(6)+'</td><td>'+pct(d.low95)+' to '+pct(d.high95)+'</td><td>'+pct(d.low99)+' to '+pct(d.high99)+'</td><td>'+d.improvedYears+' / 5</td>')).join('');
byId('years').innerHTML=summary.map(d=>row(label[d.group],scores.filter(r=>r.mode==='primary'&&r.period!=='pooled'&&r.group===d.group).map(r=>cell(r.reduction)).join(''))).join('');
byId('cal').innerHTML=base.slice(1).concat(base.slice(0,1)).map(d=>row(d.period==='pooled'?'All years':d.period,'<td>'+rate(d.forecast)+'</td><td>'+rate(d.observed)+'</td>')).join('');
byId('diagnostics').innerHTML=checks.filter(r=>r.period==='pooled').map(r=>row(label[r.group],cell(r.coverageOnly)+cell(r.coverageAndValues)+cell(r.incrementalReduction))).join('');
</script>
</body></html>"""

if __name__=='__main__':
    put(HERE/'Results.html',render().encode())

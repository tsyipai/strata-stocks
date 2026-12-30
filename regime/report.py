"""Package the verified monthly aggregates into a self-contained HTML report."""
import json
import pandas as pd
from observatory.run import put
from .run import OUT,HERE

def render():
    data={}
    for k in ['metrics','months','results','detector']:
        df=pd.read_csv(OUT/(k+'.csv'))
        data[k]=json.loads(df.to_json(orient='records',double_precision=10))
    return PAGE.replace('__VERIFIED_DATA__',json.dumps(data,separators=(',',':')))

PAGE=r"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Strata Research · Forecasting losses in stressed markets</title>
<style>
:root{--ink:#122e3a;--quiet:#506670;--green:#007563;--rust:#a6412b;--line:#d6e1df;--fog:#f5f7f4;--mint:#e4f3ed}
*{box-sizing:border-box}body{background:var(--fog);color:var(--ink);margin:0;font:16px/1.55 system-ui,sans-serif;font-variant-numeric:tabular-nums}
header,main{margin:auto;width:min(1110px,93%)}header,.flex,.legend,.nav,.controls{display:flex;justify-content:space-between;align-items:center;gap:14px;flex-wrap:wrap}
header{border-bottom:1px solid var(--line);padding:22px 0}.brand{letter-spacing:.2em;font-size:17px;font-weight:750;display:flex;align-items:center;gap:10px}
.eyebrow,header small,label,th,.tag{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.12em;color:var(--quiet)}
.eyebrow{margin:30px 0 14px;color:var(--green)}h1,h2,h3{margin:0;font:400 34px/1.14 Georgia,serif;letter-spacing:-.028em;text-wrap:balance}
h1{font-size:clamp(36px,4.6vw,58px);max-width:1050px}p{margin:12px 0;color:var(--quiet)}.lead{font-size:18px;max-width:970px}p b{color:var(--ink)}
section{background:white;border:1px solid var(--line);border-radius:12px;padding:26px 30px;margin:20px 0}
.banner{display:grid;grid-template-columns:repeat(3,1fr);padding:22px 0;background:#123645;color:white;border-radius:10px;margin:26px 0 20px}
.banner>div{padding:0 28px;border-left:1px solid #44636a}.banner>div:first-child{border:0}.banner b{font:35px/1.3 Georgia,serif;display:block}.banner span{color:#cfe1df;font-size:14px}
.banner div:nth-child(2) b{color:#90e3c8}.banner div:nth-child(3) b{color:#ffbfaa}
.controls{gap:8px}select{background:white;border:1px solid #b4c8c7;border-radius:6px;color:var(--ink);font:600 14px system-ui;padding:8px;cursor:pointer;max-width:100%}label{display:block;font-size:10px;margin-bottom:3px}
.legend{justify-content:flex-start;gap:19px;margin:14px 0 4px;font-size:13px}.legend span{display:flex;align-items:center;gap:7px}.swatch{display:inline-block;width:15px;height:11px;background:#c5d7dc;border-radius:2px}.warn{background:#f6e7d5;border:1px solid #eccaa8}.ref,.new{height:0;width:21px;border-top:2px dashed var(--ink)}.new{border-top:3px solid var(--green)}
#plot svg{display:block;overflow:visible;width:100%}.zone{cursor:pointer;fill:transparent}.zone:hover,.zone:focus{fill:#0a4b5120;outline:none}
#inspect{display:grid;grid-template-columns:1.45fr repeat(3,1fr);gap:12px;background:var(--fog);padding:14px 18px;border-radius:7px}
#inspect b{font-size:19px;display:block;font-weight:650}#inspect span{font-size:12px;color:var(--quiet);display:block}
.note{font-size:14px}.small{font-size:13px}.green,.good{color:var(--green)}.bad{color:var(--rust)}.tag{color:var(--green);font-size:10px}
.callout{padding:14px 18px;background:var(--mint);border-left:3px solid var(--green);margin:14px 0 0;font-size:14px}
table{border-collapse:collapse;width:100%;margin:12px 0 0;font-size:14px}td,th{border-bottom:1px solid var(--line);text-align:right;padding:12px 8px;white-space:nowrap}th{font-size:10px;letter-spacing:.06em}
th:first-child,td:first-child{text-align:left;padding-left:0}td:first-child{font-weight:600}.wrap{overflow:auto;max-width:100%}
.two{display:grid;grid-template-columns:1fr 1fr;gap:20px}.two section{margin:0;min-width:0}h3{font-size:27px}
details{font-size:14px;color:var(--quiet);margin-top:17px}summary{color:var(--ink);cursor:pointer;font-weight:650}
footer{padding:0 0 28px;color:var(--quiet);font-size:13px}
@media(max-width:825px){.two{grid-template-columns:1fr}.banner>div{padding:0 16px}.banner b{font-size:29px}.banner span{font-size:13px}.legend{gap:12px}section{padding:22px 18px}#inspect b{font-size:16px}}
@media(max-width:590px){header small{font-size:9px;max-width:125px;text-align:right}.lead{font-size:16px}.banner{padding:16px 0}.banner b{font-size:clamp(19px,5.9vw,27px)}.banner span{display:block;font-size:11px;line-height:1.35}.banner>div{padding:0 10px}section{padding:18px 13px}h2{font-size:28px}.legend{font-size:11px;gap:7px 12px}#inspect{grid-template-columns:1fr 1fr;gap:6px 14px;padding:12px}#inspect b{font-size:16px}select{font-size:13px;max-width:100%}.controls{justify-content:flex-start;gap:8px}.controls>div{max-width:100%}td,th{padding:10px 6px}table{font-size:13px}}
@media print{section,.banner{break-inside:avoid;print-color-adjust:exact}.two{display:block}.controls{display:none}}
</style></head>
<body>
<header><div class="brand"><svg width="25" height="25" viewBox="0 0 26 26" fill="#007563" aria-hidden="true"><path d="M0 22V15L8 9V16ZM9 22V10L17 4V16ZM18 22V6L26 0V16Z"/></svg>STRATA</div><small>Research &nbsp; / &nbsp; December 2026</small></header>
<main>
<div class="eyebrow">Market stress &nbsp; · &nbsp; Downside risk</div>
<h1>Calibration helped in 2022. The gains faded outside it.</h1>
<p class="lead">Monthly recalibration brought average forecasts closer to the observed loss rate. It still underestimated 2022 risk and overstated risk in the other four years. None of the four methods passed the reliability checks.</p>
<div class="banner" aria-label="Relative reduction in Brier error from monthly recalibration">
<div><b>+0.22%</b><span>Less error across 2021–25</span></div>
<div><b>+3.34%</b><span>Less error in 2022</span></div>
<div><b>−1.14%</b><span>More error outside 2022</span></div></div>
<section>
<div class="flex"><h2>Risk by decision month</h2>
<div class="controls"><div><label for="year">Portfolio year</label><select id="year"></select></div>
<div><label for="model">Compare with baseline</label><select id="model"></select></div></div></div>
<p class="note" id="summary"></p>
<div class="legend"><span><i class="swatch"></i>Actual loss rate</span><span><i class="ref"></i>Baseline</span><span><i class="new"></i><span id="label"></span></span><span><i class="swatch warn"></i>Stress flag</span></div>
<div id="plot"></div><div id="inspect" aria-live="polite"></div>
<p class="small">Select a month to inspect its forecast. The bars show the share of stocks that later fell at least 7% at one month or 12% at three months from the next execution close. Shading uses only SPY data available before the decision.</p>
<details><summary>Read the monthly figures</summary><div class="wrap"><table><thead><tr><th>Signal</th><th>Stress</th><th>Stocks</th><th>Baseline</th><th>Model</th><th>Actual</th><th>SPY 1m</th><th>SPY 3m</th></tr></thead><tbody id="months"></tbody></table></div></details>
</section>
<section>
<div class="flex"><h2>Model comparison</h2><div><label for="period">Evaluation sample</label><select id="period"></select></div></div>
<p class="note" id="sample"></p>
<div class="wrap"><table><thead><tr><th>Method</th><th>Error reduction</th><th>Forecast</th><th>Brier loss</th><th>Calibration error</th><th>Events caught</th></tr></thead><tbody id="scores"></tbody></table></div>
<p class="small">Positive reductions indicate better probability forecasts. Lower Brier loss and lower calibration error are better. Events caught counts actual loss events among the highest-risk 20% of stocks each month. A monotone calibration preserves stock rankings.</p>
<details><summary>Uncertainty and update frequency</summary>
<div class="wrap"><table><thead><tr><th>2021–25</th><th>Improved years</th><th>Adjusted interval</th><th>Annual refresh</th></tr></thead><tbody id="ci"></tbody></table></div>
<p>Every adjusted interval crosses zero. The 98.75% intervals use 20,000 resamples of six consecutive months, wrapping around at the end of the sample. Each resample uses the same months for all models. This accounts for four comparisons. Annual refresh holds the calibration coefficients fixed at each December fit. The regime-only model already fits annually.</p></details>
</section>
<div class="two">
<section><h3>Did warnings precede a decline?</h3>
<p class="note">A major decline means SPY lost at least 5% at one month or 10% at three months. These returns were used only to grade warnings. The detector flagged 17 of the 58 decisions.</p>
<div class="wrap"><table><thead><tr><th>Portfolio years</th><th>Hits</th><th>Misses</th><th>False alerts</th></tr></thead><tbody id="warnings"></tbody></table></div>
<p class="callout">Five of the six major declines in the main sample occurred in the 2022 portfolio year. There is little independent evidence about the next downturn.</p></section>
<section><h3>Why the stress model stumbled</h3>
<p class="note">Of the 108 months used to train the 2022 model, just 11 carried stress flags. Their subsequent stock loss rate averaged 10.6%, compared with 17.8% for the other 97 months. The model learned to lower risk during stress.</p>
<p class="note">For the same stocks in 2022’s ten flagged months, toggling the flag on reduced the regime model’s average risk estimate from 18.2% to 11.0%. The actual loss rate was 32.9%. This check isolates how the fitted model reacted to the flag.</p>
<p class="callout">Keep the baseline. Test calibration on new data before using it to change position sizes or sell decisions.</p>
</section></div>
<section><h2>How the study works</h2>
<p class="note">The primary test covers 28,733 scored stock-months over 58 decisions. Portfolio years begin with the previous December’s signal. The 2025 sample ends in September because the next two decisions lacked complete outcomes by year end. Earlier years provide a separate historical comparison.</p>
<details><summary>Signals and training safeguards</summary>
<p>Stress means the preceding SPY close was below its 200-session average, at least 10% below its 252-session high, or its 21-session annualized volatility reached 25%. Historical adjusted prices can include corrections.</p>
<p>The annual logistic classifier reproduces the archived m26 probabilities. The regime model adds the stress flag and an interaction with stock beta. Monthly calibration uses up to 60 earlier months of walk-forward predictions whose one- and three-month outcomes were already known. It learns a slope and intercept for log odds, with shrinkage toward the original probabilities. The combined model recalibrates the regime classifier. Conditional calibration allows the baseline adjustment to vary with stress and volatility.</p>
<p>Calibration error averages the absolute difference between predicted and observed event rates across ten probability bands, weighted by sample size. Brier loss averages the squared difference between each forecast and its binary outcome. Reductions are relative to the baseline in the selected sample. This is forecast verification without a return simulation.</p>
</details>
<p class="note">The 2022 error prompted this investigation, so the comparison is exploratory. The four methods were fixed before fitting. No new method passed the requirements for consistency across years, improvement with and without 2022, stress performance and statistical uncertainty.</p>
</section>
<footer>Strata Research &nbsp; / &nbsp; Historical simulation &nbsp; / &nbsp; All ten 2027 portfolios remain frozen.</footer></main>
<script>
const {metrics,results,months,detector}=__VERIFIED_DATA__;
const names={control:'Baseline',calibration:'Monthly calibration',regime:'Regime only',both:'Regime + calibration',conditional:'Conditional calibration'};
const periods={main:'2021–25',outside2022:'2021–25 excluding 2022',stress:'Flagged months',normal:'Unflagged months',declines:'Before major declines',calendar2022:'Calendar 2022 signals',earlier:'2016–20',earlierDeclines:'2016–20 before declines'};
const $=s=>document.getElementById(s), num=n=>n.toLocaleString('en-US');
const pct=(v,n=1)=>(100*v).toFixed(n)+'%', change=v=>(v>0?'+':'')+pct(v,2);
const row=(cells)=>'<tr>'+cells.map(v=>'<td>'+v+'</td>').join('')+'</tr>';
function option(el,value,name){$(el).append(new Option(name,value))}
for(let i=2025;i>=2016;i--)option('year',i,i);
for(const [k,n] of Object.entries(names))if(k!=='control')option('model',k,n);
for(const [k,n] of Object.entries(periods))option('period',k,n);
for(let i=2025;i>=2016;i--)option('period',i,'Portfolio '+i);
$('year').value=2022;
const metric=(sample,model)=>metrics.find(r=>r.sample===sample&&r.model===model);
const month=d=>['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][Number(d.date.slice(5,7))-1];
function scores(){
 let sample=$('period').value,base=metric(sample,'control');
 $('sample').textContent=num(base.rows)+' stock-months, '+base.months+' decisions and '+num(base.events)+' loss events. The observed loss rate was '+pct(base.observed,2)+'.';
 $('scores').innerHTML=Object.entries(names).map(([k,n])=>{
   const x=metric(sample,k);
   return row([n,k==='control'?'—':'<b class="'+(x.reduction>0?'good':'bad')+'">'+change(x.reduction)+'</b>',pct(x.forecast,2),x.brier.toFixed(5),pct(x.ece,2),num(x.caught)]);
 }).join('');
}
$('ci').innerHTML=results.map(v=>row([names[v.model],v.improvedYears+' / 5',change(v.lowAdjusted)+' to '+change(v.highAdjusted),change(v.annualRefresh)])).join('');
$('warnings').innerHTML=detector.map(d=>row([d.sample==='2022'?'2022':d.sample==='outside2022'?'Other four years':periods[d.sample],d.hits,d.misses,d.falseAlerts])).join('');
let focusMonth=-1;
function chart(){
 const year=$('year').value,k=$('model').value,all=months.filter(v=>v.year===Number(year)),el=$('plot');
 const w=el.clientWidth,h=w<550?220:272,left=w<550?29:42,bottom=h-26,step=(w-left-4)/all.length;
 const x=i=>left+(i+.5)*step,y=v=>bottom-v*(bottom-10),font=w<550?10:12;
 const primary=metric(year,k);
 $('label').textContent=names[k];
 $('summary').textContent='For portfolio '+year+', '+names[k].toLowerCase()+' predicted '+pct(primary.forecast)+' average risk. The baseline predicted '+pct(metric(year,'control').forecast)+', and '+pct(primary.observed)+' of stocks met the loss threshold across these decisions.';
 if(focusMonth<0||focusMonth>=all.length)focusMonth=all.findIndex(d=>d.observed===Math.max(...all.map(r=>r.observed)));
 let s='<svg role="group" aria-label="Monthly probability forecasts and loss rates" viewBox="0 0 '+w+' '+h+'">';
 all.forEach((d,i)=>{if(d.stress)s+='<rect x="'+(left+step*i)+'" y="10" width="'+step+'" height="'+(bottom-10)+'" fill="#faf0e3"/>'});
 for(let q=0;q<=100;q+=20){
    const pos=y(q/100);
    s+='<path d="M'+left+' '+pos+'H'+(w-4)+'" stroke="#dce3e2"/><text x="'+(left-4)+'" y="'+(pos+4)+'" fill="#506670" text-anchor="end" font-size="'+font+'">'+q+'%</text>';
 }
 all.forEach((d,i)=>{
    s+='<rect x="'+(x(i)-step*.28)+'" y="'+y(d.observed)+'" width="'+step*.56+'" height="'+(bottom-y(d.observed))+'" rx="2" fill="#c5d7dc"/>';
    s+='<text x="'+x(i)+'" y="'+(bottom+17)+'" text-anchor="middle" fill="#506670" font-size="'+font+'">'+(step<24?month(d).slice(0,1):month(d))+'</text>';
 });
 for(const series of ['control',k]){
   const pts=all.map((d,i)=>x(i)+','+y(d[series])).join(' ');
   s+='<polyline fill="none" stroke-linejoin="round" points="'+pts+'" '+(series===k?'stroke="#007563" stroke-width="3"':'stroke="#122e3a" stroke-dasharray="5 4" stroke-width="2"')+'/>';
   if(series===k)all.forEach((d,i)=>{s+='<circle fill="#007563" stroke="white" cx="'+x(i)+'" cy="'+y(d[k])+'" r="3.6"/>'});
 }
 s+='<rect id="marker" y="10" height="'+(bottom-10)+'" width="'+step+'" fill="#0075630c" stroke="#007563" rx="3"/>';
 all.forEach((d,i)=>{s+='<rect class="zone" role="button" tabindex="0" aria-label="Inspect '+d.date+'" x="'+(left+step*i)+'" y="10" height="'+(bottom-10)+'" width="'+step+'"/>'});
 el.innerHTML=s+'</svg>';
 function inspect(i){
   focusMonth=i;
   const d=all[i],cell=(t,v)=>'<div><span>'+t+'</span><b>'+v+'</b></div>';
   $('marker').setAttribute('x',left+i*step);
   $('inspect').innerHTML=cell(d.stress?'Stress flagged':'No warning',d.date)+cell('Baseline',pct(d.control))+cell(names[k],pct(d[k]))+cell('Actual loss rate',pct(d.observed));
 }
 el.querySelectorAll('.zone').forEach((n,i)=>{
   for(const event of ['focus','click','mouseenter'])n.addEventListener(event,()=>inspect(i));
   n.addEventListener('keydown',e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();inspect(i)}});
 });
 inspect(focusMonth);
 $('months').innerHTML=all.map(d=>row([d.date,d.stress?'Yes':'No',d.rows,pct(d.control),pct(d[k]),pct(d.observed),pct(d.spy1),pct(d.spy3)])).join('');
}
$('year').onchange=()=>{focusMonth=-1; chart()};
$('model').onchange=chart;
$('period').onchange=scores;
window.addEventListener('resize',chart);
scores();chart();
</script></body></html>"""

if __name__=='__main__':
    put(HERE/'Results.html',render().encode())

'use strict';
// Generated from the validated registry only. No network, third-party assets or paper data.
function readBatch(io,run){
  const n=run.completed;
  if(![10,20,30,40,50].includes(n))throw Error('Incomplete review boundary');
  const rows=[],reviews=[];
  for(let i=1;i<=n;i++){
    const r=io.get('trial-'+String(i).padStart(2,'0'));
    if(r?.trial.id!==i||r.output.folds.length!==5)throw Error('Missing verified decision');
    const {nav,...output}=r.output;
    const family=run.report?.[i-1];
    if(n===50&&family?.id!==i)throw Error('Uncorrected final family');
    const twin=run.matches.find(t=>t.id===i);
    rows.push({trial:r.trial,summary:r.summary,output,conclusion:r.conclusion,
        matched:twin?.matched??null,holm:family?.holm??null,controlHolm:family?.controlHolm??null});
    if(i%10===0){
      const note=io.get('review-'+i);
      if(!note?.next||!note.finding||!note.failures)throw Error('Incomplete research journal');
      reviews.push({...note,end:i});
    }
  }
  return {rows,reviews,distinct:run.distinctPaths};
}
function page(d,doc){
  const el=k=>doc.getElementById(k);
  const num=n=>Number(n).toLocaleString('en-US',{maximumFractionDigits:2});
  const dollar=n=>'$'+num(n);
  const pct=x=>(x>0?'+':'')+(x*100).toFixed(2)+'%';
  const rate=x=>(x*100).toFixed(2)+'%';
  const pp=x=>(x>0?'+':'')+(x*100).toFixed(2)+' pp';
  const esc=x=>String(x).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const label=t=>esc(t.replaceAll('_',' '));
  const annual=(folds,k)=>folds.reduce((s,f)=>s*(1+f[k]),1)-1;
  const signed=(x,fmt=pct)=>'<span class="'+(x>0?'gain':x<0?'loss':'')+'">'+fmt(x)+'</span>';
  const table=(titles,body)=>'<div class="scroll"><table><thead><tr>'+titles.map(x=>'<th>'+x+'</th>').join('')+
    '</tr></thead><tbody>'+body.map(row=>'<tr>'+row.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
  const summary=(label,value)=>'<div><small>'+label+'</small><b>'+value+'</b></div>';
  const references={spy:'SPY',qqq:'QQQ',legacy:'Earlier ensemble',simple:'Momentum',control:'Declared control'};
  const rows=d.rows;
  el('count').textContent=rows.length+' / 50 trials · '+d.distinct+' distinct portfolios over five years';
  el('trial').innerHTML=rows.map(r=>'<option value="'+r.trial.id+'">'+r.trial.id+' · '+label(r.trial.spec.rule)+'</option>').join('');
  el('journal').innerHTML=d.reviews.map(n=>'<details><summary>Trials '+(n.end-9)+'–'+n.end+'</summary><p>'+
      esc(n.finding)+'</p><p>'+esc(n.failures)+'</p><p>'+esc(n.next)+'</p></details>').join('');
  function draw(){
    const current=Math.max(1,Number(el('trial').value)||1);
    const r=rows[current-1],t=r.trial,a=r.output,f=a.folds;
    const ref=el('ref').value,k=el('cost').value;
    const selected=Number(el('year').value);
    const refName=ref==='control'?label(t.control):references[ref];
    const base=annual(f,k),other=annual(f,ref);
    el('headline').textContent=t.hypothesis;
    el('metrics').innerHTML=summary('Trial return',signed(base))+summary(refName,pct(other))+
      summary('Difference',signed(base-other,pp))+summary('Ending value',dollar(10000*(1+base)));
    el('note').textContent=(r.matched===null?'':'Identical decisions to '+r.matched+'. ')+
      'Annual returns include '+(k==='net'?'10':'50')+' bps per dollar traded. Comparison costs stay fixed.';
    const gap=f.map(y=>y[k]-y[ref]),max=Math.max(.01,...gap.map(Math.abs));
    el('bars').innerHTML=table(['Year','Trial',refName,'Annual gap','Difference'],f.map((v,i)=>{
      const x=gap[i],w=Math.abs(x)*48/max;
      return [v.year,pct(v[k]),pct(v[ref]),'<div class="track"><i class="'+(x>=0?'up':'down')+
        '" style="width:'+w+'%;left:'+(x<0?50-w:50)+'%"></i></div>',signed(x,pp)];
    }));
    const y=f.find(q=>q.year===selected)||f.at(-1);
    el('timing').textContent='Signal '+y.signal+' · Entry '+y.entry+' · '+
      (y.training==='rule'?'Rule based, no fit':'Training available through '+y.known+' · '+num(y.fit.n)+' samples')+
      ' · '+rate(y.exposure)+' unresolved weight';
    el('picks').innerHTML=table(['Holding','Industry','Weight','Gross return','Valuation'],
      y.picks.map(p=>[esc(p.ticker),esc(p.sector),rate(p.weight),signed(p.gross),esc(p.status)+(p.unresolved?' · unresolved':'')]));
    el('risk').innerHTML=table(['Measure','Value'],[
      ['Max drawdown',pct(a.drawdown)],['Annual volatility',rate(a.volatility)],['Sharpe, zero cash rate',a.sharpe.toFixed(2)],
      ['Total trading fees',dollar(f.reduce((s,v)=>s+v.fees,0))],['Avg. annual volume / opening value',rate(f.reduce((s,y)=>s+y.turnover,0)/f.length)],
      ['Years beating SPY out of 5',r.summary.wins],['Unresolved positions',r.summary.missing],
      ['Random paths with unresolved marks',num(a.sensitivity.affected)+' / '+num(a.randomN)],
      ['Random return · 5th / 50th / 95th',a.randomQuantiles.map(pct).join(' / ')],
      ['Random paths equaling or beating trial',rate(a.randomAtLeast/a.randomN)],
      ['Unresolved marks at 0% / 150%',pct(a.sensitivity.downside)+' / '+pct(a.sensitivity.upside)],
      ['Paired p vs. SPY / named control',r.summary.p.toFixed(4)+' / '+r.summary.controlP.toFixed(4)],
      ['Holm adjusted · SPY / control',r.holm===null?'Pending 50 trials':r.holm.toFixed(3)+' / '+r.controlHolm.toFixed(3)]
    ]);
    el('conclusion').textContent=r.conclusion;
    el('all').innerHTML=table(['Trial','Return','Difference','Drawdown¹','Missing'],rows.map(q=>{
      const net=annual(q.output.folds,k),bench=annual(q.output.folds,ref);
      return ['<button type="button" data-open="'+q.trial.id+'" aria-pressed="'+(current===q.trial.id)+'">'+q.trial.id+' · '+label(q.trial.spec.rule)+'</button>',
        signed(net),signed(net-bench,pp),pct(q.output.drawdown),q.summary.missing];
    }));
  }
  for(const id of ['trial','ref','year','cost'])el(id).onchange=draw;
  el('all').onclick=e=>{
    const target=e.target.closest('[data-open]');if(!target)return;
    el('trial').value=target.dataset.open;
    draw();el('trial').focus();el('trial').scrollIntoView({block:'center'});
  };
  draw();
}

function html(data){
  const body=JSON.stringify(data).replaceAll('<','\\u003c');
  return `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Research campaign · Strata</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f5f7fc;color:#16233c;font:14px/1.55 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main,header>div{width:min(1160px,94%);margin:auto}
header{background:white;border-bottom:1px solid #dae1ee}header>div,.flex{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:14px}
header>div{padding:18px 0}header b{color:#2858dc;font-size:20px}main{padding:22px 0 45px}
h1,h2,p{margin:0}h1{font-size:clamp(22px,3.5vw,32px);letter-spacing:-.04em;max-width:42ch;line-height:1.25;margin-top:20px}
h2{font-size:17px;letter-spacing:-.02em}p{margin-top:9px;color:#4e607c}small,label{font-size:12.5px;color:#536580}
label{display:flex;gap:5px;flex:1;flex-direction:column;min-width:min(195px,100%)}label:first-child{flex:1.6}
button,select{font:inherit;border:1px solid #dce3f0;background:white;border-radius:8px;color:#1346bd;padding:10px;max-width:100%;text-align:left}
button,select,summary{cursor:pointer}button:hover,button[aria-pressed=true]{border-color:#3168f5;background:#edf3ff}
.card{border:1px solid #e0e5ef;border-radius:15px;background:white;padding:clamp(14px,2.3vw,24px);min-width:0;margin-top:16px}
.grid{display:grid;grid-template-columns:1.15fr 1fr;gap:16px}.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-top:24px}
.stats b{font-size:clamp(18px,2.3vw,27px);display:block;letter-spacing:-.04em}
.scroll{overflow-x:auto;margin-top:12px}table{width:100%;border-collapse:collapse;font-size:13px}
th,td{padding:10px 9px;text-align:right;white-space:nowrap;border-bottom:1px solid #edf0f5}
td:first-child,th:first-child{text-align:left;padding-left:0}th{font-weight:550;color:#526581}tr:last-child td{border:0}
.gain{color:#007c60}.loss{color:#bd3e52}.track{min-width:120px;height:18px;position:relative;background:linear-gradient(90deg,transparent 49.5%,#adbad1 49.5%,#adbad1 50.5%,transparent 50.5%)}
.track i{position:absolute;top:3px;height:12px;border-radius:3px;background:#0ca681}.track .down{background:#df5d70}
details{padding-block:15px;border-bottom:1px solid #edf0f5}summary{font-weight:600;color:#1747bf}#year{font-size:14px}
#risk td{white-space:normal}#risk td:last-child{font-weight:550}
@media(max-width:980px){.grid{display:block}.stats{grid-template-columns:repeat(2,1fr)}}
@media(max-width:480px){body{font-size:13px}th,td{font-size:12px}select{font-size:16px}.stats{gap:10px}main{padding-top:16px}}
</style></head><body>
<header><div><b>Strata</b><strong id="count"></strong></div></header><main>
<div class="flex"><label>Research trial<select id="trial"></select></label>
<label>Compare with<select id="ref"><option value="spy">SPY</option><option value="qqq">QQQ</option><option value="legacy">Earlier ensemble</option><option value="simple">Momentum</option><option value="control">Declared control</option></select></label>
<label>Trading costs for trial<select id="cost"><option value="net">10 bps · Base</option><option value="stress">50 bps · Stress</option></select></label></div>
<section class="card" aria-live="polite"><small>EXPLORATORY RESEARCH · 2021–2025</small>
<h1 id="headline"></h1><div class="stats" id="metrics"></div><p id="note"></p><div id="bars"></div></section>
<div class="grid"><section class="card"><div class="flex"><h2>Selections and training</h2>
<select id="year" aria-label="Holdings year"><option>2021</option><option>2022</option><option>2023</option><option>2024</option><option selected>2025</option></select></div>
<p id="timing"></p><div id="picks"></div><p>Returns for individual positions exclude fees. Cash proceeds remain idle. Unresolved marks can distort both returns and risk.</p></section>
<section class="card"><h2>Risk and evidence · 10 bps</h2><div id="risk"></div><p id="conclusion"></p></section></div>
<section class="card"><h2>All trials in registration order</h2><div id="all"></div><p>¹ Drawdowns use daily values at 10 bps. The comparison uses the selected benchmark and trial cost. All portfolios start at $10,000.</p></section>
<section class="card"><h2>Research reviews</h2><div id="journal"></div><p>Each sign test uses five paired market years. Even five wins yield a minimum one-sided p-value of 0.03125 under sign symmetry. No test can pass a 5% Holm threshold across 50 comparisons. These results are exploratory.</p></section>
</main><script>(${page.toString()})(${body},document);</script></body></html>`;
}
module.exports={readBatch,page,html};

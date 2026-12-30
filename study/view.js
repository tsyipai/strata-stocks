const host=document.createElement('div');
container.replaceChildren(host);
const ui=host.attachShadow({mode:'open'});
const el=id=>ui.getElementById(id);
const pct=v=>(100*v).toFixed(2)+'%';
const beat=payload.rows.filter(v=>v.summary.excess>0).length;
ui.innerHTML=`<style>${baseCSS}
:host{display:block;font-family:Inter,Arial,sans-serif;color:#141f35;background:none}
.intro{padding:26px 0 22px}.intro h2{font-size:25px;letter-spacing:-.8px}
.intro strong{font-weight:550;color:#536580}.intro p{margin-top:5px}
.intro .flex{gap:8px}.intro button{padding:7px 11px;font-size:13px;font-weight:550}
#headline{margin-top:7px;max-width:50ch;font-size:clamp(21px,2.2vw,29px);font-weight:650}
#actions{display:flex;gap:7px;flex-wrap:wrap}.jump{margin-top:14px;display:flex;gap:9px;flex-wrap:wrap}
.jump button{background:#eef3ff;border:none;font-weight:550;padding:6px 11px;font-size:13px}
.jump button[aria-pressed=true]{background:#245ce1;color:white}
.card{box-shadow:0 2px 5px #1f355406}.stats{margin-top:19px}.stats b{font-weight:625}
select{color:#1e3251}button:focus-visible,select:focus-visible{outline:3px solid #648bf4;outline-offset:2px}
#impact{background:#f7f9fe;border:1px solid #e4eaf7;border-radius:9px;padding:14px;margin-top:16px}
#all .scroll{max-height:560px;overflow:auto}#all th{position:sticky;top:0;background:#f6f8fc;z-index:1}
#all button{padding:6px 10px}.callout{font-weight:600;color:#1c386c}
#journal{margin-top:6px}#year{padding:7px 10px}
@media(max-width:740px){.intro{padding:18px 0}.intro h2{font-size:22px}.intro p{margin-top:8px}
.intro .flex{align-items:flex-start;flex-direction:column}.jump{gap:7px}.jump button{font-size:12px}}
</style>
<div class="intro">
<div class="flex"><div><h2>Research campaign</h2><strong id="count"></strong></div>
<div id="actions"><button data-export="csv">Results ↓</button><button data-export="yearly">Years ↓</button><button data-export="holdings">Holdings ↓</button><button data-export="audited">SEC replay ↓</button></div></div>
<p>Over 2021–2025, <b>${beat} strategies beat SPY</b> after trading costs. None passed the statistical test after adjusting for 50 trials. The 2027 paper account stays frozen.</p>
<p>Using only confirmed SEC filings cut trial 04’s return from 151.18% to 89.63%, below SPY’s 95.39%. Six training rows in the sealed 2027 model have conflicting publication dates. Its inputs remain unchanged.</p>
<div class="jump"><button data-id="4">04 · Forecast levels</button><button data-id="11">11 · Momentum</button><button data-id="17">17 · Sales growth</button><button data-id="31">31 · Ridge regression</button><button data-jump="all">All trials ↓</button><button data-jump="journal">Reviews ↓</button></div>
</div>${body}`;
page(payload,ui);
ui.querySelectorAll('#journal details').forEach((block,i)=>{
  const [title,...info]=payload.notes[i].trim().split(/\n+/);
  block.querySelector('summary').textContent=title;
  block.querySelectorAll('p').forEach(n=>n.remove());
  for(const text of info){
    const p=document.createElement('p');p.textContent=text;block.append(p);
  }
});
const box=document.createElement('div');
box.id='impact';
el('conclusion').after(box);
const audit=document.createElement('details');
audit.id='filing-audit';
audit.open=true;
el('bars').after(audit);
const compare=el('ref');
compare.add(new Option('Original blend','original'),2);
const blend=payload.rows[0].output.folds;
if(!payload.rows[0].trial.control.includes('blend'))throw Error('Invalid comparison');
for (const r of payload.rows)r.output.folds.forEach((f,i)=>f.original=blend[i].control);
function supplement(){
  const id=Number(el('trial').value);
  const r=payload.concentration[id-1];
  const strict=payload.strict[id-1],early=payload.earlier[id];
  const benchmark=blend.reduce((v,f)=>v*(1+f.spy),1)-1;
  const selected=payload.rows[id-1];
  const best=r.largest;
  audit.innerHTML='<summary>Filing date check · '+pct(strict.confirmed)+' over five years</summary>'+
    '<p>Using only filings with matching SEC records changed '+strict.replaced+' annual selections. This separate replay returned <b>'+
    pct(strict.confirmed)+'</b> at 10 bps and <b>'+pct(strict.stress)+'</b> at 50 bps. The worst drawdown was '+
    pct(strict.drawdown)+'. It beat SPY in '+strict.wins+' of five years and had '+strict.unresolved+' unresolved positions.</p>'+
    (early?'<p>In a separate 2016–2020 check on the original data, this rule returned <b>'+pct(early.total)+
    '</b> against SPY’s 101.99% and QQQ’s 192.64%. There were '+early.unresolved+' unresolved positions. These earlier years also contributed to later training.'+
    (id===4?' Calibration was unavailable until 2020.':'')+'</p>':'')+
    '<p>These checks keep the rules fixed. The controls above change the original comparison only.</p>';
  box.innerHTML='<span class="callout">How much did the largest winners matter?</span>'+
    '<p>Replacing '+best.ticker+' in '+best.year+' with SPY changes the five-year return from <b>'+
    pct(selected.summary.total)+'</b> to <b>'+pct(r.substituteOnce)+'</b>. Replacing each year’s top contributor yields <b>'+
    pct(r.substituteAnnual)+'</b>. SPY returned '+pct(benchmark)+'.</p>'+
    '<p>Illustrative stress test using hindsight. Original weights stay fixed. Fees are recalculated at 10 bps.</p>';
  ui.querySelectorAll('[data-id]').forEach(b=>b.setAttribute('aria-pressed',Number(b.dataset.id)===id));
}
function show(id){el('trial').value=String(id);el('trial').onchange();supplement()}
ui.addEventListener('change',supplement);
ui.addEventListener('click',e=>{
  const b=e.target.closest('button');
  if(!b)return;
  if(b.dataset.open)supplement();
  if(b.dataset.id)show(b.dataset.id);
  if(b.dataset.jump)el(b.dataset.jump).previousElementSibling.scrollIntoView({block:'center'});
  if(b.dataset.export){
    const key=b.dataset.export, blob=new Blob([payload[key]],{type:'text/csv;charset=utf-8'});
    const a=document.createElement('a');a.href=URL.createObjectURL(blob);
    a.download='strata-'+(key==='csv'?'results':key)+'.csv';a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),5000);
  }
});
show(4);

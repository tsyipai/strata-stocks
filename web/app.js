'use strict';
const $ = s=>document.querySelector(s);
const icons = {
  download:'M12 3v12m-5-5 5 5 5-5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4',
  arrow:'M4 12h16m-6-6 6 6-6 6', chevron:'m6 9 6 6 6-6',
  calendar:'M5 5h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2M7 3v4m10-4v4M3 10h18',
  settings:'M4 7h9m4 0h3M4 17h3m4 0h9M17 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0M11 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
  plus:'M12 5v14M5 12h14',external:'m10 14 11-11m-8 0h8v8M10 4H6a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4',
  info:'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M12 11v5m0-8h.01',
  close:'m6 6 12 12M18 6 6 18',check:'m5 12 4 4L19 6',
  search:'M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0m-2 5.5 5 5',
  sort:'M8 20V4m-4 4 4-4 4 4m4-4v16m-4-4 4 4 4-4',
  layers:'m12 3 10 5-10 5L2 8zM2 12l10 5 10-5M2 16l10 5 10-5',
  lab:'M9 3h6m-5 0v6L4 19a1.5 1.5 0 0 0 1.4 2h13.2a1.5 1.5 0 0 0 1.4-2L14 9V3M7 14h10',
  wallet:'M20 8H5a2 2 0 0 1 0-4h13v4M3 6v13a1 1 0 0 0 1 1h16a1 1 0 0 0 1-1V9a1 1 0 0 0-1-1M21 12h-4a2 2 0 0 0 0 4h4',
  up:'M3 17l7-7 4 4 7-8m-6 0h6v6', down:'m3 7 7 7 4-4 7 8m-6 0h6v-6',
  bars:'M4 20v-5m5 5V9m5 11v-8m5 8V4'
};
const icon = (key,size=17)=>`<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${icons[key]}"/></svg>`;
const esc = v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const usd = (v,d=2)=>v.toLocaleString('en-US',{style:'currency',currency:'USD',minimumFractionDigits:d,maximumFractionDigits:d});
const pct = (v,d=2,plus=true)=>(v>0&&plus?'+':'')+(v*100).toFixed(d).replace('-','−')+'%';
const when = (s,year=true)=>new Date(s).toLocaleDateString('en-US',{timeZone:'UTC',month:'short',day:'numeric',year:year?'numeric':undefined});

const cls = v=>v<0?'neg':'pos';
const gain = v=>`<span class="${cls(v)}">${pct(v)}</span>`;
const amount = v=>v===Math.floor(v)?usd(v,0):usd(v);
const dots = (c)=>`<i class="dot" style="background:${c}"></i>`;
const toggle = (key,options,val)=>`<div class="seg">${options.map(([v,l])=>`<button data-${key}="${v}" aria-pressed="${v===val}">${l}</button>`).join('')}</div>`;
const help = (label,body)=>`<button class="help" data-tip="${esc(body)}" aria-label="About ${esc(label)}" data-label="${esc(label)}">${icon('info',15)}</button>`;
const colors = {picks:'#3168f5',SPY:'#0aaf91',QQQ:'#f5a137',leaders:'#8d69db'};
const names = {picks:'Strata',SPY:'S&P 500',QQQ:'Nasdaq-100',leaders:'Prior top 10'};
const nav = {overview:'Overview',desk:'Market desk',paper:'Original A–G',phase5:'250 trials',phase4:'200 trials',phase3:'150 trials',phase2:'100 trials',frequency:'Trading frequency',targets:'Forecasts',campaign:'50 trials',lab:'Model lab',training:'Training',picks:'Annual picks',feed:'Research feed',methodology:'Methodology'};
let data, feed, research, finbert, reviewed, targets, saved = [], years, metrics, active, latest, through, chartObserver, toastTimer;
let settings = {start:2021,end:2025,capital:10000,bps:10};
let pickYear=2025,sortBy='rank',desc=true,chartMode='value',compareMode='bench',feedMode='all';
let visible = new Set(['picks','SPY','QQQ']);
let extra=null;
const stateYears=()=>data.years.filter(y=>y.year>=settings.start && y.year<=settings.end);
const findYear=()=>data.years.find(y=>y.year===pickYear);
const lastYear=y=>y===latest&&through<data.lastScheduled?y+' YTD':String(y);
const period=()=>settings.start===settings.end?lastYear(settings.end):settings.start+' – '+lastYear(settings.end);
const run=t=>metrics[t]??=replay(years,settings.capital,settings.bps,t);
function update() {
  years=stateYears();
  metrics={};
  if(extra&&!years.every(y=>y.prices[extra])){visible.delete(extra);extra=null}
  if(!visible.size)visible.add('picks');
  ['picks','SPY','QQQ','leaders'].forEach(run);
}
function toast(msg) {
  if(modal.open){
    let err=modal.querySelector('.error');
    if(!err){err=document.createElement('p');err.className='error';err.setAttribute('role','alert');modal.appendChild(err)}
    err.textContent=msg;err.scrollIntoView({block:'nearest'});return;
  }
  const el=$('#notice'); el.textContent=msg;el.classList.add('show');
  clearTimeout(toastTimer);toastTimer=setTimeout(()=>el.classList.remove('show'),3500);
}
const modal=$('#modal');
function popup(title,body){
  modal.innerHTML=`<div class="row"><h2 id="modal-title">${title}</h2><button aria-label="Close" data-dismiss class="plain">${icon('close',20)}</button></div>${body}`;
  if(!modal.open)modal.showModal();
}
function yearSelector(label){
  return `<label class="year-select">${lastYear(pickYear)} ${icon('chevron',15)}<select aria-label="${label}">${[...data.years].reverse().map(y=>`<option ${y.year===pickYear?'selected':''} value="${y.year}">${lastYear(y.year)}</option>`).join('')}</select></label>`;
}
function logo(t){
  if(/^XL[BEFIKPUVY]$/.test(t)) return `<span class="logo etf">${icon('layers',21)}</span>`;
  if(!data.icons.includes(t))return `<span class="logo etf">${esc(t.slice(0,2))}</span>`;
  return `<span class="logo t-${t}"><img src="${window.LOGOS?.[t]||'logos/'+t+'.png'}" alt=""></span>`;
}
function stock(t,name) {
  return `<span class="stock">${logo(t)}<span><b>${esc(t)}</b><small>${esc(name)}</small></span></span>`;
}
function sample(a,n) {
  if(a.length<=n) return a;
  return Array.from({length:n},(_,i)=>a[Math.round(i*(a.length-1)/(n-1))]);
}
function line(data,w,h,low,high,pad=0) {
  return data.map((v,i)=>(i?'L':'M')+(i*w/(data.length-1||1)).toFixed(2)+' '+(pad+(high-v)/(high-low||1)*(h-2*pad)).toFixed(2)).join('');
}
let gid=0;
function spark(a,c,fill=false){
  a=sample(a,fill?68:48);
  const id='mini'+gid++;
  const d=line(a,106,40,Math.min(...a),Math.max(...a),3);
  return `<svg class="spark" viewBox="0 0 106 40" preserveAspectRatio="none" aria-hidden="true">${fill?`<defs><linearGradient x1="0" x2="0" y1="0" y2="1" id="${id}"><stop offset="0%" stop-color="${c}" stop-opacity=".23"/><stop offset="100%" stop-color="${c}" stop-opacity=".01"/></linearGradient></defs><path d="${d} L106 40H0Z" fill="url(#${id})"/>`:''}<path d="${d}" stroke="${c}" stroke-width="${fill?1.8:1.45}" vector-effect="non-scaling-stroke" stroke-linecap="round" stroke-linejoin="round" fill="none"/></svg>`;
}
function cards(){
  const s=metrics.picks,b=metrics.SPY;
  let base=settings.capital;
  const changes=s.values.map((v,i)=>{
    if(i&&s.dates[i].slice(0,4)!==s.dates[i-1].slice(0,4))base=s.values[i-1];
    return v/base-1;
  });
  const rolling=s.values.map((v,i)=>v/s.values[Math.max(0,i-252)]-1);
  const rows=[
    ['Portfolio value',usd(s.end),'From '+amount(settings.capital),s.values,'#3168f5','The simulated ending value includes reinvested distributions and estimated trading costs. The line shows portfolio value.'],
    ['Total return',pct(s.ret),'S&P 500 '+pct(b.ret),changes,'#08ae88','The change from your starting amount. The small line shows each year’s growth, resetting at the start of January.'],
    ['Annualized return',pct(s.cagr,2,false),'S&P 500 '+pct(b.cagr,2,false),rolling,'#9560ed','The compound annual growth rate over the selected dates. Short periods are annualized. The line shows trailing 252-session returns, using available history at the start.'],
    ['Max drawdown',pct(s.draw),'S&P 500 '+pct(b.draw),s.drawdowns,'#f06468','The largest decline from a prior closing peak. The line shows each day’s decline from its highest value so far.']
  ];
  return `<div class="metrics">${rows.map(([label,v,sub,a,c,h],i)=>`<div class="card metric ${v.length>11?'long':''}"><div class="label">${label} ${help(label,h)}</div><strong class="${i===1?cls(s.ret):''}">${v}</strong><small>${sub}</small>${spark(a,c,true)}</div>`).join('')}</div>`;
}
function topPicks(){
  const y=findYear();
  const syms=[...y.picks].sort((a,b)=>y.prices[b].at(-1)-y.prices[a].at(-1)).slice(0,5);
  return `<div class="row"><h2>Top picks ${help('Top picks','The five highest realized gross returns among that year’s selected holdings. These are ranked after the fact. See Annual picks for the original order.')}</h2>${yearSelector('Year of top picks')}</div>
    <div class="toplist">${syms.map(t=>{
      const p=y.prices[t],r=p.at(-1)-1;
      return `<button class="pick" data-stock="${t}">${stock(t,y.rows[t].name)}${spark(p,r>=0?'#06ac82':'#ef6475')}${gain(r)}</button>`;
    }).join('')}</div>
    <a class="more" href="#picks">View all ${y.picks.length} picks ${icon('arrow',16)}</a>`;
}
function overview(){
  return `<div class="pagehead"><h1>Portfolio overview <span class="badge">Simulated</span></h1><div class="actions"><button class="btn" data-period>${icon('calendar')} ${period()} ${icon('chevron',15)}</button><button class="btn primary" data-sim>${icon('settings',18)} Run simulation</button></div></div>
    ${cards()}
    <div class="dashboard"><section class="card performance"><div class="row"><h2>Portfolio growth ${help('Portfolio growth','Daily closing values for a simulated portfolio and selected comparisons. Click a legend label to hide or show a series. Move along the chart or use the arrow keys to inspect each trading day.')}</h2>
    ${toggle('chart',[['value','Value'],['return','Return']],chartMode)}</div><div class="legend"></div><div id="chart" tabindex="0" role="img" aria-label="Daily performance. Use the left and right arrow keys for values."></div></section>
    <section class="card top" id="top">${topPicks()}</section></div>
    <section class="card tableCard" id="comparison">${comparison()}</section>
    <section class="card tableCard" id="annual">${annualTable()}</section>`;
}

const keys=()=>['picks','SPY','QQQ','leaders',...(extra?[extra]:[])];
const label=k=>names[k]||k;
const color=k=>colors[k]||'#d24a97';
function legend(){
  $('.legend').innerHTML=keys().filter(k=>k!=='leaders'||visible.has(k)).map(k=>`<button data-line="${k}" aria-pressed="${visible.has(k)}"><span style="--color:${color(k)}">${icon('check',13)}</span>${label(k)}</button>`).join('')+`<button class="compare" data-compare>${icon('plus',15)} Compare</button>`;
}
function draw(){
  const host=$('#chart');
  if(!host)return;
  const width=host.clientWidth,height=host.clientHeight;
  if(!width||!height)return;
  const small=width<500;
  const value=chartMode==='value', D=metrics.picks.dates, n=D.length;
  const lines=keys().filter(k=>visible.has(k)).map(k=>[k,value?run(k).values:run(k).ratios.map(v=>v*100)]);
  const min=Math.min(...lines.map(([,v])=>Math.min(...v))),max=Math.max(...lines.map(([,v])=>Math.max(...v)));
  const rough=(max-min)/5||1, unit=Math.pow(10,Math.floor(Math.log10(rough)));
  const step=([1,1.5,2,2.5,3,4,5,6,8,10].find(x=>x*unit>=rough)||10)*unit;
  const low=Math.floor(min/step)*step, high=Math.max(low+step,Math.ceil(max/step)*step);
  const fmt=v=>value?(v>=1e6?'$'+ +(v/1e6).toFixed(2)+'m':v>=1000?'$'+ +(v/1000).toFixed(2)+'k':usd(v,step<1?2:0)):+v.toFixed(1)+'%';
  const left=small?44:56, right=small?13:21, top=14,bottom=37;
  const w=width-left-right,h=height-top-bottom;
  const x=i=>left+w*i/(n-1);
  const y=v=>top+h*(high-v)/(high-low||1);
  let svg=`<svg viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" role="presentation"><defs><linearGradient x1="0" y1="0" x2="0" y2="1" id="area"><stop offset="0" stop-color="#497cff" stop-opacity=".21"/><stop offset="1" stop-color="#497cff" stop-opacity=".015"/></linearGradient></defs>`;
  for(let v=low;v<=high+.001;v+=step){
    svg+=`<text x="${left-12}" y="${y(v)+4}" text-anchor="end">${fmt(v)}</text><path d="M${left},${y(v)}h${w}" stroke="#e3e8f1" ${v>low?'stroke-dasharray="4 4"':''}/>`;
  }
  let ticks=[[0,'Jan '+settings.start]];
  const skip=small?2:1;
  if(years.length>2) {
    years.forEach((a,j)=>{if(j&&j%skip===0)ticks.push([D.indexOf(a.dates[0]),'Jan '+a.year])});
  }else{
    for(let i=1;i<(small?3:6);i++){
      const j=Math.floor(i*n/(small?3:6));
      ticks.push([j,new Date(D[j]).toLocaleDateString('en-US',{month:'short',year:years.length>1?'2-digit':undefined,timeZone:'UTC'})]);
    }
  }
  if(ticks.length>1&&(1-ticks.at(-1)[0]/n)*w<92) ticks.pop();
  ticks.push([n-1,new Date(D.at(-1)).toLocaleDateString('en-US',{month:'short',year:'numeric',timeZone:'UTC'})]);
  ticks.forEach(([i,t])=>svg+=`<text x="${x(i)}" y="${height-6}" text-anchor="${i===0?'start':i===n-1?'end':'middle'}">${t}</text>`);
  const paths=lines.map(([k,a])=>{
    const stride=1;
    const d=a.map((v,i)=>i%stride===0||i===n-1?(i?'L':'M')+x(i).toFixed(1)+' '+y(v).toFixed(1):'').join('');
    if(k==='picks')svg+=`<path d="${d}V${top+h}H${left}Z" fill="url(#area)"/>`;
    return `<path d="${d}" fill="none" stroke="${color(k)}" stroke-width="${k==='picks'?2.6:1.85}" stroke-linejoin="round" stroke-linecap="round"/><circle cx="${x(n-1)}" cy="${y(a.at(-1))}" r="4.5" fill="${color(k)}" stroke="#fff" stroke-width="1.6"/>`;
  });
  host.innerHTML=svg+paths.reverse().join('')+'<g id="cross"></g></svg><div class="tip" hidden></div>';
  const tip=$('.tip'),cross=$('#cross');
  let index=n-1;
  function show(i){
    index=Math.max(0,Math.min(n-1,i));
    const X=x(index);
    cross.innerHTML=`<path d="M${X} ${top}v${h}" stroke="#8b97ad" stroke-dasharray="3 3"/>`+lines.map(([k,v])=>`<circle cx="${X}" cy="${y(v[index])}" r="4" fill="${color(k)}" stroke="#fff" stroke-width="1.5"/>`).join('');
    tip.innerHTML=`<b>${when(D[index])}</b>`+lines.map(([k,v])=>`<div>${dots(color(k))}${label(k)}<b>${value?usd(v[index]):pct(v[index]/100)}</b></div>`).join('');
    tip.hidden=false;
    tip.style.left=Math.max(0,Math.min(width-tip.offsetWidth,X>width/2?X-15-tip.offsetWidth:X+15))+'px';
  }
  host.onpointermove=e=>show(Math.round((e.clientX-host.getBoundingClientRect().left-left)/w*(n-1)));
  host.onpointerdown=host.onpointermove;
  host.onblur=host.onpointerleave=()=>{tip.hidden=true;cross.innerHTML=''};
  host.onkeydown=e=>{
    if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();show(index+(e.key==='ArrowLeft'?-1:1))}
    if(e.key==='Escape')host.onblur();
  };
}
function stocksAvailable(){
  return Object.keys(data.companies).filter(t=>years.every(y=>y.prices[t]));
}
function comparison(){
  const bench=compareMode==='bench';
  const top=stocksAvailable().sort((a,b)=>run(b).ret-run(a).ret).slice(0,5);
  const list=bench?keys():['picks',...top];
  const suffix={picks:'Annual strategy',SPY:'SPY',QQQ:'QQQ',leaders:'Dow momentum'};
  return `<div class="row"><h2>Market comparison</h2>${toggle('comparison',[['bench','Benchmarks'],['stocks','Top stocks']],compareMode)}</div>
  <div class="scroll"><table><thead><tr><th>Investment</th><th>Ending value</th><th>Total return</th><th>Annualized</th><th>Max drawdown</th><th>Volatility</th></tr></thead><tbody>${list.map(k=>{
    const r=run(k);
    return `<tr><td>${names[k]?dots(color(k)):logo(k)}<b>${label(k)}</b><span class="symbol">${suffix[k]||esc(data.companies[k])}</span></td><td>${usd(r.end)}</td><td>${gain(r.ret)}</td><td>${pct(r.cagr)}</td><td>${pct(r.draw)}</td><td>${pct(r.vol,2,false)}</td></tr>`;
  }).join('')}</tbody></table></div>
  <p class="note">${bench?`Strata and the previous year’s top 10 Dow stocks include ${settings.bps} bps per dollar traded. Buy-and-hold comparisons use adjusted prices before trading costs.`:`Hindsight only. The five best performers among ${stocksAvailable().length} historical Dow stocks with full price coverage in this period. Some joined the index later.`}</p>`;
}
function annualTable(){
  return `<div class="row"><h2>Annual performance</h2><button class="link" data-export="annual">${icon('download',16)} Download CSV</button></div><div class="scroll"><table><thead><tr><th>Year</th><th>Strata</th><th>S&amp;P 500</th><th>Nasdaq-100</th><th>Prior top 10</th><th>Trading costs</th><th></th></tr></thead><tbody>
  ${years.map((y,i)=>`<tr><td><b>${lastYear(y.year)}</b></td>${['picks','SPY','QQQ','leaders'].map(k=>`<td>${gain(metrics[k].annual[i])}</td>`).join('')}<td>${usd(metrics.picks.costs[i])}</td><td><button data-year="${y.year}" class="link">See picks ${icon('arrow',15)}</button></td></tr>`).join('')}</tbody></table></div>`;
}
function setExtra(t) {
  if(extra) visible.delete(extra);
  extra=t||null;
  if(extra)visible.add(extra);
  if(!visible.size)visible.add('picks');
}
function compareDialog(){
  popup('Compare investments',`<form id="compare-form"><p>Select a benchmark or add one historical Dow stock with full price coverage.</p>
  ${['picks','SPY','QQQ','leaders'].map(k=>`<label class="checkrow">${dots(color(k))}${names[k]} ${['QQQ','SPY'].includes(k)?'('+k+')':''}<input type="checkbox" name="lines" value="${k}" ${visible.has(k)?'checked':''}></label>`).join('')}
  <label>Individual stock<select name="ticker"><option value="">None</option>${stocksAvailable().sort().map(t=>`<option value="${t}" ${extra===t?'selected':''}>${t} · ${esc(data.companies[t])}</option>`).join('')}</select></label>
  <p>Individual stocks are hindsight comparisons. The strategy’s holdings stay fixed.</p>
  <button class="btn primary wide">Apply comparison</button></form>`);
  $('#compare-form').onsubmit=e=>{
    e.preventDefault(); const f=new FormData(e.target);
    if(!f.getAll('lines').length&&!f.get('ticker')){toast('Select at least one investment.');return}
    visible=new Set(f.getAll('lines')); setExtra(f.get('ticker'));
    modal.close();render();
  };
}
function simulateDialog(){
  const opts=v=>data.years.map(y=>`<option ${v===y.year?'selected':''} value="${y.year}">${lastYear(y.year)}</option>`).join('');
  popup('Run simulation',`<form id="run"><p>Replay the original annual picks against historical closing prices. Each run starts in cash.</p>
  <label>Starting amount (USD)<input required type="number" min="100" max="100000000" step=".01" name="capital" value="${settings.capital}"></label>
  <div class="pair"><label>Start year<select name="start">${opts(settings.start)}</select></label><label>End year<select name="end">${opts(settings.end)}</select></label></div>
  <label>Cost per trade (basis points)<input required type="number" step="1" min="0" max="100" name="bps" value="${settings.bps}"></label>
  <p>10 basis points costs $1 for every $1,000 bought or sold. Assumes fractional shares and reinvested dividends. No taxes or final sale.</p>
  <div class="row"><button type="button" class="link" data-default>Reset defaults</button><button class="btn primary">Run simulation ${icon('arrow')}</button></div></form>`);
  $('#run').onsubmit=e=>{
    e.preventDefault();
    const next=Object.fromEntries([...new FormData(e.target)].map(([k,v])=>[k,+v]));
    if(next.end<next.start){toast('Choose an end year on or after the start year.');return}
    settings=next;pickYear=next.end;visible.add('picks');modal.close();update();render();
    toast('Simulation updated for '+period());
  };
}
function choosePeriod(){
  popup('Select period',`<div class="choices">${[[data.split,data.testEnd,'Five-year test'],[data.split,latest,'All simulated years'],...data.years.slice().reverse().map(y=>[y.year,y.year,y.year===latest?'Latest portfolio':'Calendar year'])].map(([a,b,title])=>`<button data-range="${a}-${b}"><span>${title}</span><b>${a===b?lastYear(b):a+' – '+lastYear(b)} ${a===settings.start&&b===settings.end?icon('check'):''}</b></button>`).join('')}</div><button class="btn wide" data-sim>Customize simulation ${icon('settings')}</button>`);
}


function picksPage(){
  const y=findYear();
  const sorted=[...y.picks].sort((a,b)=>(desc?-1:1)*(sortBy==='rank'?y.rows[a].rank-y.rows[b].rank:y.prices[a].at(-1)-y.prices[b].at(-1)));
  const total=y.picks.reduce((s,t)=>s+y.prices[t].at(-1),0);
  const head=(k,l)=>`<button class="sort" data-sort="${k}">${l} ${icon('sort',14)}</button>`;
  return `<div class="pagehead"><h1>Annual picks</h1><div class="actions">${yearSelector('Holdings year')}<button class="btn primary" data-export="year">${icon('download')} Export picks</button></div></div>
    <section class="card tableCard"><div class="row"><h2>${lastYear(y.year)} portfolio</h2><small>${y.picks.length} of 20 slots · Equal weight at entry</small></div>
    <p class="intro">Ranked ${when(y.signal)} · Entered ${when(y.dates[0])} · Valued ${when(y.dates.at(-1))}. Select a ticker to inspect its score.</p>
    <div class="scroll"><table class="holdings"><thead><tr><th>Rank</th><th>Asset</th><th>Sector</th><th>${head('rank','Score')}</th><th>Initial weight</th><th>End weight</th><th>Trend</th><th>${head('ret','Return')}</th></tr></thead><tbody>${sorted.map(t=>{
      const r=y.rows[t],p=y.prices[t],ret=p.at(-1)-1;
      return `<tr data-stock="${t}"><td>${y.picks.indexOf(t)+1}</td><td><button class="asset" data-stock="${t}">${stock(t,r.name)}</button></td><td>${r.sector}</td><td><b>${r.rank.toFixed(1)}</b></td><td>${pct(1/y.picks.length,2,false)}</td><td>${pct(p.at(-1)/total,2,false)}</td><td>${spark(p,ret>=0?'#06ac82':'#ef6475')}</td><td>${gain(ret)}</td></tr>`;
    }).join('')}</tbody></table></div><p class="note">Scores combine relative factor ranks on a 0–100 scale. Returns include distributions and exclude trading costs. ETF holdings can overlap with individual stocks.</p></section>
    <section class="card section"><h2>Previous year’s top 10 Dow stocks</h2><p>The comparison portfolio held ${y.leaders.join(', ')}. It bought equal weights using the prior 252 sessions and held through the same dates.</p><button data-backtest="${y.year}" class="link">Compare ${y.year} performance ${icon('arrow',16)}</button></section>`;
}
function detail(t){
  const y=findYear(),r=y.rows[t],p=y.prices[t];
  const items=[...saved,...feed.items].filter(a=>a.ticker===t), flagged=items.filter(flag);
  popup(stock(t,r.name),`<p>${r.sector} · ${r.etf?'Sector ETF':'Dow stock'} · Ranked #${y.picks.indexOf(t)+1} among selected holdings</p>
    <div class="summary"><span>Score on ${when(y.signal)}<b>${r.rank.toFixed(1)} / 100</b></span><span>${lastYear(y.year)} gross return<b>${gain(p.at(-1)-1)}</b></span></div>
    <h3>What drove this pick?</h3>
    ${Object.entries(data.model.weights).map(([name,w],i)=>`<div class="factor"><div class="row"><span>${name}</span><small>${r.factors[i].toFixed(0)} / 100 &nbsp; × &nbsp; ${pct(w,1,false)} weight</small></div><i style="width:${r.factors[i]}%"></i></div>`).join('')}
    <p>These percentiles compare ${t} with ${Object.keys(y.rows).length} eligible assets. A high score indicates a stronger rank, with no guarantee of positive returns.</p>
    <p>${items.length? 'Research feed · '+items.length+' matching '+(items.length===1?'item':'items')+' · '+flagged.length+' flagged by keywords.':'No matching research in the current feed.'}</p>
    <div class="row"><button class="link" data-research="${t}">View research ${icon('arrow',15)}</button><button class="btn" data-dismiss>Close</button></div>`);
}
function methods(){
  const m=data.model;
  return `<div class="pagehead"><h1>Methodology</h1><button class="btn" data-range="2021-2025">See five-year test ${icon('arrow',16)}</button></div>
    <div class="method"><div>
    <section class="card section"><h2>Research studies</h2><p>The <a href="#targets" class="link" style="display:inline">Forecasts</a> study tests three distinct predictions and tracks the 2027 paper account. Overview and Annual picks show the original Dow and sector ETF model. The <a class="link" style="display:inline" href="#lab">Model lab</a> compares the new models using historical S&amp;P 500 constituents, SEC statements, archived news and economic releases. It keeps the same 12 positions and sector limits. The <a class="link" style="display:inline" href="#training">Training</a> tab measures annual retraining with reviewed data and separate accounting for merger proceeds. All results are simulated.</p></section><section class="card section"><h2>What the original test found</h2><p>With $10,000 and 0.10% per dollar traded, Strata returned <b>64.54%</b> from 2021 through 2025. SPY returned <b>95.39%</b>, QQQ <b>101.77%</b> and the prior top 10 Dow stocks <b>74.11%</b>.</p>
    <p>Strata’s worst decline was 18.60%, compared with 24.50% for SPY. It beat SPY in one of five years, 2022. These results give little evidence that the ranking can beat the market.</p>
    <p>Across ${data.random.n.toLocaleString('en-US')} random rankings using the same size, sector limits and fees, the median return was ${pct(data.random.median)}. Strata beat ${pct(data.random.percentile,2,false)} of these simulations. All shared the same five market years.</p></section>
    <section class="card section"><h2>How the model learned</h2><p>Training used ${m.rows} investment-year observations from 2011–2020. A non-negative ridge regression learned to predict next year’s return rank from five price measures. Annual ranks limit the influence of unusually large returns.</p>
    <p>Each year from 2015–2020, the model trained on earlier years only. We tried four levels of shrinkage toward balanced weights. The strongest performed best, with a weak average rank correlation of 0.104. We froze the weights before scoring the five complete test years. The latest partial year is separate.</p>
    <p>Training outcomes stop one session before year-end. The last training label was available on ${when(m.through)}. Today’s news and social posts stay outside the model because they cannot establish what a trader knew at the time.</p></section>
    <section class="card section"><h2>Data and limits</h2><p>We use adjusted USD closes from Yahoo Finance, archived prices from Kaggle, Quandl and Stock Analysis, and reconstructed historical Dow rosters. Two short histories were ineligible for training, DowDuPont in 2018 and Dow Inc. in 2020.</p>
    <p>SPY and QQQ track the S&amp;P 500 and Nasdaq-100. Their buy-and-hold returns exclude trading costs. The previous 252 sessions’ top 10 Dow stocks form a separate equal-weight portfolio subject to the same transaction costs as Strata. Individual winners selected after the fact serve only as comparisons.</p>
    <p>Historical adjustments, mergers, approximate sectors, ETF overlap, and only five annual observations limit the conclusions. Fractional shares, reinvestment and closing-price execution are assumed. Taxes, additional slippage and final liquidation are excluded. This is research, with no brokerage connection.</p></section></div>
    <div><section class="card section"><h2>Selection rules</h2><ol><li>Start with the 30 Dow members at each December close and nine US sector ETFs.</li><li>Use 253 adjusted closes up to the second-to-last trading day. Rank stocks and ETFs together.</li><li>Choose 12 equal positions, with at most two per sector. The system caps all annual picks at 20.</li><li>Buy at the next close and hold for the calendar year. Charge the selected fee on buys and sells.</li></ol></section>
    <section class="card section"><h2>Learned weights</h2>${Object.entries(m.weights).map(([key,w])=>`<div class="factor"><div class="row"><span>${key}</span><b>${pct(w,2,false)}</b></div><i style="width:${w*100}%"></i></div>`).join('')}
    <p>Momentum omits the latest 21 sessions. Reversal rewards weakness in that month. Lower daily volatility and closeness to the year’s high raise the other two ranks.</p></section>
    <section class="card section"><h2>Research references</h2>${[['Momentum','https://doi.org/10.1111/j.1540-6261.1993.tb04702.x'],['Short-term reversal','https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/det_st_rev_factor.html'],['Low volatility','https://doi.org/10.2469/faj.v67.n1.4'],['52-week high','https://doi.org/10.1111/j.1540-6261.2004.00695.x']].map(([s,h])=>`<a class="ref" href="${h}" target="_blank" rel="noreferrer">${s} ${icon('external',14)}</a>`).join('')}</section></div></div>`;
}
function loadSaved(){
  try {saved=JSON.parse(localStorage.getItem('strata-items')||'[]');if(!Array.isArray(saved))saved=[]} catch {saved=[]}
}
function addRecords(records){
  const known=new Set([...feed.items,...saved].map(r=>r.ticker+'|'+r.text));
  let n=0;
  for(const a of records){
    if(!a||!a.ticker||!a.text)continue;
    const ticker=String(a.ticker).replace(/^\$/,'').toUpperCase(),text=String(a.text).trim().slice(0,600);
    if(!/^[A-Z]{1,6}([.-][A-Z])?$/.test(ticker)||!text||known.has(ticker+'|'+text))continue;
    const now=new Date().toISOString();
    known.add(ticker+'|'+text);
    saved.unshift({text,ticker,seen:now,kind:['social','news','finance'].includes(a.kind)?a.kind:'social',source:String(a.source||'X / Twitter').slice(0,80),url:String(a.url||''),local:true});
    n++;
  }
  let persist=true;
  try{localStorage.setItem('strata-items',JSON.stringify(saved))}catch{persist=false}
  modal.close();feedMode='all';render();
  toast(n?'Added '+n+(persist?' to this browser':' for this session only'):'No new records with valid tickers');
}
const types={news:'News',finance:'Finance',social:'X / Twitter'};
function flag(a){
  const pos=/\b(beats?|outperforms?|upgrade[ds]?|raises? guidance|surges?|record profits?)\b/i.test(a.text);
  const neg=/\b(miss(es|ed)?|downgrade[ds]?|cuts? guidance|plunges?|investigation|recalls?|lawsuits?|bankruptcy)\b/i.test(a.text);
  return neg&&pos?'Mixed keywords':neg?'Negative keywords':pos?'Positive keywords':'';
}
function feedList(){
  const q=($('#query')?.value||'').trim().toLowerCase();
  const rows=saved.concat(feed.items).filter(a=>(feedMode==='all'||a.kind===feedMode)&&[a.text,a.ticker,a.source].join(' ').toLowerCase().includes(q));
  $('#entries').innerHTML=rows.map(a=>{
    const source=esc(a.source),href=/^https?:\/\/[^\s]+$/i.test(a.url)?esc(a.url):null;
    const reading=finbert?.scores?.[a.id];
    const tag=reading?` · <b>FinBERT ${esc(reading.label)} · ${pct(reading[reading.label],0,false)}</b>`:'';
    const hit=flag(a), held=data.years.at(-1).picks.includes(a.ticker);
    return `<article><span class="pill">${esc(a.ticker)}</span><div><div class="meta">${esc(types[a.kind])} · ${source} · ${a.published?'Published '+when(a.published):'Added '+when(a.seen)}${tag}${held?' · <b>'+latest+' holding</b>':''}${hit?' · <b>'+hit+'</b>':''}</div><p>${esc(a.text)}</p></div>${a.local?`<button class="plain" data-remove="${saved.indexOf(a)}" aria-label="Remove entry">${icon('close')}</button>`:href?`<a class="plain" aria-label="Read at ${source}" href="${href}" target="_blank" rel="noreferrer">${icon('external',19)}</a>`:''}</article>`;
  }).join('')||'<p class="empty">No matching research yet. Add a source or change the filters.</p>';
}
function feedPage(){
  return `<div class="pagehead"><h1>Research feed</h1><button class="btn primary" data-add>${icon('plus')} Add research</button></div>
  <section class="card section"><div class="row feedTools">${toggle('feed',[['all','All'],['news','News'],['finance','Finance'],['social','X / Twitter']],feedMode)}<label class="search">${icon('search')}<input type="search" id="query" aria-label="Search research" placeholder="Search tickers or headlines"></label></div>
  <p>Snapshot from ${when(feed.updated)}. Company announcements, financial data and personal imports are for review only. FinBERT percentages measure confidence in a headline’s tone. They do not predict stock returns. The historical Model lab uses archived GDELT data only for news.</p>
  <div id="entries"></div></section>`;
}
function addDialog(){
  popup('Add research',`<form id="add-item"><p>Save text from a source you can use. Your additions stay in this browser and can be removed from the feed.</p>
    <div class="pair"><label>Source type<select name="kind">${Object.entries(types).reverse().map(([k,l])=>`<option value="${k}">${l}</option>`).join('')}</select></label>
    <label>Ticker<input name="ticker" required placeholder="AAPL" pattern="[A-Za-z]{1,6}([.\\-][A-Za-z])?"></label></div>
    <label>Source name<input name="source" maxlength="80" placeholder="Publisher or account"></label>
    <label>Post or headline<textarea required name="text" maxlength="600" rows="3"></textarea></label><button class="btn primary wide">Add to feed</button>
    <label>Or import a file<input type="file" id="import" accept=".json,.js"></label><small>Choose a Strata evidence JSON file or an X archive tweets.js file with cashtags. Max 5 MB. First 1,000 tagged entries per import.</small></form>`);
  $('#add-item').onsubmit=e=>{
    e.preventDefault();const a=Object.fromEntries(new FormData(e.target));a.source=a.source||types[a.kind];addRecords([a]);
  };
  $('#import').onchange=async e=>{
    const file=e.target.files[0];if(!file)return;
    if(file.size>5000000){toast('Choose a file under 5 MB.');return}
    try{
      const a=JSON.parse((await file.text()).replace(/^\s*window\.YTD\.\w+\.part\d+\s*=\s*/,'').replace(/;\s*$/,''));
      const list=a.items||a.data||a;
      if(!Array.isArray(list))throw Error();
      const items=[];
      for(const row of list){
        const post=row.tweet||row, text=post.text||post.full_text||'';
        const tags=post.ticker?[post.ticker]:String(text).match(/\$[A-Za-z]{1,6}\b/g)||[];
        tags.forEach(ticker=>items.push({...post,ticker,text}));
        if(items.length>=1000)break;
      }
      addRecords(items.slice(0,1000));
    }catch{toast('Could not read the file. Check the export format.')}
  };
}


function downloadCSV(kind){
  const subset=kind==='year'?[findYear()]:years;
  const chosen=keys();
  const rows=kind==='daily'?
    [['date',...chosen.map(label)],...metrics.picks.dates.map((d,i)=>[d,...chosen.map(t=>run(t).values[i].toFixed(4))])]:
    kind==='annual'?
    [['year','ending_date','trading_cost_usd',...chosen.map(k=>label(k)+' return')],...years.map((y,i)=>[y.year,y.dates.at(-1),metrics.picks.costs[i].toFixed(2),...chosen.map(k=>(run(k).annual[i]*100).toFixed(4)+'%')])]:
    [['year','signal','trade','end','rank','ticker','name','sector','score','weight','gross_return'],...subset.flatMap(y=>y.picks.map((t,i)=>[y.year,y.signal,y.dates[0],y.dates.at(-1),i+1,t,y.rows[t].name,y.rows[t].sector,y.rows[t].rank,(100/y.picks.length).toFixed(5)+'%',((y.prices[t].at(-1)-1)*100).toFixed(5)+'%']))];
  const csv=rows.map(r=>r.map(v=>'"'+String(v).replaceAll('"','""')+'"').join(',')).join('\r\n');
  const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8;'})),a=document.createElement('a');
  a.href=url;a.download='strata-'+kind+'-'+(kind==='year'?pickYear:settings.start+'-'+settings.end)+'.csv';
  a.click();setTimeout(()=>URL.revokeObjectURL(url),5000);
  modal.close();
}
const scriptLoads = new Map();
function ensureStudy(key){
  if(scriptLoads.has(key))return scriptLoads.get(key);
  const request=new Promise((resolve,reject)=>{
    const el=document.createElement('script');
    el.src=key+'.js';
    el.onload=resolve;
    el.onerror=()=>{scriptLoads.delete(key);reject(new Error(key+' failed to load'))};
    document.head.appendChild(el);
  });
  scriptLoads.set(key,request);
  return request;
}
function render(){
  chartObserver?.disconnect();
  active=Object.hasOwn(nav,location.hash.slice(1))?location.hash.slice(1):'overview';
  document.title=nav[active]+' · Strata';
  $('nav').innerHTML=Object.entries(nav).map(([k,l])=>`<a href="#${k}" ${k===active?'aria-current="page"':''}>${l}</a>`).join('');
  $('#tools').innerHTML=`<span class="stamp"><i></i>Data through ${when(through)}</span><button class="btn" data-downloads>${icon('download',16)} Export</button>`;
  const screens={desk:'showDesk',frequency:'showFrequency',phase2:'showPhase2',phase5:'showPhase5',phase4:'showPhase4',phase3:'showPhase3',campaign:'renderCampaign'};
  if(screens[active]&&!window[screens[active]]){
    const route=active;
    $('#tools').replaceChildren();
    $('#main').innerHTML='<p class="muted">Loading '+nav[active]+'…</p>';
    ensureStudy(route).then(()=>{
      if(!window[screens[route]])throw new Error('Study unavailable');
      if(active===route)render();
    }).catch(()=>{
      if(active===route)$('#main').innerHTML='<p>Study unavailable. Reload to retry or use the offline dashboard.</p>';
    });
    return;
  }
  if(active==='desk'){
    $('#tools').innerHTML='<span class="stamp">Simulated portfolios · 2027</span>';
    window.showDesk($('#main'));
    return;
  }
  if(active==='paper'){
    $('#tools').innerHTML='<span class="stamp">Paper portfolios · 2027</span>';
    window.showForward27($('#main'));
    return;
  }
  if(active==='phase2'){
    $('#tools').innerHTML='<span class="stamp">Research only · 2011–2025</span>';
    window.showPhase2($('#main'));
    return;
  }
  if(active==='phase5'){
    $('#tools').innerHTML='<span class="stamp">Historical research · 2011–2025</span>';
    window.showPhase5($('#main'));
    return;
  }
  if(active==='phase4'){
    $('#tools').innerHTML='<span class="stamp">Historical research · 2011–2025</span>';
    window.showPhase4($('#main'));
    return;
  }
  if(active==='phase3'){
    $('#tools').innerHTML='<span class="stamp">Historical research · 2011–2025</span>';
    window.showPhase3($('#main'));
    return;
  }
  if(active==='frequency'){
    $('#tools').innerHTML='<span class="stamp">Research only · 2011–2025</span>';
    window.showFrequency($('#main'));
    return;
  }
  if(active==='campaign'){
    $('#tools').innerHTML='<span class="stamp"><i></i>Research only · 2021–2025</span>';
    window.renderCampaign($('#main'));
    return;
  }
  if(active==='lab'||active==='training'||active==='targets'){
    $('#tools [data-downloads]').remove();
    window.renderLab($('#main'),active==='targets'?targets:active==='training'?reviewed:research);
    return;
  }
  $('#main').innerHTML=({overview,picks:picksPage,feed:feedPage,methodology:methods})[active]();
  if(active==='overview'){
    legend(); draw();
    chartObserver=new ResizeObserver(draw);chartObserver.observe($('#chart'));
  }
  if(active==='feed'){
    feedList();$('#query').oninput=feedList;
  }
}
function route(page){
  modal.close();
  if(page===active){render();scrollTo(0,0)}else location.hash=page;
}
window.onhashchange=()=>{modal.close();render();window.scrollTo(0,0)};
document.addEventListener('change',e=>{
  if(!e.target.matches('.year-select select'))return;
  pickYear=+e.target.value;
  if(active==='overview')$('#top').innerHTML=topPicks();else render();
});
document.addEventListener('click',e=>{
  const el=e.target.closest('button,tr[data-stock]');
  if(!el)return;
  const a=el.dataset;
  if('tip'in a)popup(esc(a.label),`<p>${esc(a.tip)}</p><button class="btn wide" data-dismiss>Got it</button>`);
  if('dismiss'in a)modal.close();
  if('downloads'in a)popup('Export results',`<p>Download CSV files for the ${period()} simulation with ${amount(settings.capital)} starting capital and ${settings.bps} basis points per dollar traded.</p><div class="choices">${[['daily','Daily account values'],['annual','Annual returns'],['picks','Annual picks and weights']].map(([k,l])=>`<button data-export="${k}">${l} ${icon('download')}</button>`).join('')}</div>`);
  if('export'in a)downloadCSV(a.export);
  if('period'in a)choosePeriod();
  if('compare'in a)compareDialog();
  if('sim'in a)simulateDialog();
  if('default'in a){
    const f=$('#run').elements;f.capital.value=10000;f.bps.value=10;f.start.value=data.split;f.end.value=data.testEnd;
  }
  if(a.range||a.backtest){
    if(active==='methodology'){settings.capital=10000;settings.bps=10;setExtra(null);visible=new Set(['picks','SPY','QQQ'])}
    const [start,end]=(a.range||a.backtest+'-'+a.backtest).split('-').map(Number);
    Object.assign(settings,{start,end});pickYear=end;
    if(a.backtest)visible=new Set(['picks','SPY','leaders']);
    else visible.add('picks');
    update();route('overview');
  }
  if(a.line){
    if(visible.has(a.line)){
      if(visible.size===1){toast('Keep at least one series visible.');return}
      visible.delete(a.line);
    }else visible.add(a.line);
    legend();draw();
  }
  if(a.chart){chartMode=a.chart;render()}
  if(a.comparison){compareMode=a.comparison;$('#comparison').innerHTML=comparison()}
  if(a.stock)detail(a.stock);
  if(a.year){pickYear=+a.year;route('picks')}
  if(a.sort){desc=sortBy===a.sort?!desc:true;sortBy=a.sort;render()}
  if('add'in a)addDialog();
  if('remove'in a){
    saved.splice(+a.remove,1);
    try{localStorage.setItem('strata-items',JSON.stringify(saved))}catch{toast('Storage unavailable.')}
    feedList();
  }
  if(a.feed){feedMode=a.feed;const q=$('#query').value;render();$('#query').value=q;feedList()}
  if(a.research){
    feedMode='all';route('feed');
    const search=()=>{$('#query').value=a.research;feedList()};
    if(active==='feed')search();else window.addEventListener('hashchange',search,{once:true});
  }
});
(async function init(){
  try{
    [data,feed,research,finbert,reviewed,targets]=window.STRATA||await Promise.all(['results.json','news.json','lab.json','finbert.json','walk.json','targets.json'].map(p=>fetch(p).then(r=>r.json())));
    latest=data.years.at(-1).year;through=data.years.at(-1).dates.at(-1);
    settings.bps=data.bps;loadSaved();update();render();
  }catch(e){
    console.error(e);
    $('#main').innerHTML='<p>Results unavailable. Run build.py and serve the web folder over HTTP, or use the bundled offline dashboard.</p>';
  }
})();

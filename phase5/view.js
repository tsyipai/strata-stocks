/* Historical trial accounts only. No changes to the paper experiment or its settings. */
window.renderPhase5 = function renderPhase5(container, payload) {
  const host=document.createElement('div');
  container.replaceChildren(host);
  const root=host.attachShadow({mode:'open'});
  const el=id=>root.getElementById(id);
  const {trials,controls,dates,spy,qqq,reviews}=payload;
  const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const cash=(v,d=0)=>Number.isFinite(v)?v.toLocaleString('en-US',{style:'currency',currency:'USD',maximumFractionDigits:d,minimumFractionDigits:d}):'—';
  const dec=(v,d=2)=>Number.isFinite(v)?v.toFixed(d):'—';
  const pct=(v,signed=true,d=2,unit='%')=>!Number.isFinite(v)?'—':
    (Math.abs(v)*100<.5*10**-d?'':v<0?'−':signed?'+':'')+(Math.abs(v)*100).toFixed(d)+unit;
  const rate=v=>pct(v,false,1);
  const gain=(v,u='%')=>'<span class="'+(v<0?'loss':v>0?'gain':'')+'">'+pct(v,true,2,u)+'</span>';
  const gap=(a,b)=>gain(a-b,' pp');
  const date=d=>new Date(d).toLocaleDateString('en-US',{month:'short',day:'numeric',year:'numeric',timeZone:'UTC'});
  const {names,policies}=payload;
  const reserve=p=>p.security?.startsWith('ETF:')||['BIL','SHY','IEF','TLT','GLD'].includes(p.ticker);
  const allocation=picks=>{
    let stocks=0,funds=0;
    for(const p of picks){if(reserve(p))funds+=p.weight;else stocks+=p.weight}
    return [stocks,funds,Math.max(0,1-stocks-funds)];
  };
  const mix=([stocks,funds,free])=>{
    const parts=[['Stocks',stocks,'#2b60e3'],['Reserve ETFs',funds,'#06987d'],['Cash',free,'#a1b0c8']];
    return '<div class="mix" aria-hidden="true">'+parts.map(([,size,color])=>'<i style="width:'+size*100+'%;background:'+color+'"></i>').join('')+'</div>'+
      '<div class="line breakdown">'+parts.map(([name,size,color])=>'<span><i style="background:'+color+'"></i>'+name+' <strong>'+rate(size)+'</strong></span>').join('')+'</div>';
  };
  const beatsGoal=s=>s.cagr>=.18&&s.sharpe>1&&s.drawdown>-.25&&s.wins/15>.65&&s.stress>s.spy;
  const converted=total=>Math.pow(1+total,1/15)-1;
  const spans=['2011–2015','2016–2020','2021–2025'];
  // Annualized returns over disjoint slices of the same observed period.
  const segment=(a,start,k='net')=>a.slice(start,start+5).reduce((v,x)=>v*(1+x[k]),1)**.2-1;
  const periods=t=>[0,5,10].map((start,j)=>{
    const a=t.output.annual, c=control(t).annual;
    const net=segment(a,start),spyRate=segment(a,start,'spy');
    return {j,net,spy:spyRate,qqq:segment(a,start,'qqq'),control:segment(c,start),gap:net-spyRate,
      wins:a.slice(start,start+5).filter(row=>row.net>row.spy).length};
  });
  const controlName=key=>names[key]||key.replace(/_/g,' ');
  const control=t=>controls[t.control].output;
  const delta=t=>t.output.summary.cagr-control(t).summary.cagr;
  const option=(key,s)=>'<option value="'+esc(key)+'">'+esc(s)+'</option>';
  const table=(heads,rows,caption)=>'<div class="scroll" tabindex="0" role="region" aria-label="'+esc(caption)+'"><table><thead><tr>'+
    heads.map(h=>'<th scope="col">'+esc(h)+'</th>').join('')+'</tr></thead><tbody>'+
    rows.map(row=>'<tr>'+row.map(cell=>'<td>'+cell+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
  const icon=(path,size=16)=>'<svg aria-hidden="true" width="'+size+'" height="'+size+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="'+path+'"/></svg>';
  const arrow=next=>icon(next?'m9 6 6 6-6 6':'m15 6-6 6 6 6',18);
  const ready=trials.filter(t=>t.output?.nav?.length&&controls[t.control]?.output);
  for(const t of ready)t.output.summary.minPeriodGap=Math.min(...periods(t).map(x=>x.gap));
  if(!ready.length){
    root.innerHTML='<p role="status">No completed trial accounts are available. The 2027 paper experiment remains frozen.</p>';
    return;
  }
  root.innerHTML=`<style>
    :host{display:block;font:14px/1.5 Inter,Arial,sans-serif;font-variant-numeric:tabular-nums;color:#14223b;--blue:#2458de;--muted:#556882;--line:#e1e7f1;--soft:#f5f8fc}
    *{box-sizing:border-box;min-width:0}h1,h2,h3,p{margin:0}h1,h2,h3,b,strong{font-weight:645;letter-spacing:-.025em}
    h1{font-size:clamp(25px,3vw,30px);letter-spacing:-.04em;line-height:1.28}h2{font-size:20px;line-height:1.32}h3{font-size:16px}
    p{line-height:1.6;color:var(--muted);overflow-wrap:anywhere}p+p{margin-top:7px}small,.sub{font-size:12.5px;color:var(--muted)}strong{color:#152542}
    button,select,input{font:inherit;color:inherit;border:none;background:none;padding:0;line-height:1.45}
    button,summary,select{cursor:pointer}button:hover{color:var(--blue)}button:disabled{opacity:.4;cursor:default}
    :focus-visible{outline:3px solid #78a1ff;outline-offset:2px}svg{display:block;flex:none}
    .row,.line,.badge,.tag,.legend button,.choose{display:flex;align-items:center;gap:9px}
    .row{justify-content:space-between;flex-wrap:wrap}.line{flex-wrap:wrap}.gain{color:#00785e}.loss{color:#b93648}
    .heading{padding:26px 0 21px;gap:13px}.heading p,.card p.intro{margin-top:5px}
    .badge,.tag{font-size:12px;color:#2053c5;font-weight:590;background:#edf3ff;padding:4px 8px;border-radius:6px;gap:6px}
    .badge{background:#fff;border:1px solid #d9e2f3;border-radius:9px;font-size:13px;padding:9px 13px;color:#3b547b}
    .card{border-radius:15px;border:1px solid var(--line);background:white;box-shadow:0 2px 5px #16295204;overflow:hidden}
    .dashboard{display:grid;grid-template-columns:minmax(280px,29%) minmax(0,1fr);gap:18px;align-items:stretch}
    aside{display:flex;flex-direction:column}.filters{padding:16px;display:grid;gap:10px}.filters h2{font-size:17px}
    input,select,.choose{background:white;border:1px solid #d7e0ed;border-radius:8px;font-size:13px;font-weight:520;padding:9px 10px;color:#233a59;min-height:39px}
    select:hover,input:hover,.choose:hover{border-color:#9fb5df}.find{position:relative}.find svg{position:absolute;left:11px;top:11px;color:var(--muted)}
    .find input{width:100%;padding-left:34px;font-weight:430}.controls{display:grid;grid-template-columns:1fr 1fr;gap:8px}
    .controls select{width:100%;font-size:12.5px;padding-inline:7px}
    .listhead{padding:8px 16px;border-block:1px solid var(--line);background:var(--soft);font-size:12px;color:var(--muted);font-weight:550}
    #list{height:0;flex:1 1 0px;contain:size;overflow:auto;scrollbar-width:thin;scrollbar-color:#c9d5e9 transparent}
    #list button{display:grid;grid-template-columns:1fr auto;width:100%;gap:2px 8px;align-items:center;text-align:left;padding:13px 16px;border-bottom:1px solid #edf1f7}
    #list button:focus-visible{outline-offset:-3px}#list button:hover{background:#f5f8ff}
    #list button[aria-pressed=true]{background:#edf3ff;box-shadow:inset 3px 0 var(--blue);color:#174ac9}
    #list b{font-size:13.5px;line-height:1.4;overflow-wrap:anywhere;font-weight:585}
    #list small{grid-column:1/-1}#list span{font-size:13px;font-weight:580}
    .choose{display:none;width:100%;justify-content:space-between}.empty{padding:20px}
    .plotcard,.detail{padding:clamp(17px,2vw,25px)}.plotcard h2{margin-top:8px;font-size:clamp(20px,2vw,24px)}
    .plotcard .intro{min-height:30px}.arrows{display:flex;gap:5px}.arrows button{padding:6px;border:1px solid var(--line);border-radius:7px}
    .metrics{display:grid;grid-template-columns:1.2fr repeat(3,1fr);gap:14px;margin:17px 0 20px;border-top:1px solid var(--line);padding-top:16px}
    .metric small{font-size:12.5px;color:var(--muted)}.metric b{display:block;font-size:clamp(18px,1.8vw,25px);margin-top:1px;letter-spacing:-.04em}
    .switch{display:flex;gap:2px;background:#eff3fa;border-radius:9px;padding:3px}.switch button{font-size:12.5px;color:#49617e;font-weight:540;border-radius:6px;padding:6px 10px}
    .switch button[aria-pressed=true]{background:white;box-shadow:0 1px 4px #142c501f;color:#174bc6}
    .legend{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin:15px 0 8px}
    .legend button{font-size:12px;font-weight:550;color:var(--muted);gap:6px}
    .legend i{display:inline-block;width:15px;height:3px;border-radius:1px}.legend b{display:block;margin:2px 0 0 21px;font-size:15px}
    .legend button[aria-pressed=false]{text-decoration:line-through}.legend button[aria-pressed=false]+b{color:#75839d}
    #plot{height:242px;touch-action:pan-y;cursor:crosshair;position:relative}
    #plot svg{width:100%;height:100%;overflow:visible}#plot text{font:11px Inter,Arial,sans-serif;fill:#637792}
    #chartDate{font-weight:540;color:#344d74}.caption{border-top:1px solid var(--line);padding-top:13px;margin-top:9px}
    .detail{margin-top:18px}.sections{display:flex;gap:clamp(12px,3vw,32px);border-bottom:1px solid var(--line);margin-bottom:20px;flex-wrap:wrap;row-gap:6px}
    .sections button{color:var(--muted);padding:2px 0 13px;border-bottom:3px solid transparent;font-size:14px;font-weight:550}
    .sections button[aria-pressed=true]{color:var(--blue);border-color:var(--blue)}
    .twocol{display:grid;grid-template-columns:1fr 1fr;gap:28px}.twocol p{font-size:13px}
    .twocol h3,.detail h2{margin-bottom:7px}.note{background:#f2f6fe;border-radius:10px;padding:14px 16px;font-size:13px;margin-top:16px}
    .fact{padding-block:9px;border-bottom:1px solid #edf1f7;font-size:13px;color:var(--muted)}.fact b{color:#172743;font-weight:585}
    .scroll{overflow:auto;margin-top:14px;padding-bottom:3px;max-height:500px}
    table{width:100%;text-align:right;font-size:13px;border-spacing:0;white-space:nowrap}
    td,th{padding:11px 13px;border-bottom:1px solid #e9eef6}th{background:#f4f7fc;position:sticky;top:0;color:var(--muted);font-size:12px;font-weight:560;z-index:1}
    td:first-child,th:first-child{text-align:left;position:sticky;left:0;background:white;font-weight:580}
    th:first-child{z-index:2;background:#f4f7fc}tr:last-child td{border:none}
    #content .row + .row{margin-top:12px}#content .line select{max-width:100%}
    .timeline{margin-top:14px}.timeline details{border-top:1px solid var(--line);padding-block:13px}
    summary{font-size:14px;font-weight:580}.timeline p{margin:8px 16px 0}.spaced{margin-top:18px}
    .exits{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(240px,100%),1fr));gap:8px;margin:10px 0 14px}
    .exit{border:1px solid var(--line);border-radius:8px;padding:9px 12px;font-size:13px;color:#50637e}.exit b{margin-right:8px;color:#14223b}
    .foot{font-size:12.5px;margin:16px 0 25px}.warning{color:#945416}.textbtn{color:#2159d4;font-weight:570;padding:3px 0}
    @media(max-width:1050px){.dashboard{grid-template-columns:260px 1fr;gap:13px}.filters{padding:13px}.metrics{gap:8px}.metric small{font-size:12px}.plotcard{padding:16px}.metric b{font-size:18px}.legend b{font-size:14px}}
    @media(max-width:890px){.dashboard{grid-template-columns:1fr}.choose{display:flex}.explorer{display:none}.explorer.open{display:flex}.filters{grid-template-columns:1fr 1fr}.filters>.row{grid-column:1/-1}#list{height:270px;flex:none}.metrics{gap:13px}.metric b{font-size:21px}.twocol{grid-template-columns:1fr;gap:24px}}
    @media(max-width:600px){.heading{padding:19px 0 15px}.badge{font-size:12px;padding:6px 10px}.heading p{font-size:13px}.filters{grid-template-columns:1fr}.metrics,.legend{grid-template-columns:1fr 1fr}.metrics{margin:12px 0 15px;padding-top:12px}.plotcard h2{font-size:21px}.plotcard .intro{min-height:0;font-size:13px}.legend{gap:7px;margin-top:13px}.legend button{min-height:22px}.legend b{margin-top:0}.sections{display:grid;grid-template-columns:1fr 1fr;gap:5px}.sections button{padding:8px 0;font-size:13px}.detail{padding:14px}.detail h2{font-size:18px}#plot{height:204px}.fact{font-size:12.5px}.switch button{padding:6px 9px}}
    .mix{display:flex;height:11px;border-radius:4px;margin:11px 0;overflow:hidden}.mix i{height:100%}
    .breakdown{font-size:12.5px;color:var(--muted);gap:7px 15px}.breakdown i{display:inline-block;width:8px;height:8px;border-radius:2px;margin-right:6px}
    .breakdown strong{margin-left:3px}.highlight{color:#174ac9;background:#eff5ff}.highlight td:first-child{background:inherit}
    .footnote{margin-top:10px;font-size:12.5px}.smallcaps{font-size:12px;color:#3d5e98;font-weight:580}
    .secondary{font-weight:540;font-size:12px;color:#2557ca;padding:5px 9px;border:1px solid #cfdbf3;border-radius:7px}
    td:first-child,th:first-child{max-width:clamp(112px,34vw,340px);white-space:normal}
    .compares td:first-child{font-weight:540}.compares .textbtn{text-align:left}
    .checks{display:grid;grid-template-columns:1.15fr repeat(5,1fr);padding:12px 0}
    .checks>*{padding:3px clamp(10px,1.7vw,23px);text-align:left;border-left:1px solid var(--line)}
    .checks>div{align-self:center;border:none}.checks b{font-size:21px;display:block;line-height:1.4}
    .checks em{font-size:12px;font-weight:430;font-style:normal;color:var(--muted)}
    .checks span,.checks i{display:block;background:#eaf0f6;border-radius:3px;height:4px;margin-top:4px}
    .checks i{background:#1a9383}.checks button:hover,.checks button[aria-pressed=true]{background:#f3f7ff;color:#164fc4}
    .explain{margin:9px 2px 17px;font-size:12px}
    @media(max-width:800px){.checks{grid-template-columns:repeat(3,1fr);row-gap:14px}.checks>*{padding:2px 10px}.checks b{font-size:19px}.checks small{line-height:1.2;display:block;font-size:12px}}
    @media(max-width:420px){.checks{grid-template-columns:repeat(2,1fr)}.checks>div h3{font-size:14px}}
    #range{flex-wrap:wrap;gap:3px}
    .phases{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:14px 0 18px}
    .phases button{border:1px solid var(--line);padding:13px 15px;text-align:left;border-radius:10px}
    .phases button:hover,.phases button[aria-pressed=true]{background:#f2f6fe;border-color:#a4b9ed}
    .phases header{font-weight:620;display:flex;align-items:center;justify-content:space-between}
    .phases header b{font-size:17px}
    .phases .line{font-size:12px;color:var(--muted);margin-top:8px}
    .phases .bar{height:7px;background:#eef2f8;position:relative;margin-top:14px;border-radius:2px}
    .phases .bar i{position:absolute;height:100%;border-radius:2px}
    .phases .bar:after{content:"";position:absolute;left:50%;top:-2px;bottom:-2px;width:1px;background:#6b7e9c}
    .bars{height:68px;display:grid;grid-template-columns:repeat(15,1fr);gap:5px;background:linear-gradient(#fff 49%,#b8c3d6 49% 51%,#fff 51%);margin:6px 0 8px}
    .bars button{position:relative}.bars span{position:absolute;width:100%;left:0;border-radius:3px}
    .bars button:hover span{opacity:.65}
    .bars button:focus-visible{outline-offset:0}
    .trade-note{margin-top:12px;padding:12px 14px;background:#f2f6fc;border-radius:8px;font-size:13px}
    .trade-note b{margin-right:4px}
    @media(max-width:890px){.phases{grid-template-columns:1fr;gap:8px}.phases button{padding:10px 12px}.phases .bar{margin-top:7px}}
    @media(max-width:420px){#range{display:grid;grid-template-columns:1fr 1fr;width:100%}#range button{min-height:33px}}
  </style>
  <div class="heading row">
    <div><h1>Signals &amp; portfolio tests</h1><p>${ready.length} historical experiments · 2011–2025 · Up to 20 stocks and ETFs per year</p></div>
    <span class="badge">${icon('M7 10V7a5 5 0 0 1 10 0v3M6 10h12a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2M12 14v3')} Historical study · Phase 5</span>
  </div>
  <div id="gauntlet"></div>
  <div class="dashboard">
    <button class="choose" id="choose" aria-controls="explorer" aria-expanded="false"></button>
    <aside class="card explorer" id="explorer" aria-label="Browse strategy trials">
      <div class="filters">
        <div class="row"><h2>Experiments</h2><small id="count" aria-live="polite"></small></div>
        <div class="find">${icon('M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0m-2 5.5 5 5')}
          <input type="search" id="search" aria-label="Search by trial number or keyword" placeholder="Search trials" autocomplete="off"></div>
        <div class="controls">
          <select id="group" aria-label="Filter by research group">${option('','All groups')}${[...new Set(ready.map(t=>t.group))].map(g=>option(g,g)).join('')}</select>
          <select id="sort" aria-label="Sort trials"><option value="worstGap">Stress rank</option><option value="omit">Exclusions</option><option value="redistributed">Reallocated</option><option value="stressCagr">High costs</option><option value="zeroCagr">Write-offs</option><option value="omitStress">Both stresses</option><option value="minPeriodGap">Weakest period</option><option value="id">Trial no.</option><option value="delta">vs. control</option><option value="cagr">CAGR</option><option value="drawdown">Drawdown</option><option value="ddgap">Drawdown gap</option><option value="sharpe">Sharpe</option><option value="recent">Last 5 years</option></select>
        </div>
      </div>
      <div class="row listhead"><span>Trial · Group</span><span id="sortLabel"></span></div>
      <div id="list"></div>
    </aside>
    <section class="card plotcard" aria-label="Selected strategy">
      <div class="row"><div class="line" id="identity"></div>
        <div class="arrows"><button id="prev" aria-label="Previous trial">${arrow(false)}</button><button id="next" aria-label="Next trial">${arrow(true)}</button></div>
      </div>
      <h2 id="title" aria-live="polite"></h2><p class="intro" id="hypothesis"></p>
      <div id="metrics" class="metrics"></div>
      <div class="row"><h3>Growth of $10,000</h3><div id="range" class="switch" role="group" aria-label="Chart period">
        <button data-years="15" aria-pressed="true">15 years</button>
        <button data-years="early" aria-pressed="false">2011–15</button>
        <button data-years="middle" aria-pressed="false">2016–20</button>
        <button data-years="5" aria-pressed="false">2021–25</button></div>
      </div>
      <div class="legend" id="legend"></div>
      <div id="plot" role="slider" tabindex="0" aria-label="Account value by date" aria-valuemin="0" aria-describedby="chartHelp"></div>
      <div class="row sub"><span id="chartDate"></span><span id="chartHelp">Move across the chart or use ← →</span></div>
      <p class="caption sub" id="caption"></p>
    </section>
  </div>
  <section class="card detail" aria-label="Trial analysis">
    <div class="sections" id="sections" role="group" aria-label="Analysis view">
      <button data-view="stress" aria-pressed="true">Stress tests</button>
      <button data-view="evidence" aria-pressed="false">Evidence &amp; risk</button>
      <button data-view="compare" aria-pressed="false">Compare controls</button>
      <button data-view="yearly" aria-pressed="false">By year</button>
      <button data-view="trades" aria-pressed="false">Trades &amp; weights</button>
      <button data-view="journal" aria-pressed="false">Research notes (${reviews.length})</button>
      <button id="download" style="color:var(--blue);margin-left:auto">Export results ↓</button>
    </div>
    <div id="content"></div>
  </section>
  <p class="foot">Simulated results include 0.10% per side. Orders execute at the following session’s close. A portfolio can select up to 20 distinct securities each year, including ETFs. Historical research carries selection bias and can’t establish future returns.</p>`;

  let trial=ready[0], filtered=[], range='15', view='stress', tradeYear=2025;
  let lines=[], offset=0, cursor=0, left=0, width=0, x,y;
  const visible=[true,true,true,true];
  const colors=['#295fee','#9272ce','#0ba48b','#ef9c28'];
  const titles=['Trial','Control','SPY','QQQ'];
  const press=(node,on)=>node.setAttribute('aria-pressed',String(on));
  const metric=(heading,value)=>'<div class="metric"><small>'+heading+'</small><b>'+value+'</b></div>';
  const fact=(heading,value)=>'<div class="row fact"><span>'+heading+'</span><b>'+value+'</b></div>';
  const plot=el('plot');
  el('legend').innerHTML=titles.map((s,i)=>`<div><button data-line="${i}" aria-pressed="true" aria-label="Show ${s}"><i style="background:${colors[i]}"></i>${s}</button><b id="v${i}"></b></div>`).join('');
  function inspect(i){
    cursor=Math.max(0,Math.min(lines[0].length-1,i));
    const when=date(dates[offset+cursor]);
    el('chartDate').textContent=when;
    plot.setAttribute('aria-valuenow', cursor);
    plot.setAttribute('aria-valuetext',when+', '+lines.map((data,j)=>titles[j]+' '+cash(data[cursor])).join(', '));
    lines.forEach((data,j)=>el('v'+j).textContent=cash(data[cursor]));
    if(!el('cursor'))return;
    el('cursor').setAttribute('transform','translate('+x(cursor)+' 0)');
    lines.forEach((data,j)=>el('point'+j)?.setAttribute('cy',y(data[cursor])));
  }
  function draw(){
    const w=plot.clientWidth,h=plot.clientHeight;
    if(!w||!h||!lines.length)return;
    const last=lines[0].length-1;
    let top=10000;
    lines.forEach((data,j)=>{if(visible[j])for(const n of data)top=Math.max(top,n)});
    const granularity=10**Math.floor(Math.log10(top/4));
    const step=Math.ceil(top/4/granularity*2)*granularity/2;
    left=step>=250000?62:49; width=w-left-10;
    x=i=>left+width*i/last;
    y=v=>h-29-(h-43)*v/(step*4);
    const compact=v=>v>=1e6?'$'+ +(v/1e6).toFixed(2)+'m':v>=1000?'$'+v/1000+'k':cash(v);
    let svg=`<svg aria-hidden="true" viewBox="0 0 ${w} ${h}"><defs><linearGradient id="blueTint" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#3168f5" stop-opacity=".15"/><stop offset="1" stop-color="#3168f5" stop-opacity=".015"/></linearGradient></defs>`;
    for(let i=0;i<=4;i++){
      const yy=y(i*step);
      svg+=`<path d="M${left} ${yy}h${width}" stroke="#e4ebf4" stroke-dasharray="${i?'3 4':'none'}"/><text text-anchor="end" x="${left-8}" y="${yy+4}">${compact(i*step)}</text>`;
    }
    const slots=width>395?5:3;
    for(let i=0;i<=slots;i++){
      const ix=Math.round(i*last/slots);
      const year=dates[offset+ix].slice(0,4);
      svg+=`<text x="${x(ix)}" y="${h-6}" text-anchor="${i===slots?'end':i===0?'start':'middle'}">${year}</text>`;
    }
    for(const j of [3,2,1,0]){
      if(!visible[j])continue;
      const d='M'+lines[j].map((v,i)=>x(i).toFixed(2)+','+y(v).toFixed(2)).join('L');
      if(!j)svg+=`<path d="${d}V${y(0)}H${left}Z" fill="url(#blueTint)"/>`;
      svg+=`<path d="${d}" stroke="${colors[j]}" fill="none" stroke-linejoin="round" stroke-width="${j?1.55:2.15}" ${j===1?'stroke-dasharray="5 3"':''}/>`;
    }
    svg+=`<g id="cursor"><path d="M0 10V${y(0)}" stroke="#9aadca" stroke-dasharray="3 3"/>`;
    for(const j of [3,2,1,0])if(visible[j])svg+=`<circle id="point${j}" r="4" fill="${colors[j]}" stroke="white" stroke-width="1.6"/>`;
    plot.innerHTML=svg+'</g></svg>';
    inspect(cursor);
  }
  const hover=e=>{if(width>0)inspect(Math.round((e.clientX-plot.getBoundingClientRect().left-left)/width*(lines[0].length-1)))};
  plot.onpointermove=plot.onpointerdown=hover;
  plot.onpointerleave=e=>{if(e.pointerType==='mouse')inspect(lines[0].length-1)};
  plot.onkeydown=e=>{
    const step=e.shiftKey?21:1;
    const i={Home:0,End:lines[0].length-1,ArrowLeft:cursor-step,ArrowRight:cursor+step,ArrowUp:cursor+step,ArrowDown:cursor-step}[e.key];
    if(typeof i==='number'){e.preventDefault();inspect(i)}
  };
  el('legend').onclick=e=>{
    const b=e.target.closest('button');if(!b)return;
    const j=+b.dataset.line;
    if(visible[j]&&visible.filter(Boolean).length===1)return;
    visible[j]=!visible[j];press(b,visible[j]);draw();
  };

  function renderPeriod(){
    const slot=['early','middle','5'].indexOf(range),years=range==='15'?15:5;
    offset=slot<=0?0:dates.findIndex(d=>d.slice(0,4)===String(2011+5*slot))-1;
    const limit=slot<0||slot===2?dates.length:dates.findIndex(d=>d.slice(0,4)===String(2016+5*slot));
    const span=slot<0?'2011–2025':spans[slot];
    lines=[trial.output.nav,control(trial).nav,spy,qqq].map(series=>series.slice(offset,limit).map(v=>v*10000/series[offset]));
    cursor=lines[0].length-1;
    plot.setAttribute('aria-valuemax',cursor);
    const annualized=lines.map(s=>(s.at(-1)/10000)**(1/years)-1);
    const s=trial.output.summary;
    let peak=10000,drawdown=0;
    lines[0].forEach(v=>{peak=Math.max(peak,v);drawdown=Math.min(drawdown,v/peak-1)});
    el('metrics').innerHTML=metric('Ending balance',cash(lines[0].at(-1)))+
      metric('Annualized',gain(years===15?s.cagr:annualized[0]))+
      metric('vs. control',gap(annualized[0],annualized[1]))+
      metric('Max drawdown',gain(years===15?s.drawdown:drawdown));
    el('caption').innerHTML='<strong>'+span+'</strong> · Control · '+esc(controlName(trial.control))+
      '. The gap is in percentage points per year.'+
      (slot>=0?' The stress rank uses all 15 years.':'');
    el('range').querySelectorAll('button').forEach(b=>press(b,b.dataset.years===range));
    root.querySelectorAll('[data-period]').forEach(b=>press(b,b.dataset.period===range));
    draw();
  }
  el('range').onclick=e=>{if(e.target.dataset.years){range=e.target.dataset.years;renderPeriod()}};
  const content=el('content');
  const sortTitles={minPeriodGap:'5y low vs. SPY',zeroCagr:'Write-offs',omitStress:'Both stresses',worstGap:'Worst gap',omit:'Excl. CAGR',redistributed:'Alt. CAGR',stressCagr:'0.5% cost',id:'15y CAGR',ddgap:'DD gap',delta:'CAGR gap',recent:'5y return',drawdown:'Drawdown',cagr:'15y CAGR',sharpe:'Sharpe'};
  const filteredNumber=(t,k)=>k==='delta'?delta(t):k==='ddgap'?t.output.summary.drawdown-control(t).summary.drawdown:t.output.summary[k==='id'?'cagr':k];
  function filter(){
    const group=el('group').value, sort=el('sort').value;
    el('gauntlet').querySelectorAll('button').forEach(b=>press(b,b.dataset.stress===sort));
    const q=el('search').value.trim().toLowerCase();
    filtered=ready.filter(t=>(!group||t.group===group)&&
      ('#'+t.id+' '+t.title+' '+t.group+' '+t.hypothesis+' '+controlName(t.control)+' '+JSON.stringify(t.spec)).toLowerCase().includes(q)&&(!/^#?\d+$/.test(q)||Number(q.replace('#',''))===t.id));
    filtered.sort((a,b)=>sort==='worstGap'?a.output.summary.rank-b.output.summary.rank:(sort!=='id'&&filteredNumber(b,sort)-filteredNumber(a,sort))||a.id-b.id);
    el('count').textContent=filtered.length+' of '+trials.length;
    el('sortLabel').textContent=sortTitles[sort];
    el('list').innerHTML=filtered.map((t,i)=>{
      const n=filteredNumber(t,sort),v=sort==='sharpe'?dec(n):pct(n,true,2,['delta','ddgap','worstGap','minPeriodGap'].includes(sort)?' pp':'%');
      return `<button data-index="${i}" aria-pressed="false"><b>${esc(t.title)}</b><span>${v}</span><small>Rank ${t.output.summary.rank}  ·  #${esc(t.id)} · ${esc(t.group)}</small></button>`;
    }).join('')||'<p class="empty">No trials match. <button class="textbtn" id="reset">Clear filters</button></p>';
    el('list').scrollTop=0;
    selectTrial(filtered[0]||trial);
    if(!filtered.length)el('identity').insertAdjacentHTML('beforeend','<span class="sub">No matches · previous selection shown</span>');
  }
  function selectTrial(t){
    trial=t;
    const i=filtered.indexOf(t);
    el('list').querySelectorAll('button[data-index]').forEach(b=>press(b,+b.dataset.index===i));
    el('prev').disabled=i<=0;
    el('next').disabled=i<0||i===filtered.length-1;
    el('choose').innerHTML='<span>Browse trials · #'+esc(t.id)+' selected</span>'+icon('m6 9 6 6 6-6');
    const schedule={1:'Annual',2:'Semiannual',4:'Quarterly',12:'Monthly'};
    el('identity').innerHTML='<span class="tag">Rank '+t.output.summary.rank+' · Trial '+esc(t.id)+'</span><span class="sub">'+esc(t.group)+' · '+esc(schedule[t.spec.freq]||t.spec.freq)+' · '+t.spec.slots+' stock slots'+(t.spec.defense&&t.spec.defense!=='none'?' + ETF reserve':'')+'</span>';
    el('title').textContent=t.title;
    el('hypothesis').textContent=t.hypothesis;
    renderPeriod();
    showView(view);
  }
  function scrollList(){
    const selected=el('list').querySelector('[aria-pressed=true]');
    if(!selected)return;
    const bounds=el('list').getBoundingClientRect(), b=selected.getBoundingClientRect();
    el('list').scrollTop+=b.top<bounds.top?b.top-bounds.top:Math.max(0,b.bottom-bounds.bottom);
  }
  function browse(open){
    el('explorer').classList.toggle('open',open);
    el('choose').setAttribute('aria-expanded',String(open));
    if(open)scrollList();
  }
  el('choose').onclick=()=>browse(!el('explorer').classList.contains('open'));
  el('list').onclick=e=>{
    const b=e.target.closest('button');if(!b)return;
    if(b.id==='reset'){el('search').value=el('group').value='';filter();el('search').focus();return}
    selectTrial(filtered[+b.dataset.index]);
    if(el('choose').offsetWidth){browse(false);el('choose').focus()}
  };
  const move=step=>{selectTrial(filtered[filtered.indexOf(trial)+step]);scrollList()};
  el('prev').onclick=()=>move(-1);el('next').onclick=()=>move(1);
  el('group').onchange=el('sort').onchange=el('search').oninput=filter;
  el('download').onclick=()=>download(payload.csv,'strata-250-trials.csv');
  function download(csv,name){
    const file=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));
    const a=document.createElement('a');
    a.href=file;a.download=name;a.click();
    setTimeout(()=>URL.revokeObjectURL(file),5000);
  };

  /* Scenario details */
  function forecast(f){
    if(!f)return '';
    const description={
      baseline:'Logistic regression using price and financial statement variables.',
      enriched:'Logistic regression with news tone and insider disclosures added.',
      tree:'Boosted trees on the expanded set of price, financial, news and disclosure inputs.',
      equal:'Equal-weight average of the two regressions and the tree forecast.',
      stack:'Blend of the two regressions and boosted trees. Weights depend on earlier resolved forecasts.'
    };
    return '<h2>Forecast quality · '+esc(f.model.toUpperCase())+'</h2>'+
      '<p><strong>'+esc(f.target)+'</strong> '+esc(description[f.method])+
      ' Annual training uses resolved outcomes available by the cutoff. Trading decisions use the rank of each predicted probability.</p>'+
      '<div class="metrics">'+metric('Brier loss',dec(f.error,4))+metric('Training base rate loss',dec(f.baseline_error,4))+
        metric('Error reduction',gain(f.skill))+metric('2021–25 reduction',gain(f.recent_skill))+'</div>'+
      '<p class="foot spaced">Lower Brier loss means smaller squared probability errors. Positive reductions indicate improvement over the training event rate. '+
        f.paired.toLocaleString('en-US')+' scored observations · '+f.unavailable.toLocaleString('en-US')+
        ' missing outcomes · Mean calibration gap '+pct(f.calibration_error,false,2,' pp')+'. Forecast accuracy alone does not measure trading profit.</p>';
  }
  function evidence(){
    const s=trial.output.summary, c=control(trial).summary, t=trial;
    const p=v=>Number.isFinite(v)&&v<.0001?'&lt;0.0001':dec(v,4);
    const test=(v,adjusted)=>p(v)+' / '+p(adjusted);
    const high=ready.filter(r=>r.output.summary.total>spy.at(-1)/spy[0]-1).length;
    const highQ=ready.filter(r=>r.output.summary.total>qqq.at(-1)/qqq[0]-1).length;
    const targets=ready.filter(r=>beatsGoal(r.output.summary)).length;
    const better=ready.filter(r=>delta(r)>0).length;
    const significant=ready.filter(r=>r.holm<=.05).length;
    const supported=ready.filter(r=>r.holm<=.05&&r.controlHolm<=.05&&beatsGoal(r.output.summary)&&
      r.output.summary.worstGap>0&&!r.output.summary.unresolved).length;
    const events=t.output.reviews;
    const average=[0,0,0];
    for(const event of events)allocation(event.picks).forEach((w,i)=>average[i]+=w/events.length);
    content.innerHTML=forecast(t.forecast)+`<div class="twocol"><div>
      <h3>What changed over 15 years?</h3>
      <p>${esc(t.conclusion)}</p>
      <p class="note"><strong>Matched control · ${esc(controlName(t.control))}</strong><br>${esc(policies[t.control]||'')}</p>
      ${fact('Annualized return gap',gap(s.cagr,c.cagr))}
      ${fact('Drawdown improvement',gap(s.drawdown,c.drawdown))}
      ${fact('Calendar years beating SPY',esc(s.wins)+' / 15')}
      ${fact('Sharpe ratio · zero cash rate',dec(s.sharpe))}
      ${fact('2021–2025 total return',gain(s.recent))}
      ${fact('Control · 2021–2025',gain(c.recent))}
      ${fact('SPY · 2021–2025',gain(s.recentSpy))}
      ${fact('QQQ · 2021–2025',gain(s.recentQqq))}
      <h3 class="spaced">Strength of evidence</h3>
      ${fact('SPY · raw / Holm-adjusted p',test(t.p,t.holm))}
      ${fact('Control · raw / Holm-adjusted p',test(t.controlP,t.controlHolm))}
    </div><div>
      <h3>Trading risk &amp; cost</h3>
      <p>These annualized returns compare the same decisions under different assumptions. The write-off case gives unresolved positions zero value at the end of the holding period.</p>
      ${table(['Assumption','Trial','Control','Gap'],[['No fees','free'],['0.10% per side','total'],['0.50% per side','stress'],['Write-offs','zero']].map(([label,key])=>[label,gain(converted(s[key])),gain(converted(c[key])),gap(converted(s[key]),converted(c[key]))]),'Annualized returns by cost and loss assumptions')}
      ${fact('Unresolved holding periods',esc(s.unresolved))}
      ${fact('Total fees at 0.10% per side',cash(s.fees,2))}
      ${fact('Annual trading volume / equity',rate(s.turnover))}
      ${fact('Most names used in a year',esc(s.maxUsed)+' / 20')}
      <h3 class="spaced">Average allocation at reviews</h3>
      ${mix(average)}
      <p class="footnote">Each review has the same weight in this average. Uninvested cash earns zero. ETF reserves can gain or lose value.</p>
    </div></div>
    <p class="note">Across ${ready.length} trials, <strong>${high} beat SPY</strong>, <strong>${highQ} beat QQQ</strong> and <strong>${better} beat their controls</strong>. <strong>${targets} met all five goals</strong> of at least 18% annualized return, a Sharpe ratio above 1, less than 25% drawdown, beating SPY in over 65% of years and beating SPY at higher costs.</p>
    <p class="sub"><strong>${supported} of ${ready.length} passed the full historical screen.</strong> This requires both corrected tests, a positive worst stress gap, all five goals and zero unresolved marks. We test paired annual gaps over 32,768 sign combinations. Holm correction covers the 250 trials separately for each benchmark.</p>
    <p class="sub">${significant} of ${ready.length} trials cleared the 5% significance threshold against SPY after adjusting for multiple tests. Testing strategies on the same years can produce chance winners. The recent five years overlap the full sample. Missing or disputed prices can distort returns.</p>`;
  }

  function compare(){
    const summary=trial.output.summary;
    const controlSummary=control(trial).summary;
    const controlsSorted=Object.entries(controls).sort(([a],[b])=>Number(b===trial.control)-Number(a===trial.control));
    const row=(name,s)=>[name,gain(s.cagr),gain(s.drawdown),dec(s.sharpe),gain(s.recent),rate(s.exposure),rate(s.turnover)];
    const rows=[
      row('Trial '+trial.id+' · '+esc(trial.title),summary),
      ...controlsSorted.map(([key,c])=>row(esc(controlName(key))+(key===trial.control?' <span class="smallcaps"> · Matched</span>':''),c.output.summary))
    ];
    const members=ready.filter(t=>t.group===trial.group);
    const beats=members.filter(t=>delta(t)>0).length;
    const both=members.filter(t=>delta(t)>0&&t.output.summary.drawdown>control(t).summary.drawdown).length;
    const peers=[...members].sort((a,b)=>delta(b)-delta(a)).map(t=>{
      const s=t.output.summary,c=control(t).summary;
      return ['<button class="textbtn" data-jump="'+t.id+'">#'+t.id+' · '+esc(t.title)+'</button>',
        gain(s.cagr),gap(s.cagr,c.cagr),gain(s.drawdown),gap(s.drawdown,c.drawdown),
        gap(converted(s.stress),converted(c.stress))];
    });
    content.innerHTML=`<div class="compares"><h2>Trial ${trial.id} and its matched control</h2>
      <p><strong>${esc(controlName(trial.control))}.</strong> ${esc(policies[trial.control])}</p>
      <div class="metrics">
        ${metric('Annualized gap',gap(summary.cagr,controlSummary.cagr))}
        ${metric('Drawdown improvement',gap(summary.drawdown,controlSummary.drawdown))}
        ${metric('Sharpe change',dec(summary.sharpe-controlSummary.sharpe))}
        ${metric('Exposure change',gap(summary.exposure,controlSummary.exposure))}
      </div>
      ${table(['Account','Annualized','Drawdown','Sharpe','5y total','Invested','Turnover'],rows,'Selected trial and all control accounts')}
      <p class="footnote">The matched control was chosen before scoring. Other controls give context. Invested capital includes ETF reserves. Turnover counts both purchases and sales and can exceed 100% per year.</p>
      <h3 class="spaced">${esc(trial.group)} · ${members.length} trials</h3>
      <p>${beats} beat their controls on annualized return and ${both} also reduced drawdown. Select a trial to inspect the evidence. Positive drawdown differences mean shallower losses. The final column shows the annualized return gap at 0.50% per side.</p>
      ${table(['Trial','Annualized','Return gap','Drawdown','Drawdown gap','Cost stress gap'],peers,'Group comparisons with each trial’s own control')}</div>`;
    content.querySelector('tbody tr')?.classList.add('highlight');
    content.querySelector('[data-jump="'+trial.id+'"]')?.closest('tr').classList.add('highlight');
  }
  function annual(){
    const a=control(trial).annual, history=trial.output.annual;
    const peak=Math.max(.001,...history.map(r=>Math.abs(r.net-r.spy)));
    const bars=history.map(row=>{
      const excess=row.net-row.spy;
      const w=Math.abs(excess)/peak*50;
      const label=row.year+' · '+pct(excess,true,2,' pp')+' against SPY';
      return '<button data-showyear="'+row.year+'" title="'+label+'" aria-label="Trades in '+label+'"><span style="height:'+w+'%;top:'+(excess<0?50:50-w)+'%;background:'+(excess<0?'#bf485b':'#0b9274')+'"></span></button>';
    }).join('');
    content.innerHTML='<h2>Calendar-year returns</h2><p>Bars show the difference between the trial and SPY, centered on zero. Select a year or bar to inspect the trades.</p>'+
      '<div class="bars">'+bars+'</div><div class="row sub"><span>2011</span><span>2018</span><span>2025</span></div>'+
      table(['Year','Trial','Control','vs. control','SPY','vs. SPY','QQQ'],[...history].reverse().map(r=>{
        const c=a.find(s=>s.year===r.year).net;
        return ['<button class="textbtn" data-year="'+esc(r.year)+'">'+esc(r.year)+'</button>',gain(r.net),gain(c),gap(r.net,c),gain(r.spy),gap(r.net,r.spy),gain(r.qqq)];
      }),'Returns by year');
  }

  function exportTradeHistory(){
    const csv=value=>{
      const v=String(value??'');
      const safe=typeof value==='string'&&/^[=+@-]/.test(v)?"'"+v:v;
      return '"'+safe.replace(/"/g,'""')+'"';
    };
    const rows=[['trial','year','signal','entry','end','ticker','status','weight','gross_return','contribution_usd','review_fees_usd','review_cash_usd']];
    for(const r of trial.output.reviews){
      const row=[trial.id,r.year,r.signal,r.entry,r.end];
      rows.push([...row,'','Review','','','',r.fees,r.cash]);
      for(const e of r.exits)rows.push([...row,e.ticker,e.reason,0,'','','','']);
      for(const p of r.picks)rows.push([...row,p.ticker,p.weight?p.status:'Unfilled',p.weight,p.weight?p.gross:'',(r.opening-r.fees)*p.weight*p.gross,'','']);
    }
    download(rows.map(row=>row.map(csv).join(',')).join('\n')+'\n','strata-phase5-trial-'+trial.id+'-history.csv');
  }

  function trades(){
    const events=trial.output.reviews;
    if(!events.length){content.innerHTML='<p>No trade records for this trial.</p>';return}
    const years=[...new Set(events.map(r=>r.year))].reverse();
    if(!years.includes(tradeYear))tradeYear=years[0];
    content.innerHTML=`<div class="row"><h2>Trade history</h2><div class="line"><button class="secondary" id="historyExport">Export trial ↓</button>
      <select id="year" aria-label="Portfolio year">${years.map(y=>option(y,y)).join('')}</select>
      <select id="review" aria-label="Order execution date"></select>
    </div></div><div id="tradeDetail"></div>`;
    el('historyExport').onclick=exportTradeHistory;
    const year=el('year'), review=el('review');
    function showTrade(){
      const i=+review.value, r=events[i];
      const previous=new Map((events[i-1]?.picks||[]).filter(p=>p.weight>0).map(p=>[p.security,p.weight]));
      const prior=new Set(events.slice(0,i).filter(v=>v.year===r.year).flatMap(v=>v.picks.filter(p=>p.weight>0).map(p=>p.security)));
      const status=p=>{
        if(!p.weight)return 'Unfilled';
        if(!previous.has(p.security))return prior.has(p.security)?'Re-entry':'New';
        const change=p.weight-previous.get(p.security);
        return Math.abs(change)<.00005?'Same weight':change<0?'Lower weight':'Higher weight';
      };
      const changeUSD=p=>(r.opening-r.fees)*p.weight*p.gross;
      const positionGain=r.picks.reduce((v,p)=>v+changeUSD(p),0);
      const signedMoney=x=>'<span class="'+(x<0?'loss':x>0?'gain':'')+'">'+(x>0?'+':'')+cash(x,2)+'</span>';
      const picks=r.picks.map(p=>[
        esc(p.ticker),status(p),reserve(p)?'Reserve ETF':esc(p.sector),pct(p.weight,false),
        previous.has(p.security)&&p.weight?gap(p.weight,previous.get(p.security)):'—',
        p.weight?gain(p.gross):'—',p.weight?signedMoney(changeUSD(p)):'—',esc(p.status)+(p.unresolved?' · <span class="warning">Unresolved</span>':'')
      ]);
      const exit=r.exits.map(e=>'<div class="exit"><b>'+esc(e.ticker)+'</b>'+esc(e.reason)+'</div>').join('');
      el('tradeDetail').innerHTML=`<p>Signal ${date(r.signal)} · Trade ${date(r.entry)} · Held through ${date(r.end)}</p>
        <div class="metrics">${metric('Opening value',cash(r.opening))}${metric('Closing value',cash(r.closing))}${metric('Net return',gain(r.net))}${metric('Names used this year',esc(r.used)+' / 20')}</div>
        <p class="sub">Fees ${cash(r.fees,2)} · Cash after trading ${cash(r.cash,2)} · Volume / opening value ${rate(r.turnover)}</p>
        <div class="trade-note"><b>Positions</b> ${signedMoney(positionGain)} &nbsp; · &nbsp; <b>Fees</b> ${cash(r.fees,2)} &nbsp; · &nbsp; <b>Net change</b> ${signedMoney(r.closing-r.opening)}</div>
        <h3 class="spaced">Allocation after trading</h3>
        ${mix(allocation(r.picks))}
        <h3 class="spaced">Exits at this review (${r.exits.length})</h3>
        ${exit?'<div class="exits">'+exit+'</div>':'<p class="sub">No exits recorded at this review.</p>'}
        <h3 class="spaced">Positions and weight changes</h3>
        ${picks.length?table(['Ticker','Position','Industry or fund','Weight','Change','Gross return','Gross gain','Valuation'],picks,'Positions after trading'):'<p>No positions entered. Funds stayed in cash.</p>'}
        <p class="sub spaced">Change compares target weights with the previous review, in percentage points. Market moves can also change the dollars traded. Re-entry means the same security was held earlier this portfolio year and absent at the last review. Gross gains use the post-fee allocation and the holding return. The trial export contains the full 15 years. Dollar figures use rounded display inputs.</p>`;
    }
    function showYear(){
      tradeYear=+year.value;
      const items=events.map((r,i)=>({r,i})).filter(({r})=>r.year===tradeYear);
      review.innerHTML=items.map(({r,i})=>option(i,date(r.entry)+' · '+r.exits.length+' exit'+(r.exits.length===1?'':'s'))).join('');
      review.value=items.at(-1).i;
      showTrade();
    }
    year.value=tradeYear;year.onchange=showYear;review.onchange=showTrade;
    showYear();
  }
  function journal(){
    content.innerHTML='<h2>Research notes</h2><p>Findings after each group of ten experiments.</p><div class="timeline">'+
      reviews.map((r,i)=>'<details'+(i===0?' open':'')+'><summary>Trials '+esc(r.through-9)+'–'+esc(r.through)+'</summary><p>'+esc(r.note)+'</p></details>').join('')+'</div>';
  }
  function showView(next){
    view=next;
    el('sections').querySelectorAll('button').forEach(b=>press(b,b.dataset.view===view));
    ({stress,yearly:annual,trades,journal,evidence,compare})[view]();
  }
  el('sections').onclick=e=>{if(e.target.dataset.view)showView(e.target.dataset.view)};
  content.onclick=e=>{
    const period=e.target.closest('[data-period]');
    if(period){range=period.dataset.period;renderPeriod();el('metrics').scrollIntoView({block:'center'});return}
    const bar=e.target.closest('[data-showyear]');
    if(bar){tradeYear=Number(bar.dataset.showyear);showView('trades');el('year').focus();return}
    if(e.target.dataset.year){tradeYear=+e.target.dataset.year;showView('trades');el('year').focus()}
    if(e.target.dataset.jump){
      const id=Number(e.target.dataset.jump);
      el('group').value=el('search').value='';
      el('sort').value='worstGap';view='stress';filter();selectTrial(ready.find(t=>t.id===id));
      browse(false);scrollList();el('title').scrollIntoView({block:'center'});
    }
  };
  filter();
  new ResizeObserver(draw).observe(plot);
};


/* The monitor reads signed-off snapshots. It never requests a decision or executes a trade. */
window.renderForward27 = function renderForward27(container, payload, refresh) {
  const host = document.createElement('div');
  container.replaceChildren(host);
  const root=host.attachShadow({mode:'open'});
  const el=id=>root.getElementById(id);
  const finite=Number.isFinite;
  const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const currency=new Intl.NumberFormat('en-US',{style:'currency',currency:'USD'});
  const cash=(v,full=true)=>finite(v)?full?currency.format(v):currency.format(v).replace(/\.00$/,''):'—';
  const signed=(n,unit='%')=>!finite(n)?'—':(Math.abs(n)<.00005?'':n<0?'−':'+')+(Math.abs(n)*100).toFixed(2)+unit;
  const pct=v=>finite(v)?(100*v).toFixed(2)+'%':'—';
  const gain=(v,unit='%')=>`<span class="${!finite(v)||Math.abs(v)<.00005?'':v>0?'positive':'negative'}">${signed(v,unit)}</span>`;
  const day=(d,compact=false)=>{
    if(!d||!finite(Date.parse(d)))return '—';
    return new Date(d).toLocaleDateString('en-US',{month:'short',day:'numeric',year:compact?undefined:'numeric',timeZone:'UTC'});
  };
  const asOf=d=>d&&finite(Date.parse(d))?new Date(d).toLocaleString('en-US',{timeZone:'America/New_York',month:'short',day:'numeric',year:'numeric',hour:'numeric',minute:'2-digit'})+' ET':'Unavailable';
  const icon=(path,size=16)=>`<svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"><path d="${path}"/></svg>`;
  const lock=icon('M7 11V7a5 5 0 0 1 10 0v4M5 11h14v10H5ZM12 15v2',15);
  const circle=icon('M12 3a9 9 0 1 0 0 18 9 9 0 1 0 0-18M12 7v5l3 2',15);
  const file=icon('M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4');
  const reload=icon('M20 5v5h-5M4 19v-5h5M20 10a8 8 0 0 0-15-2M4 14a8 8 0 0 0 15 2');
  const states={pending:'Pending',selected:'Selected',live:'Tracking',complete:'Complete',missed:'Missed'};
  const rules={
    A:{slots:12,cadence:'Annual',label:'Frozen model',color:'#3559bd',heading:'How the model ranks stocks',
      parts:[['Chance of beating SPY',50],['Potential upside',25],['Lower expected drawdown',25]],
      note:'The original model combines three one-year forecasts. It selects up to two stocks per sector and gives each stock equal weight.',
      policy:'The original experiment runs separately. Its selection, schedule and official values are read-only here.'},
    B:{slots:12,cadence:'Annual',label:'Phase 2 · Trial 63',color:'#265ee5',heading:'Starting weights by momentum rank',
      parts:Array.from({length:12},(_,i)=>['Rank '+(i+1),100*(12-i)/78]),
      note:'Rank stocks by price strength over the previous year, skipping the latest month. The top-ranked position receives 12 times the weight of the last.',
      policy:'Weights range from 15.38% to 1.28% at entry. The portfolio then holds the selected stocks for the year.'},
    C:{slots:8,cadence:'Annual',label:'Phase 2 · Trial 56',color:'#8052b8',heading:'Starting weights by momentum rank',
      parts:Array.from({length:8},(_,i)=>['Rank '+(i+1),12.5]),
      note:'Select eight momentum leaders using the same price signal as account B. Each position receives 12.5% at entry.',
      policy:'The basket stays unchanged for the year. A move in one stock can have a larger effect in a concentrated portfolio.'},
    D:{slots:12,cadence:'Quarterly',label:'Phase 2 · Trial 28',color:'#0b807f',heading:'How the value score works',
      parts:[['High cash flow yield',50],['Low accruals',50]],
      note:'Favor companies with stronger cash flow relative to public float and earnings backed by cash. Review equal-weight positions each quarter.',
      policy:'The eligible roster and accounting inputs use the December 27, 2026 snapshot. Price histories update at reviews. The annual cap is 20 distinct names.'},
    E:{slots:12,cadence:'Monthly',label:'Phase 2 · Trial 49',color:'#a35823',heading:'Monthly downside screen',
      parts:[['Exit below the 30th percentile',30],['Remain eligible',70]],
      note:'Start with sales growth leaders. Each month a model estimates the risk of lagging SPY over six months. Sell holdings in the bottom 30% of the forecast ranking.',
      policy:'Exited slots stay in cash for the rest of the year. The December 27, 2026 roster and non-price inputs stay fixed while price histories update.'},
    F:{slots:1,cadence:'Buy and hold',label:'Benchmark',color:'#00865c',heading:'S&P 500 comparison',
      parts:[['SPY',100]],note:'Track a hypothetical investment in SPY, an exchange-traded fund following the S&P 500.',
      policy:'The benchmark uses closing prices from the same entry date as the stock accounts. It has no modeled trading fees.'},
    G:{slots:1,cadence:'Buy and hold',label:'Benchmark',color:'#a56905',heading:'Nasdaq-100 comparison',
      parts:[['QQQ',100]],note:'Track a hypothetical investment in QQQ, an exchange-traded fund following the Nasdaq-100.',
      policy:'The benchmark uses closing prices from the same entry date as the stock accounts. It has no modeled trading fees.'}
  };
  const accounts=payload.accounts.filter(a=>Object.hasOwn(rules,a.id));
  const byId=Object.fromEntries(accounts.map(a=>[a.id,a]));
  const observations=a=>(a?.history||[]).filter(p=>p.date&&finite(p.value));
  const latest=a=>observations(a).at(-1);
  const status=a=>a.verified===false?'Check data':states[a.status]||'Unavailable';
  const hosted=typeof refresh==='function';
  const badge=a=>`<span class="status ${a.verified===false?'missed':esc(a.status)}">${status(a)}</span>`;
  if(!accounts.length){root.textContent='No paper account records available.';return}
  let account=byId[container.dataset.selectedAccount]||accounts[0];
  const metric=(name,value)=>`<div><small>${name}</small><strong>${value}</strong></div>`;
  const fact=(name,value)=>`<div class="fact"><span>${name}</span><b>${value}</b></div>`;
  const warning=items=>(items||[]).filter(Boolean).map(t=>`<p class="notice">${esc(t)}</p>`).join('');
  const selected=accounts.filter(a=>'ABCDE'.includes(a.id)&&a.signal).length;
  const marked=accounts.filter(a=>latest(a)).length;
  const expired=accounts.filter(a=>a.status==='complete').length;
  const progress=expired===accounts.length?3:marked===accounts.length?2:selected===5?1:0;
  const stages=[
    ['Stock selection','2026-12-30',selected+' of 5 strategies recorded'],
    ['Entry at close','2026-12-31',marked+' of 7 starting values recorded'],
    ['Year-end close','2027-12-31',expired+' of 7 accounts complete']
  ];

  root.innerHTML=`<style>
    :host{display:block;color:#141f35;font:14px/1.5 Inter,Arial,sans-serif;font-variant-numeric:tabular-nums;--blue:#245ae6;--line:#e0e7f0;--muted:#586a85;--soft:#f6f8fc}
    *{box-sizing:border-box;min-width:0}h1,h2,h3,p{margin:0}h1,h2,h3,b,strong{letter-spacing:-.025em;font-weight:640}
    h1{font-size:clamp(25px,3.2vw,31px);letter-spacing:-.045em;line-height:1.25}h2{font-size:18px}h3{font-size:15px}
    small,.sub{font-size:12.5px;color:var(--muted)}p{color:var(--muted);line-height:1.6;overflow-wrap:anywhere}
    svg{display:block;flex:none}button,select{background:none;cursor:pointer;color:inherit;padding:0;border:0;font:inherit}
    button:hover{color:var(--blue)}button:disabled{opacity:.6;cursor:wait}:focus-visible{outline:3px solid #8baeff;outline-offset:2px}
    button,select{transition:background .15s,border-color .15s}
    .row,.inline,.action,.tag,.status{display:flex;align-items:center;gap:8px}
    .row{justify-content:space-between;flex-wrap:wrap}.inline{flex-wrap:wrap}.stack{display:grid;gap:7px}
    .top{padding:27px 0 20px;gap:12px}.top p{font-size:13px;margin-top:5px}
    .action,select{border:1px solid #dae2ef;background:white;font-weight:545;font-size:13px;border-radius:9px;padding:9px 14px}
    .action:hover,select:hover{background:#fcfdff;border-color:#becbe3}
    .primary{background:var(--blue);color:#fff;border-color:var(--blue)}.primary:hover{background:#194ccb;color:#fff}
    .status,.tag{width:fit-content;border-radius:6px;padding:4px 8px;font-size:12px;font-weight:555;background:#f3f6fa;color:#52627d;gap:6px}
    .tag{color:var(--accent);background:color-mix(in srgb,var(--accent) 8%,white)}
    .status:before{content:"";width:6px;height:6px;border-radius:50%;background:currentColor}
    .selected{background:#e9f2ff;color:#2454bf}.live,.complete{background:#e2f7f1;color:#00785f}.missed{background:#ffefef;color:#ac324c}
    .positive{color:#00785e}.negative{color:#b33349}.notice{border:1px solid #f0d69a;border-radius:9px;padding:12px 15px;color:#8b521a;background:#fff9eb;font-size:13px;margin-bottom:12px}
    .schedule{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));padding:22px 25px;border-radius:15px;background:linear-gradient(112deg,#152b53,#1e3b72 68%,#223f76);color:#fff}
    .stage{display:flex;align-items:flex-start;gap:13px;padding-left:clamp(18px,3vw,48px)}
    .stage:first-child{padding-left:0}.stage+.stage{border-left:1px solid #ffffff30}
    .stage i,.letter{display:grid;flex:none;place-items:center;border-radius:9px;font-weight:620;font-style:normal}
    .stage i{width:32px;height:32px;color:#c9d8f7;background:#ffffff10;border:1px solid #ffffff26;font-size:14px;margin-top:2px}
    .stage.current i{background:white;color:#194dae}.stage.past i{background:#d4fbed;color:#0d735b}
    .stage strong{display:block;font-size:20px;line-height:1.35;letter-spacing:-.035em;margin:1px 0 4px}
    .stage small{color:#c5d6f6;font-size:12px}.stage b{color:#d4e4ff;letter-spacing:0;font-size:13px;font-weight:520}
    .freshness{font-size:12px;color:var(--muted);padding:13px 1px 16px;gap:6px 13px}
    .dashboard{display:grid;grid-template-columns:minmax(307px,31%) 1fr;gap:19px;align-items:start}
    .card{background:white;border:1px solid var(--line);border-radius:15px;box-shadow:0 2px 5px #16295204;overflow:hidden}
    .accounts h2{font-size:16px}.accounts>.row{padding:18px}.accounts button{display:grid;width:100%;grid-template-columns:auto 1fr auto;gap:12px;text-align:left;align-items:center;border-top:1px solid #edf1f7;padding:15px 17px}
    .letter{height:34px;width:34px;background:color-mix(in srgb,var(--accent) 9%,white);font-size:14px;color:var(--accent)}
    .accounts b,.accounts small{display:block;line-height:1.5}.accounts b{font-size:13.5px;font-weight:595;letter-spacing:-.015em}
    .accounts small{font-size:12px;margin-top:2px}.accounts button:hover{background:#f5f8fc}.accounts button:focus-visible{outline-offset:-3px}
    .accounts button[aria-pressed=true]{background:#eff4ff;box-shadow:inset 3px 0 var(--blue);color:#1f4cbc}
    .accounts .status{padding:3px 6px;font-size:11.5px}.accounts .value{text-align:right;white-space:nowrap}
    .accounts select{display:none;width:100%;font-size:14px}
    .details{padding:clamp(18px,2vw,26px)}.details h2{font-size:clamp(21px,2vw,25px);letter-spacing:-.035em;margin:9px 0 3px}
    .details .inline:not(.legend){gap:7px}.intro{font-size:13.5px;max-width:78ch}
    .metrics{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;border-block:1px solid var(--line);padding:17px 0;margin:20px 0}
    .metrics strong{display:block;font-size:clamp(20px,2vw,25px);letter-spacing:-.04em;overflow-wrap:anywhere}
    .program{margin-top:18px}.program p.sub{margin-top:9px}.bar{display:flex;gap:4px;height:16px;margin:14px 0;border-radius:5px;overflow:hidden}
    .bar i{border-radius:2px}.key{display:flex;align-items:center;gap:8px;font-size:13px}.key i{height:9px;width:9px;border-radius:3px}
    .key strong{font-weight:575;margin-left:auto}.bars{display:flex;align-items:stretch;gap:5px;height:102px;margin:15px 0}
    .bars div{flex:1;display:flex;align-items:center;flex-direction:column;justify-content:flex-end;gap:4px}
    .bars i{width:100%;max-width:60px;border-radius:4px 4px 0 0;background:var(--accent)}
    .policy{margin-top:16px;background:var(--soft);border-radius:10px;padding:13px 16px;font-size:13px}
    .policy p{margin-top:4px}.policy b{font-weight:585}.facts{display:flex;gap:12px 24px;flex-wrap:wrap;margin-top:17px;align-items:flex-start}
    .fact{flex:1 0 auto;font-size:12.5px;color:var(--muted);max-width:100%}.fact b{display:block;color:#213653;font-size:13px;font-weight:575;margin-top:2px}
    .footer{padding:19px 0 24px;font-size:12.5px}.footnote{margin-top:13px}
    .scroll{overflow:auto;margin-top:10px}.scroll table{width:100%;white-space:nowrap;text-align:right;font-size:13px;border-spacing:0}
    td,th{padding:10px 12px;border-bottom:1px solid #ecf0f7}th{background:var(--soft);font-size:12px;font-weight:550;color:var(--muted)}
    td:first-child,th:first-child{text-align:left;font-weight:580}tr:last-child td{border-bottom:none}
    details{border-top:1px solid var(--line);margin-top:16px;padding-top:12px}summary{cursor:pointer;font-weight:585;font-size:14px}
    .legend{margin:12px 0;display:grid;grid-template-columns:repeat(3,1fr);gap:10px}.legend button{font-size:12.5px;color:var(--muted);display:flex;align-items:center;gap:6px;line-height:1.4;text-align:left}
    .legend i{display:block;width:15px;height:3px;border-radius:2px;flex:none}.legend b{display:block;font-size:15px;margin:2px 0 0 21px}
    .legend button[aria-pressed=false]{text-decoration:line-through}.legend button[aria-pressed=false]+b{opacity:.6}
    #plot{height:215px;position:relative;touch-action:pan-y;cursor:crosshair}#plot svg{width:100%;height:100%;overflow:visible}
    #plot text{fill:#667991;font-size:11px}.date{font-size:12.5px;color:#395278;margin-top:6px}
    @media(max-width:1130px){
      .dashboard{grid-template-columns:minmax(288px,34%) 1fr;gap:15px}.accounts button{gap:9px;padding:15px 12px}.accounts b{font-size:13px}.stage{padding-left:16px;gap:9px}
    }
    @media(max-width:900px){
      .dashboard{grid-template-columns:1fr;gap:12px}.accounts>.row{padding:14px}.accounts select{display:block}.accounts button{display:none}
      .stage{padding-left:13px;gap:9px}.stage strong{font-size:17px}.stage i{height:25px;width:25px;font-size:12px}.stage small{font-size:11.5px}
      .schedule{padding:17px 14px}.details{padding:19px}.metrics{margin:15px 0;padding:13px 0}.accounts h2{font-size:14px}
    }
    @media(max-width:690px){
      .top{padding:19px 0 15px}.top p{font-size:12.5px}.top .action{font-size:12.5px;padding:8px 11px}
      .schedule{grid-template-columns:1fr;gap:11px;padding:16px}.stage+.stage{padding-left:0;border-left:0;border-top:1px solid #ffffff26;padding-top:10px}
      .stage>div{flex:1;display:grid;grid-template-columns:1fr auto;align-items:center;gap:0 5px}.stage b{font-size:12.5px}.stage strong{font-size:14px;margin:0}
      .stage small{grid-column:1/-1}.stage i{margin-top:5px}.freshness{font-size:11.5px}.freshness .inline{gap:5px}
      .details{padding:15px}.metrics{gap:8px}.metrics strong{font-size:clamp(15px,4vw,20px)}.metrics small{font-size:11.5px}
      .legend b{margin-left:0;font-size:13px}.legend button{font-size:12px}.legend i{width:10px}.date,.date small{font-size:11px}
      .bars{gap:3px}.bar{gap:3px}.intro,.policy,.key{font-size:12.5px}.policy{padding:12px}.facts{gap:10px 15px}
    }
  </style>
  <div class="row top">
    <div><h1>2027 paper portfolios</h1><p>5 strategies · 2 benchmarks · $10,000 simulated each</p></div>
    <div class="inline">
      <button class="action" id="download">${file}Export CSV</button>
      ${hosted?`<button class="action primary" id="refresh">${reload}Refresh</button>`:''}
    </div>
  </div>
  <section class="schedule" aria-label="Experiment timeline">
    ${stages.map(([label,date,detail],i)=>`<div class="stage ${i<progress?'past':i===progress?'current':''}">
      <i aria-hidden="true">${i<progress?icon('m5 12 4 4L19 6'):i+1}</i>
      <div><b>${label}</b><strong>${day(date)}</strong><small>${detail}</small></div>
    </div>`).join('')}
  </section>
  <div class="row freshness"><span class="inline">${circle}${hosted?'Hosted snapshot':'Offline snapshot'} · Updated ${asOf(payload.asOf)}</span><span class="inline">${lock}Account A · Original rules frozen</span></div>
  <div role="status" id="messages">${warning(payload.warnings)}</div>
  <div class="dashboard">
    <aside class="accounts card" aria-label="Paper account selection">
      <div class="row"><h2>Accounts</h2><small>${marked} of 7 reporting</small>
        <select id="choice" aria-label="Choose a portfolio"></select>
      </div>
      <div id="list"></div>
    </aside>
    <section class="card details" id="details" aria-label="Selected account"></section>
  </div>
  <p class="footer">Each account runs independently. Stock transactions cost 0.10% per dollar traded. Benchmark accounts have no simulated trading fees. Results use recorded closes, and pricing gaps can delay valuations. No real money is invested.</p>`;

  function program(a){
    const r=rules[a.id];
    let graphic;
    if(r.parts.length>3){
      graphic=`<div class="bars" role="img" aria-label="${r.parts.map(([key,v])=>key+' '+pct(v/100)).join(', ')}">${r.parts.map(([key,v],i)=>
        `<div title="${key} · ${pct(v/100)}"><i style="height:${v/r.parts[0][1]*70}%;opacity:${a.id==='B'?1-i*.042:.92}"></i><small>${i+1}</small></div>`).join('')}</div>`;
    }else{
      const colors=a.id==='E'?['#bc4658','#427eb9']:[r.color,'#5289df','#66b7bf'];
      graphic=`<div class="bar" aria-hidden="true">${r.parts.map(([key,v],i)=>`<i style="width:${v}%;background:${colors[i]}"></i>`).join('')}</div>
        <div class="stack">${r.parts.map(([key,v],i)=>`<div class="key"><i style="background:${colors[i]}"></i>${key}<strong>${v}%</strong></div>`).join('')}</div>`;
    }
    return `<div class="program"><h3>${r.heading}</h3>${graphic}<p class="sub">${r.policy}</p></div>`;
  }

  function holdings(a){
    const entries=a.holdings||[];
    const before=a.id==='A'||!latest(a);
    if(!entries.length){
      const label=before?'No selections to display':'No stock holdings reported';
      return `<div class="policy"><b>${label}</b><p>${before?'The monitor will show recorded positions when available.':'Check the account’s cash balance and any data warnings.'}</p></div>`;
    }
    return `<div class="program"><div class="row"><h3>${a.id==='A'?'Initial targets':before?'Planned positions':'Holdings'}</h3><small>${entries.length} ${entries.length===1?'position':'positions'}</small></div>
      <div class="scroll" role="region" aria-label="Portfolio holdings" tabindex="0"><table>
      <thead><tr><th scope="col">Symbol</th><th scope="col" style="text-align:left">Name</th><th scope="col">${before?'Target':'Weight'}</th>${before?'':'<th scope="col">Value</th>'}</tr></thead>
      <tbody>${entries.map(t=>`<tr><td>${esc(t.ticker)}</td><td style="text-align:left">${esc(t.name&&t.name!==t.ticker?t.name:'—')}</td><td>${pct(t.weight)}</td>${before?'':`<td>${cash(t.value)}</td>`}</tr>`).join('')}</tbody>
      </table></div></div>`;
  }

  function renderAccounts(){
    el('choice').innerHTML=accounts.map(a=>`<option value="${a.id}">${a.id} · ${esc(a.name)} · ${status(a)}</option>`).join('');
    el('list').innerHTML=accounts.map(a=>{
      const r=rules[a.id],last=latest(a);
      return `<button data-account="${a.id}" style="--accent:${r.color}" aria-label="${a.id} ${esc(a.name)}, ${status(a)}">
        <span class="letter">${a.id}</span>
        <span><b>${esc(a.name)}</b><small>${last?status(a)+' · '+day(last.date,true):r.cadence+' · '+(r.slots===1?'ETF':r.slots+' slots')}</small></span>
        ${last?`<span class="value"><b>${cash(last.value,false)}</b><small>${gain(last.value/10000-1)}</small></span>`:badge(a)}
      </button>`;
    }).join('');
  }
  renderAccounts();

  function message(a){
    if(a.verified===false)return 'The account could not be verified. Treat its records as provisional.';
    if(a.status==='missed')return 'The required trading window passed without a complete record. This account cannot be reconstructed as a prospective test.';
    if(a.status==='selected')return 'Recorded targets await execution. Values and returns begin with the first verified market close.';
    if(a.status==='pending')return a.id==='F'||a.id==='G'?'The benchmark starts at the December 31, 2026 close. No performance has been recorded yet.':'Selections are due after the December 30, 2026 close. Only recorded decisions will appear here.';
    return 'The chart requires at least one recorded closing value.';
  }

  let resize;
  function select(id){
    resize?.disconnect();
    const a=account=byId[id];
    container.dataset.selectedAccount=id;
    const r=rules[id],last=latest(a);
    el('choice').value=id;
    el('list').querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.account===id)));
    el('details').style.setProperty('--accent',r.color);
    const stats=last?
      metric('Account value',cash(last.value))+metric('Total return',gain(last.value/10000-1))+metric('Last close',day(last.date)):
      metric('Starting capital','$10,000')+metric('Planned positions',r.slots===1?'1 ETF':r.slots+' stocks')+metric('Review cycle',r.slots===1?'Hold':r.cadence);
    el('details').innerHTML=`<div class="row"><div class="inline"><span class="tag">Account ${id}</span><span class="sub">${r.label}</span></div>${badge(a)}</div>
      <h2 id="title" aria-live="polite">${esc(a.name)}</h2><p class="intro">${r.note}</p>
      <div class="metrics">${stats}</div>
      ${warning(a.warnings)}${a.verified===false&&last?warning([message(a)]):''}
      ${last?`<div id="chart"></div>`:`<div class="policy"><b>${a.status==='selected'?'Awaiting entry':a.status==='missed'?'Missed window':a.status==='pending'?'Awaiting the first close':'Waiting for data'}</b><p>${message(a)}</p></div>`}
      ${last||a.holdings?.length?holdings(a):program(a)}
      <div class="facts">
        ${a.signal?fact('Latest signal',day(a.signal)):''}
        ${a.nextDate?fact('Next scheduled date',day(a.nextDate)):''}
        ${fact('Cost per side',r.slots===1?'None':'0.10%')}
        ${last?fact('Cash',cash(a.cash))+fact('Fees',cash(a.fees)):fact('Initial allocation',a.id==='B'?'Rank-weighted':r.slots===1?'100% in ETF':'Equal weights')}
        ${fact('Record checks',a.verified?'Verified':a.verified===false?'Check required':'Unavailable')}
      </div>
      ${last||a.holdings?.length?`<details><summary>Portfolio rules</summary>${program(a)}</details>`:''}`;
    if(last)chart(a);
  }

  el('list').onclick=e=>{
    const id=e.target.closest('button')?.dataset.account;
    if(id)select(id);
  };
  el('choice').onchange=e=>select(e.target.value);

  function chart(a){
    const references=[a,...[byId.F,byId.G].filter(b=>b&&b.id!==a.id)];
    const lines=references.map(b=>({
      title:b.id==='F'?'SPY':b.id==='G'?'QQQ':'Account '+b.id,color:rules[b.id].color,
      visible:true,points:new Map(observations(b).map(p=>[p.date,p.value]))
    }));
    const dates=[...new Set(references.flatMap(b=>(b.history||[]).map(p=>p.date).filter(d=>finite(Date.parse(d)))))].sort();
    const last=dates.length-1;
    const t=dates.map(d=>Date.parse(d)/86400000);
    const gap=i=>i>0&&t[i]-t[i-1]>4;
    const missing=dates.some((d,i)=>gap(i)||lines.some(s=>!s.points.has(d)));
    const current=latest(a);
    const vs=lines.slice(1).map(line=>{
      const other=line.points.get(current.date);
      return fact('vs. '+line.title+' at last close',finite(other)?gain((current.value-other)/10000,' pp'):'No same-day value');
    }).join('');
    el('chart').innerHTML=`<h3>Value at recorded closes</h3>
      <div class="legend" id="legend">${lines.map((s,j)=>`<div><button data-line="${j}" aria-pressed="true" aria-label="Show ${s.title}"><i style="background:${s.color}"></i>${s.title}</button><b id="amount${j}"></b></div>`).join('')}</div>
      <div id="plot" role="slider" aria-label="Inspect closing values by date" aria-valuemin="0" aria-valuemax="${last}" tabindex="0"></div>
      <div class="row date"><span id="date"></span><small>${last?'Move across the chart or use ← →':'First close recorded'}</small></div>
      ${missing?'<p class="sub footnote">Some dates have no matching close or a long gap. Missing values stay blank. Comparisons use only the same date.</p>':''}
      <div class="facts">${vs}</div>`;
    const plot=el('plot');
    let cursor=last,left=0,width=0,x,y;
    function inspect(index){
      cursor=Math.max(0,Math.min(last,index));
      const date=dates[cursor];
      el('date').textContent=day(date);
      plot.setAttribute('aria-valuenow',String(cursor));
      plot.setAttribute('aria-valuetext',day(date)+', '+lines.map(s=>s.title+' '+cash(s.points.get(date))).join(', '));
      if(el('cursor'))el('cursor').setAttribute('transform','translate('+x(cursor)+' 0)');
      lines.forEach((s,i)=>{
        const n=s.points.get(date),dot=el('point'+i);
        el('amount'+i).textContent=cash(n);
        if(dot){
          dot.style.display=finite(n)?'':'none';
          if(finite(n))dot.setAttribute('cy',String(y(n)));
        }
      });
    }
    function draw(){
      const w=plot.clientWidth,h=plot.clientHeight;
      if(!w||!h||!plot.isConnected)return;
      const values=lines.filter(s=>s.visible).flatMap(s=>Array.from(s.points.values()));
      const low=Math.min(10000,...values),high=Math.max(10000,...values);
      const raw=Math.max(10,(high-low)/4);
      const base=10**Math.floor(Math.log10(raw));
      const step=Math.ceil(raw/base*2)*base/2;
      const bottom=Math.max(0,Math.floor(low/step)*step-(high-low<step?step:0));
      const top=Math.max(bottom+2*step,Math.ceil(high/step)*step);
      const max=top>=1e5?81:63;
      left=max;width=w-left-8;
      x=i=>left+(last?(t[i]-t[0])/(t[last]-t[0]):.5)*width;
      y=n=>h-28-(h-42)*(n-bottom)/(top-bottom);
      let svg=`<svg aria-hidden="true" viewBox="0 0 ${w} ${h}">`;
      for(let n=bottom;n<=top+.001;n+=step){
        svg+=`<path d="M${left} ${y(n)}h${width}" stroke="${n===10000?'#b0c4df':'#e4eaf3'}" stroke-dasharray="3 4"/>
        <text x="${left-7}" y="${y(n)+4}" text-anchor="end">${cash(n,false)}</text>`;
      }
      let prev=-100;
      const labels=Math.max(1,Math.floor(width/82));
      for(let i=0;i<=last;i++){
        if(i>0&&i<last&&(x(i)-prev<width/labels||x(last)-x(i)<64))continue;
        prev=x(i);
        svg+=`<text x="${x(i)}" y="${h-5}" text-anchor="${!last?'middle':i===last?'end':i===0?'start':'middle'}">${day(dates[i],true)}</text>`;
      }
      for(let j=lines.length-1;j>=0;j--){
        const s=lines[j];
        if(!s.visible)continue;
        let path='';
        dates.forEach((d,i)=>{
          const n=s.points.get(d);
          if(!finite(n))return;
          const start=!i||gap(i)||!s.points.has(dates[i-1]);
          path+=(start?'M':'L')+x(i).toFixed(2)+','+y(n).toFixed(2);
          if(start&&(i===last||gap(i+1)||!s.points.has(dates[i+1]))){
            svg+=`<circle cx="${x(i)}" cy="${y(n)}" r="3" fill="${s.color}"/>`;
          }
        });
        svg+=`<path d="${path}" stroke="${s.color}" stroke-width="${j?1.8:2.45}" fill="none" stroke-linejoin="round"/>`;
      }
      svg+='<g id="cursor"><path d="M0 10V'+(h-28)+'" stroke="#8fa8d1" stroke-dasharray="3 4"/>';
      lines.forEach((s,j)=>{if(s.visible)svg+=`<circle id="point${j}" r="4" fill="${s.color}" stroke="white" stroke-width="1.6"/>`});
      plot.innerHTML=svg+'</g></svg>';
      inspect(cursor);
    }
    plot.onpointermove=plot.onpointerdown=e=>{
      if(!width)return;
      const offset=e.clientX-plot.getBoundingClientRect().left;
      let nearest=0;
      for(let i=1;i<=last;i++)if(Math.abs(offset-x(i))<Math.abs(offset-x(nearest)))nearest=i;
      inspect(nearest);
    };
    plot.onpointerleave=e=>{if(e.pointerType==='mouse')inspect(last)};
    plot.onkeydown=e=>{
      const index={Home:0,End:last,ArrowLeft:cursor-1,ArrowRight:cursor+1,ArrowDown:cursor-1,ArrowUp:cursor+1}[e.key];
      if(typeof index==='number'){e.preventDefault();inspect(index)}
    };
    el('legend').onclick=e=>{
      const b=e.target.closest('button');
      if(!b)return;
      const s=lines[+b.dataset.line];
      if(s.visible&&lines.filter(t=>t.visible).length===1)return;
      s.visible=!s.visible;
      b.setAttribute('aria-pressed',String(s.visible));
      draw();
    };
    resize=new ResizeObserver(draw);
    resize.observe(plot);
    draw();
  }
  select(account.id);
  if(hosted)el('refresh').onclick=async()=>{
    const b=el('refresh');
    b.disabled=true;b.textContent='Refreshing…';
    try{
      const updated=await refresh();
      if(!host.isConnected)return;
      if(!updated?.accounts?.length||Date.parse(updated.asOf)<Date.parse(payload.asOf))throw new Error('No current snapshot');
      resize?.disconnect();
      window.renderForward27(container,updated,refresh);
    }catch{
      if(host.isConnected){
        el('messages').innerHTML=warning(['Refresh failed. Showing the last available snapshot.',...(payload.warnings||[])]);
        b.disabled=false;b.innerHTML=reload+'Refresh';
      }
    }
  };
  el('download').onclick=()=>{
    const rows=[['as_of','account','name','status','verified','starting_usd','last_close','last_value_usd','return_fraction','cash_usd','fees_usd','last_signal','next_date','warnings']];
    for(const a of accounts){
      const p=latest(a);
      rows.push([payload.asOf,a.id,a.name,a.status,a.verified,10000,p?.date,p?.value,p?p.value/10000-1:'',a.cash,a.fees,a.signal,a.nextDate,(a.warnings||[]).join(' / ')]);
    }
    const cell=v=>'"'+String(v??'').replaceAll('"','""')+'"';
    const csv=rows.map(row=>row.map(cell).join(',')).join('\r\n');
    const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));
    const a=document.createElement('a');
    a.href=url;a.download='strata-2027-accounts.csv';a.click();
    setTimeout(()=>URL.revokeObjectURL(url),5000);
  };
};

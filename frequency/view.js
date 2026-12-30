/* Research only. Every number comes from a completed account or its fixed comparators. */
window.renderFrequency = function renderFrequency(container, payload) {
  const host = document.createElement('div');
  container.replaceChildren(host);
  const root = host.attachShadow({mode:'open'});
  const el = id => root.getElementById(id);
  const {rows, benchmarks} = payload;
  const rules = {
    momentum_skip: ['Momentum', 'Favors stocks with strong price gains over the prior year, skipping the latest month. The delay can help avoid short reversals, but it also slows exits.'],
    sales_growth: ['Sales growth', 'Ranks recent quarterly sales growth against the same quarter a year earlier. A recovery from unusually low sales can lift a stock to the top.'],
    low_vol: ['Low volatility', 'Favors smaller swings in the last 126 daily returns. Several individually stable stocks can still fall together.'],
    book_value: ['Value', 'Favors more book equity per dollar of reported public float. A stale float estimate can make a stock look cheap.'],
    roa: ['Profitability', 'Favors higher return on assets. Profitable businesses can still be overpriced.'],
    trend_regime: ['Market trend switch', 'Uses momentum when SPY is above its 200-session average and low volatility otherwise. A fast rebound can leave the strategy behind.'],
    value_momentum: ['Value + momentum', 'Combines value and momentum ranks to look for cheap stocks with improving prices.'],
    growth_momentum: ['Growth + momentum', 'Combines sales growth and momentum ranks to look for expanding businesses with rising prices.'],
    dual: ['Dual momentum', 'Combines momentum with a positive 252-session return test. Unfilled slots stay in cash.']
  };
  const windows = {'2021-25':'2021–2025','2016-20':'2016–2020','2011-15':'2011–2015','2011-25':'2011–2025'};
  const schedules = {
    'rotate:1':'Annual', 'rotate:2':'Twice a year', 'rotate:4':'Quarterly', 'rotate:12':'Monthly',
    'immediate:12':'Monthly · immediate', 'buffer:12':'Monthly · top 24',
    'reset:12':'Monthly · reset weights', 'exit:12':'Monthly · trend exits'
  };
  const variants = {
    rotate: ['Paced rotation','Spread the eight extra names across the remaining reviews.'],
    immediate: ['Immediate rotation','Allow all eight replacements from the first extra review.'],
    buffer: ['Top 24 retention','Favor eligible holdings still in the top 24 and pace replacements.'],
    reset: ['Reset weights','Restore equal weights for eligible names from the annual list.'],
    exit: ['Trend exits','Use the annual list, exit below a stock’s 200-session average and allow reentry.']
  };
  const money = (n,digits=0) => Number(n).toLocaleString('en-US',{style:'currency',currency:'USD',minimumFractionDigits:digits,maximumFractionDigits:digits});
  const sign = v => Math.abs(v)<.00005?'':v<0?'−':'+';
  const pct = v => sign(v)+(100*Math.abs(v)).toFixed(2)+'%';
  const points = v => sign(v)+(100*Math.abs(v)).toFixed(2)+' pp';
  const color = v => Math.abs(v)<.00005?'':v<0?'down':'up';
  const diff = v => '<span class="'+color(v)+'">'+points(v)+'</span>';
  const escape = s => String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const opts = (source,key) => Object.entries(source).map(([id,name])=>'<option value="'+escape(id)+'"'+(id===key?' selected':'')+'>'+escape(name)+'</option>').join('');
  const key = x => x.mode+':'+x.freq;
  const byName = Object.fromEntries(Object.entries(rules).map(([id,d])=>[id,d[0]]));
  const cagr = r => Math.pow(1+r.total,1/r.years.length)-1;
  const dollar = r => 10000*(1+r.total);
  const table = (columns,body,caption) => '<div class="scroll" role="region" tabindex="0" aria-label="'+caption+'"><table><thead><tr>'+
    columns.map(col=>'<th scope="col">'+col+'</th>').join('')+'</tr></thead><tbody>'+body.join('')+'</tbody></table></div>';
  const dl = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12m-5-5 5 5 5-5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4"/></svg>';
  root.innerHTML = `<style>
    :host{display:block;color:#141f35;font:14px/1.5 Inter,Arial,sans-serif;font-variant-numeric:tabular-nums;--blue:#285de1;--muted:#536580;--line:#e0e6f0}
    *{box-sizing:border-box;min-width:0}
    h1,h2,p{margin:0} h1{font-size:clamp(24px,3vw,30px);letter-spacing:-.04em;line-height:1.3;font-weight:680}
    h2{font-size:18px;letter-spacing:-.025em;line-height:1.4;font-weight:650}
    p{color:var(--muted);line-height:1.6}p+p{margin-top:7px}b,strong{color:#172643;font-weight:625}
    button,select{font:inherit;color:inherit;cursor:pointer;border:none;background:none;padding:0;line-height:1.4}
    button:focus-visible,select:focus-visible,.scroll:focus-visible,summary:focus-visible{outline:3px solid #5a87fa;outline-offset:2px}
    button:hover{color:#1746bd}.row,.heading,.csv{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
    .heading{padding:28px 0 22px}.heading p{margin-top:4px}
    .csv,select{border-radius:9px;border:1px solid #dbe1eb;background:white;color:#1d3456;font-size:13px;font-weight:550;padding:10px 13px;box-shadow:0 1px 3px #16295206}
    .csv{gap:7px;justify-content:center}.csv:hover,select:hover{border-color:#8ca7e1}
    label{font-size:12.5px;color:var(--muted);font-weight:530;display:grid;gap:5px}
    .controls{display:grid;gap:16px;grid-template-columns:1fr 1.4fr 1.35fr}
    .controls select{width:100%;font-size:14px;height:43px}
    .grid{display:grid;grid-template-columns:minmax(0,1.34fr) minmax(0,1fr);gap:18px;margin-top:20px}
    .card{background:#fff;border:1px solid var(--line);border-radius:15px;padding:clamp(15px,2vw,24px);box-shadow:0 2px 5px #16295204}
    section.card{margin-top:18px}.card p{margin-top:7px}.sub{font-size:13px;color:var(--muted)}
    .tag{background:#edf3ff;padding:4px 8px;color:#194fce;font-size:12px;font-weight:580;border-radius:6px}
    .bars{margin:18px 0 12px;display:grid;gap:6px}
    .bar{display:grid;grid-template-columns:115px 1fr 90px 91px;align-items:center;gap:10px;border-radius:7px;padding:10px 8px;font-size:13px;line-height:1.4;text-align:right;background:white}
    .bar>span:first-child{text-align:left;font-weight:550}
    .risk{margin-top:12px}.risk .scroll{margin-top:8px}.risk td,.risk th{font-size:12px;padding:8px}
    .bar[aria-pressed=true]{background:#edf3ff;color:#1448c5;box-shadow:0 0 0 1px #d6e4ff}
    button.bar:hover{background:#f0f5ff}
    .track{height:14px;position:relative;background:#f0f3f9;border-radius:4px}
    .track i{display:block;height:100%;background:#8aa9f7;border-radius:4px}
    .track:after{content:"";position:absolute;inset:-2px auto -2px var(--start);border-left:1px dashed #5c709d}
    .bar[aria-pressed=true] i{background:#295fee}.benchmark i{background:#8898b4}
    .barTitle{font-size:12px;color:var(--muted);padding-block:0 3px}
    .bar[aria-pressed=true] b{color:#1448c5}.bars b{font-weight:620}
    .big{font-weight:665;font-size:clamp(27px,2.7vw,36px);line-height:1.24;letter-spacing:-.045em;margin-top:16px}
    .up{color:#00775d}.down{color:#bf3445}
    .facts{display:grid;grid-template-columns:1fr 1fr;column-gap:14px;row-gap:15px;padding:17px 0;border-block:1px solid #e7ecf5;margin-top:16px}
    .facts span{font-size:12px;color:var(--muted)}.facts strong{display:block;font-size:19px;line-height:1.4;letter-spacing:-.025em;margin-top:2px}
    .facts+p{margin-top:14px}
    .scroll{overflow:auto;margin-top:14px;padding-bottom:3px}
    table{width:100%;border-spacing:0;font-size:13px;white-space:nowrap;text-align:right}
    td,th{padding:11px 12px;border-bottom:1px solid #e9edf5}
    td:first-child,th:first-child{position:sticky;left:0;text-align:left;background:white;z-index:1}
    th,th:first-child{color:var(--muted);font-size:12px;background:#f5f7fb;font-weight:550}
    th:first-child{border-radius:8px 0 0 8px}th:last-child{border-radius:0 8px 8px 0}
    tr:last-child td{border-bottom:none}tr.active td{background:#f0f5ff}
    td button{color:#2457c8;font-weight:570;text-align:left}
    td button:hover{text-decoration:underline}
    .hint{font-size:12px;margin-top:3px;color:var(--muted);white-space:normal;max-width:365px;min-width:220px}
    .mini{background:#eff3fa;padding:4px;border-radius:9px;display:flex;gap:2px;flex-wrap:wrap}
    .mini button{padding:6px 9px;font-size:12px;color:#4c5e79;font-weight:550;border-radius:6px}
    .mini button[aria-pressed=true]{color:#1548bf;background:white;box-shadow:0 1px 4px #142c501f}
    #detail .scroll{max-height:385px}.events{padding-top:4px}.events details{border-top:1px solid var(--line);padding:12px 0}
    .events details:last-child{padding-bottom:0}.events summary{cursor:pointer;line-height:1.55;font-weight:560;color:#2055ca}
    .events summary span{color:#526582;font-size:12.5px;font-weight:475}
    .symbols{display:flex;gap:5px;flex-wrap:wrap;align-items:center;margin-top:9px}
    .symbols>span{width:80px;color:var(--muted);font-size:12.5px}
    .symbols b{font-size:12.5px;padding:2px 6px;border-radius:5px;background:#eef2f8}
    .symbols.buy b{background:#e4f6ee;color:#006c54}.symbols.sell b{background:#fff0f0;color:#b03445}
    .events p,summary{font-size:13px}summary{cursor:pointer;color:var(--blue);font-weight:560}
    .note{padding:14px 15px;margin-top:12px;background:#f5f8fe;border-radius:9px;color:#435876;font-size:13px;line-height:1.55}
    .method{padding:21px 4px 0}.method p{margin-top:12px;font-size:13px}#year{padding-block:7px}
    @media(max-width:1080px){.grid{grid-template-columns:1fr 1fr}.bar{grid-template-columns:94px 1fr 80px 80px;gap:6px}}
    @media(max-width:930px){.grid{grid-template-columns:1fr}.facts{grid-template-columns:repeat(4,1fr)}.hint{max-width:260px}#monthly td:first-child{position:static}}
    @media(max-width:660px){
      .heading{padding:20px 0 16px}.heading p,p{font-size:13px}
      .controls{grid-template-columns:1fr 1.2fr;gap:10px}.controls label:last-child{grid-column:1/-1}
      .heading .csv,.csv{font-size:12px;padding:8px 10px}.grid{gap:12px;margin-top:14px}section.card{margin-top:12px}
      .facts{grid-template-columns:1fr 1fr}.card h2{font-size:17px}
      .bar{grid-template-columns:85px 1fr 75px 72px;font-size:12px;padding:9px 4px;gap:3px}
      .mini button{padding:6px}.hint{max-width:220px}
      td,th{padding:10px 8px}table{font-size:12.5px}
      #matrix td:first-child button{white-space:normal;max-width:100px}
      select,.controls select{font-size:14px;padding-inline:6px}
      .symbols>span{width:100%}
    }
    @media(max-width:435px){
      .bar{grid-template-columns:minmax(0,1fr) auto auto;gap:5px 12px;padding:8px 5px}
      .bar .track{grid-row:2;grid-column:1/-1;height:9px}.barTitle{display:none}
      .controls{grid-template-columns:1fr}.bars{gap:3px}.bar>span:first-child{white-space:normal}
      .mini{gap:0}.mini button{padding:6px;font-size:11.5px}
    }
  </style>
  <div class="heading">
    <div><h1>Trading frequency</h1><p>Compare nine strategies with up to 12 holdings at a time and 20 distinct stocks per year.</p></div>
    <button class="csv" data-export="results">${dl} Strategy results</button>
  </div>
  <div class="controls">
    <label>Test period<select id="window">${opts(windows,'2021-25')}</select></label>
    <label>Strategy<select id="rule">${opts(byName,'momentum_skip')}</select></label>
    <label>Review schedule<select id="schedule">${opts(schedules,'rotate:12')}</select></label>
  </div>
  <div class="grid">
    <div class="card" id="comparison"></div>
    <div class="card" id="focus" aria-live="polite"></div>
  </div>
  <section class="card">
    <div class="row"><h2>How often did more trading help?</h2>
    <div class="mini" role="group" aria-label="Comparison metric">
      <button data-measure="total" aria-pressed="true">Total return</button>
      <button data-measure="cagr" aria-pressed="false">Annualized</button>
      <button data-measure="stress" aria-pressed="false">50 bps</button>
    </div></div>
    <p id="count"></p><div id="matrix"></div>
    <p class="sub">Select a strategy to inspect it. The gap is monthly minus annual in percentage points. This table uses paced rotation.</p>
  </section>
  <section class="card"><h2 id="month-title"></h2><p class="sub">Choose a monthly rule to see how changing the sale and replacement rules affected this strategy.</p>
    <div id="monthly"></div><p class="sub">Volume includes purchases and sales as a share of the account’s opening value at each review, summed per year and averaged. Fees cover the entire test period.</p>
  </section>
  <section class="card"><h2>Did selling to cash reduce risk?</h2>
    <p class="sub" id="risk-rule"></p><div id="cash-check"></div>
    <p class="sub">All three versions review the original annual list monthly. The matched account holds the same target cash each month as the trend exit rule and divides the rest evenly across eligible names. Cash earns zero.</p>
  </section>
  <section class="card"><h2 id="year-title"></h2><p class="sub">Select a year to inspect its review dates and position changes.</p><div id="detail"></div></section>
  <section class="card" id="ledger">
    <div class="row"><h2>Position changes</h2><div class="row">
      <select aria-label="Review year" id="year"></select>
      <button class="csv" data-export="reviews">${dl} Review log</button>
    </div></div>
    <p class="sub" id="scope"></p><div class="events" id="reviews"></div>
    <details class="risk"><summary id="impact-title"></summary>
      <p class="sub">Each figure is the gain or loss from one security as a share of the account’s value at the start of the year. This comparison always uses paced monthly rotation and annual selection. Fees are shown separately.</p>
      <div id="impact"></div>
    </details>
  </section>
  <details class="method"><summary>Simulation rules and limitations</summary>
    <p>Each account starts at $10,000. The strategy ranks eligible historical S&amp;P 500 stocks on the second-to-last trading day of a review month. It trades at the next close. A December trade opens the next portfolio year. There are 12 equal slots, one security per issuer and up to two per historical industry. Empty slots earn no interest.</p>
    <p>At most 20 distinct securities can be selected per portfolio year. Paced rotation starts with 12 slots and gradually releases up to eight more names over the remaining reviews. It can return to a previously selected name. A stock can count toward the annual limit even if a price screen leaves its slot in cash. Reviews can change weights while keeping the same holdings.</p>
    <p>Stock returns include a fee of 0.10% per dollar bought or sold. The higher-cost test charges 0.50%. SPY and QQQ are buy-and-hold comparisons without trading fees. Reported accounting inputs use dated, confirmed SEC filings. Historical prices, delistings and industry records can still have gaps. Taxes, liquidity limits and market impact are omitted.</p>
    <p>Missing exit prices can distort the results. The base case uses the last available mark. The stress case writes off positions with stale or disputed prices. A ticker rename may count against the 20-name limit even when the same security carries forward.</p>
    <p>No faster schedule showed a statistically significant improvement across 63 paired comparisons over 2011–2025. These related strategies share market history. Choosing a winner after seeing those returns can overstate future performance. The 2027 paper experiment remains frozen.</p>
  </details>`;
  let measure='total', current, stack;
  const metric = r => measure==='cagr'? cagr(r) : r[measure];
  const modeName = r => r.mode==='rotate'? schedules[key(r)] : variants[r.mode][0];
  function renderBars(selected, primary, spy, qqq) {
    const list=selected.mode==='rotate'?[...primary,spy,qqq]:[...primary,selected,spy,qqq];
    const max=Math.max(10000, ...list.map(dollar));
    const bars=list.map(row=>{
      const ref=!row.mode;
      const open=ref?'<div class="bar benchmark">':
        '<button class="bar" data-schedule="'+key(row)+'" aria-pressed="'+(row===selected)+'">';
      return open+'<span>'+(ref?row.rule:modeName(row))+'</span>'+
        '<span class="track" aria-hidden="true"><i style="width:'+100*dollar(row)/max+'%"></i></span>'+
        '<b>'+money(dollar(row))+'</b><span>'+pct(row.total)+'</span>'+(ref?'</div>':'</button>');
    }).join('');
    el('comparison').innerHTML=`
      <div class="row"><h2>Growth of $10,000</h2><span class="tag">${windows[selected.window]}</span></div>
      <p class="sub">${rules[selected.rule][0]} · 0.10% per dollar traded</p>
      <div class="bars" style="--start:${1000000/max}%">
        <div class="bar barTitle"><span>Schedule</span><span></span><span>Ending value</span><span>Net return</span></div>
        ${bars}
      </div>
      <p class="sub">The dashed mark shows starting capital. Choose a schedule to see its risk and costs. SPY and QQQ assume no trading fees.</p>
      <details class="risk"><summary>Compare drawdowns, turnover and costs</summary>${table(
        ['Schedule','Drawdown','Sharpe','Volume / yr','Fees'],
        list.map(r=>'<tr'+(r===selected?' class="active"':'')+'><td>'+(r.mode?modeName(r):r.rule)+'</td>'+
          '<td>'+pct(r.drawdown)+'</td><td>'+r.sharpe.toFixed(2)+'</td><td>'+(r.mode?Math.round(r.turnover*100)+'%':'—')+'</td><td>'+(r.mode?money(r.fees,2):'—')+'</td></tr>'),
        'Risk and fees by schedule')}<p class="sub">Drawdown is the largest daily decline from a previous peak. Sharpe measures average daily return relative to volatility, annualized at a zero cash rate.</p></details>`;
  }
  function renderFocus(selected,annual,spy) {
    const gap=selected.total-annual.total, isAnnual=selected===annual;
    const benchmark=isAnnual?spy:annual;
    const delta=isAnnual?selected.total-spy.total:gap;
    const wins=selected.years.filter((y,i)=>y.net>benchmark.years[i].net).length;
    const ref=isAnnual?'SPY':'annual trading';
    const selectedYearCount=selected.years.length;
    const facts=[
      ['Annualized return',pct(cagr(selected))],['Max drawdown',pct(selected.drawdown)],
      ['Total fees',money(selected.fees,2)],['Avg. names per year',selected.avg_used.toFixed(1)],
      ['Return at 0.50% cost',pct(selected.stress)],['Avg. yearly volume',(selected.turnover*100).toFixed(0)+'%']
    ];
    el('focus').innerHTML=`
      <h2>${schedules[key(selected)]} vs. ${ref}</h2>
      <div class="big ${color(delta)}">${points(delta)}</div>
      <p class="sub">Total return gap. The selected schedule beat ${ref} in ${wins} of ${selectedYearCount} years.</p>
      <div class="facts">${facts.map(([title,value])=>'<div><span>'+title+'</span><strong>'+value+'</strong></div>').join('')}</div>
      <p class="sub"><b>${rules[selected.rule][0]}.</b> ${rules[selected.rule][1]}</p>
      ${selected.unresolved?'<div class="note">'+selected.unresolved+' position'+(selected.unresolved===1?' had a stale or disputed price.':'s had stale or disputed prices.')+' Setting those marks to zero gives a total return of <b>'+pct(selected.zero)+'</b>.</div>':''}`;
  }
  function renderMatrix(){
    const pool=Object.keys(rules).map(id=>stack.filter(r=>r.rule===id && r.mode==='rotate').sort((x,y)=>x.freq-y.freq));
    const wins=[1,2,3].map(i=>pool.filter(g=>metric(g[i])>metric(g[0])+1e-10).length);
    const metricName={total:'cumulative returns',cagr:'annualized returns',stress:'cumulative returns at 0.50% per dollar traded'}[measure];
    el('count').innerHTML='For '+windows[current.window]+', <b>'+wins[2]+' of '+pool.length+' strategies</b> had higher '+metricName+' with monthly reviews. Quarterly reviews beat annual reviews for '+wins[1]+' strategies, and twice-yearly reviews did so for '+wins[0]+'.';
    el('matrix').innerHTML=table(
      ['Strategy','Annual','Twice a year','Quarterly','Monthly','Monthly gap'],
      pool.map(g=>{
        const id=g[0].rule, values=g.map(metric);
        return '<tr'+(id===current.rule?' class="active"':'')+'><td><button data-rule="'+id+'" aria-pressed="'+(id===current.rule)+'">'+rules[id][0]+'</button></td>'+
          values.map(n=>'<td>'+pct(n)+'</td>').join('')+'<td>'+diff(values[3]-values[0])+'</td></tr>';
      }), 'All strategy returns by schedule');
    for (const b of root.querySelectorAll('[data-measure]')) b.setAttribute('aria-pressed',b.dataset.measure===measure);
  }
  function renderAlternatives(selected,choices) {
    el('month-title').textContent='Monthly rules for '+rules[selected.rule][0].toLowerCase();
    el('monthly').innerHTML=table(
      ['Rebalancing rule','Net return','50 bps','Max drawdown','Avg. names','Avg. volume','Fees'],
      Object.entries(variants).map(([mode,[name,description]])=>{
        const r=choices.find(x=>x.mode===mode && x.freq===12);
        return '<tr'+(r===selected?' class="active"':'')+'><td><button data-schedule="'+key(r)+'" aria-pressed="'+(selected===r)+'">'+name+'</button>'+
        '<div class="hint">'+description+'</div></td><td>'+pct(r.total)+'</td><td>'+pct(r.stress)+'</td><td>'+pct(r.drawdown)+'</td>'+
        '<td>'+r.avg_used.toFixed(1)+'</td><td>'+Math.round(100*r.turnover)+'%</td><td>'+money(r.fees,2)+'</td></tr>';
      }), 'Monthly trading rules');
  }
  function renderYears(){
    const compare=stack.find(r=>r.rule===current.rule && r.freq===1);
    const [spy,qqq]=['SPY','QQQ'].map(id=>benchmarks.find(b=>b.window===current.window && b.rule===id));
    const showAnnual=current!==compare;
    el('year-title').textContent=rules[current.rule][0]+' by year · '+schedules[key(current)];
    el('detail').innerHTML=table(
      ['Year','Selected',...(showAnnual?['Annual rule','Gap']:[]),'SPY','QQQ','Names used','Fees','At 50 bps'],
      current.years.map((y,i)=>'<tr'+(String(y.year)===el('year').value?' class="active"':'')+'>'+
        '<td><button data-year="'+y.year+'">'+y.year+'</button></td><td>'+pct(y.net)+'</td>'+
        (showAnnual?'<td>'+pct(compare.years[i].net)+'</td><td>'+diff(y.net-compare.years[i].net)+'</td>':'')+
        '<td>'+pct(spy.years[i].net)+'</td><td>'+pct(qqq.years[i].net)+'</td><td>'+y.used+'</td>'+
        '<td>'+money(y.fees,2)+'</td><td>'+pct(y.stress)+'</td></tr>'), 'Selected returns by year');
  }
  function renderReviews(){
    const year=Number(el('year').value);
    const reviews=current.reviews.filter(x=>x.year===year);
    const changes=payload.attribution.filter(p=>p.rule===current.rule && p.window===current.window && p.year===year);
    changes.sort((a,b)=>Math.abs(b.monthly_minus_annual)-Math.abs(a.monthly_minus_annual));
    el('impact-title').textContent='Which stocks explain the monthly vs. annual gap in '+year+'?';
    el('impact').innerHTML=table(['Stock','Annual contribution','Monthly contribution','Monthly gap'],
      changes.map(p=>'<tr><td>'+escape(p.tickers)+'</td><td>'+points(p.annual_contribution)+'</td><td>'+
        points(p.monthly_contribution)+'</td><td>'+diff(p.monthly_minus_annual)+'</td></tr>'),'Portfolio contributions');
    const names=(label,tickers,type)=>'<div class="symbols '+type+'"><span>'+label+'</span>'+
      (tickers?tickers.trim().split(/\s+/).map(t=>'<b>'+escape(t)+'</b>').join(''):'—')+'</div>';
    el('scope').textContent=rules[current.rule][0]+' · '+schedules[key(current)]+' · '+year+' portfolio. The first review trades in December of the prior year. Additions and removals compare consecutive lists, excluding weight changes. The review log covers this full test period.';
    el('reviews').innerHTML=reviews.map((r,i)=>{
      const add=r.buys?r.buys.trim().split(/\s+/).length:0;
      const remove=r.sells?r.sells.trim().split(/\s+/).length:0;
      return '<details'+(i===0?' open':'')+'><summary>'+escape(r.entry)+' <span> · '+add+' added · '+remove+' removed · '+money(r.fees,2)+' fees</span></summary>'+
        '<p>Signal '+escape(r.signal)+' · Opening '+money(r.opening,2)+' · Cash after trades '+money(r.cash,2)+' · '+r.used+' of 20 names used</p>'+
        names('Added',r.buys,'buy')+names('Removed',r.sells,'sell')+names('Portfolio',r.names,'')+'</details>';
    }).join('');
  }
  function draw(){
    const period=el('window').value, rule=el('rule').value;
    stack=rows.filter(r=>r.window===period);
    const choices=stack.filter(r=>r.rule===rule);
    current=choices.find(r=>key(r)===el('schedule').value);
    const primary=choices.filter(x=>x.mode==='rotate').sort((a,b)=>a.freq-b.freq);
    const [spy,qqq]=['SPY','QQQ'].map(id=>benchmarks.find(b=>b.window===period && b.rule===id));
    const years=current.years.map(y=>y.year);
    const selected=years.includes(Number(el('year').value))?Number(el('year').value):years.at(-1);
    el('year').innerHTML=years.map(y=>'<option'+(selected===y?' selected':'')+'>'+y+'</option>').join('');
    renderBars(current,primary,spy,qqq);
    renderFocus(current,primary[0],spy);
    renderMatrix();
    renderAlternatives(current,choices);
    const match=payload.cash.filter(r=>r.window===period && r.rule===rule);
    const names={exit:'Trend exits',same_cash:'Matched cash',reset:'Reset weights'};
    el('risk-rule').textContent=rules[rule][0]+' · '+windows[period]+' · Trend exits move a slot to cash when its stock closes at or below its 200-session average on the signal date.';
    el('cash-check').innerHTML=table(['Monthly policy','Average cash target','Net return','Max drawdown','Sharpe'],
      match.map(r=>'<tr><td>'+names[r.control]+'</td><td>'+((1-r.avg_equity)*100).toFixed(1)+'%</td><td>'+pct(r.total)+
        '</td><td>'+pct(r.drawdown)+'</td><td>'+r.sharpe.toFixed(2)+'</td></tr>'),'Monthly exits and cash');
    renderYears();
    renderReviews();
  }
  function download(kind){
    const results=kind==='results';
    const items=results ? rows.map(({years,reviews,...metrics})=>metrics) :
      current.reviews.map(r=>({window:current.window,rule:current.rule,mode:current.mode,freq:current.freq,...r}));
    const fields=Object.keys(items[0]);
    const quote=x=>'"'+String(x??'').replace(/"/g,'""')+'"';
    const body=[fields.join(','),...items.map(r=>fields.map(k=>quote(r[k])).join(','))].join('\r\n')+'\r\n';
    const a=document.createElement('a');
    a.href=URL.createObjectURL(new Blob([body],{type:'text/csv;charset=utf-8'}));
    a.download='strata-schedules-'+(results?'summary':current.rule+'-'+current.window+'-'+current.mode+'-'+current.freq)+'-raw.csv';
    a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),5000);
  }
  root.addEventListener('change',event=>{
    if (event.target.id==='year') {renderYears();renderReviews()}
    else draw();
  });
  root.addEventListener('click',event=>{
    const button=event.target.closest('button');
    if (!button) return;
    const data=button.dataset;
    if (data.export) {download(data.export);return}
    if (data.measure) {measure=data.measure;renderMatrix();return}
    if (data.year) {
      el('year').value=data.year;
      renderYears();renderReviews();
      el('ledger').scrollIntoView({block:'start'});
      el('year').focus({preventScroll:true});
      return;
    }
    const isChart=el('comparison').contains(button);
    if (data.schedule) el('schedule').value=data.schedule;
    if (data.rule) el('rule').value=data.rule;
    draw();
    if (isChart) {
      el('comparison').querySelector('[aria-pressed=true]').focus({preventScroll:true});
    } else {
      el('window').parentElement.parentElement.scrollIntoView({block:'start'});
      el(data.rule?'rule':'schedule').focus({preventScroll:true});
    }
  });
  draw();
};

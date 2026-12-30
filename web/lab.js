// Each path includes turnover costs. Scaling an existing account preserves
// prior holdings and avoids charging a second entry fee at the range boundary.
(() => {
  'use strict';
  const palette = {active:'#3168f5',spy:'#099f83',qqq:'#e9972c',original:'#8963d9',previous:'#8963d9',leaders:'#c85087'};
  const short = {spy:'SPY',qqq:'QQQ',original:'Original Strata',leaders:'Prior top 10'};
  const yr = date => Number(date.slice(0,4));
  const count = v => Number.isFinite(v) ? v.toLocaleString('en-US') : '—';
  const points = v => (v > 0 ? '+' : '') + (v*100).toFixed(2).replace('-','−') + ' pp';
  const colorFor = m => m.group==='Stock' ? '#354769' : palette[m.id] || palette.active;
  const titleFor = m => esc(short[m.id] || m.name);
  const rank = v => Number.isFinite(v) ? v.toFixed(1) : '—';
  const showDate = s => /^\d{4}-\d{2}-\d{2}/.test(s) ? when(s.slice(0,10)) : esc(s);
  const defaultFees = 'Portfolios include 10 bps per dollar bought or sold. ETFs and individual stock comparisons exclude trading costs.';
  let observer;

  function rebased(model, dates, first, capital) {
    const base = model.curve[first];
    const values = model.curve.slice(first,first+dates.length).map(v=>capital * (v/base));
    const ratios = values.map(v=>v/capital - 1);
    let peak = capital;
    const drawdowns = values.map(v=>{peak=Math.max(peak,v);return v/peak-1});
    const days = (Date.parse(dates.at(-1))-Date.parse(dates[0]))/86400000;
    const annual = {};
    let entry = capital;
    for(let i=1; i<dates.length; i++) {
      if(i===dates.length-1 || yr(dates[i])!==yr(dates[i+1])) {
        annual[yr(dates[i])] = values[i]/entry-1;
        entry = values[i];
      }
    }
    return {values, ratios, drawdowns, annual, end:values.at(-1), ret:ratios.at(-1),
      draw:Math.min(...drawdowns), cagr:(1+ratios.at(-1))**(365.2425/days)-1};
  }

  function plot(host, dates, lines, mode) {
    const width = host.clientWidth, height = host.clientHeight;
    if(!width || !height) return;
    const cash = mode==='values', narrow=width<480;
    const format = v => cash ? usd(v) : pct(v);
    const compact = new Intl.NumberFormat('en-US',{notation:'compact',maximumFractionDigits:2});
    const tick = v => cash ? '$'+compact.format(v) : +(100*v).toFixed(1)+'%';
    const max = Math.max(...lines.map(l=>Math.max(...l.series)));
    const min = Math.min(...lines.map(l=>Math.min(...l.series)));
    const rough = (max-min)/5 || 1;
    const unit = 10**Math.floor(Math.log10(rough));
    const step = unit*([1,1.5,2,2.5,3,4,5,6,8,10].find(k=>k*unit>=rough)||10);
    const low = Math.floor(min/step)*step, high = Math.max(low+step,Math.ceil(max/step)*step);
    const left = Math.max(narrow?37:47, Math.max(tick(high).length,tick(low).length)*(narrow?6:7)+10);
    const w=width-left-13, h=height-42, top=11, last=dates.length-1;
    const x = i=>left+w*i/last, y = v=>top+h*(high-v)/(high-low);
    let svg = `<svg width="${width}" height="${height}" aria-hidden="true">
      <defs><linearGradient id="lab-fill" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#5885ff" stop-opacity=".2"/>
      <stop offset="1" stop-color="#5885ff" stop-opacity=".015"/></linearGradient></defs>`;
    for(let i=0; i<=Math.round((high-low)/step); i++) {
      const v=low+i*step;
      svg+=`<text x="${left-9}" y="${y(v)+4}" text-anchor="end">${tick(v)}</text>
        <path d="M${left} ${y(v)}h${w}" stroke="#e3e8f1" stroke-dasharray="${i?'4 4':'none'}"/>`;
    }
    const span = yr(dates.at(-1))-yr(dates[0]);
    const intervals = Math.max(2,Math.min(span>2 ? span : 6,Math.floor(w/100)));
    for(let j=0;j<=intervals;j++) {
      const i=Math.round(j*last/intervals);
      const stamp = new Date(dates[i]).toLocaleDateString('en-US',{month:'short',year:'numeric',timeZone:'UTC'});
      svg+=`<text x="${x(i)}" y="${height-4}" text-anchor="${j===0?'start':j===intervals?'end':'middle'}">${stamp}</text>`;
    }
    const paths = lines.map(({series,color},j)=>{
      const d=line(series,w,h,low,high);
      if(!j && mode!=='drawdowns') svg+=`<path transform="translate(${left} ${top})" d="${d} V${h}H0Z" fill="url(#lab-fill)"/>`;
      return `<path transform="translate(${left} ${top})" d="${d}" fill="none" stroke="${color}" stroke-width="${j?1.75:2.55}" stroke-linejoin="round"/>
        <circle cx="${x(last)}" cy="${y(series[last])}" r="4.2" fill="${color}" stroke="white" stroke-width="1.5"/>`;
    });
    host.innerHTML = svg+paths.reverse().join('')+'<g></g></svg><div class="tip" aria-live="polite" hidden></div>';
    const guide=host.querySelector('g'), tip=host.querySelector('.tip');
    let index=last;
    function show(i){
      index=Math.max(0,Math.min(last,i));
      const X=x(index);
      guide.innerHTML=`<path d="M${X} ${top}v${h}" stroke="#8290a6" stroke-dasharray="3 3"/>`+
        lines.map(l=>`<circle cx="${X}" cy="${y(l.series[index])}" r="4" fill="${l.color}" stroke="#fff" stroke-width="1.5"/>`).join('');
      tip.innerHTML=`<b>${when(dates[index])}</b>`+
        lines.map(l=>`<div>${dots(l.color)}<span>${l.title}</span><b>${format(l.series[index])}</b></div>`).join('');
      tip.hidden=false;
      const pos=X>width/2 ? X-tip.offsetWidth-12 : X+12;
      tip.style.left=Math.max(0,Math.min(width-tip.offsetWidth,pos))+'px';
    }
    host.onpointermove=host.onpointerdown=e=>show(Math.round((e.clientX-host.getBoundingClientRect().left-left)*last/w));
    host.onblur=host.onpointerleave=()=>{tip.hidden=true; guide.innerHTML=''};
    host.onkeydown=e=>{
      if(e.key==='ArrowLeft'||e.key==='ArrowRight'){
        e.preventDefault(); show(index+(e.key==='ArrowLeft'?-1:1));
      }else if(e.key==='Escape')host.onblur();
    };
  }

  function exportPicks(model, years) {
    const factors=[...new Set(years.flatMap(y=>model.picks[y].flatMap(p=>Object.keys(p.factors))))];
    const rows=[['model','year','order','ticker','name','sector','score','initial_weight','gross_return',...factors],
      ...years.flatMap(y=>model.picks[y].map((p,i)=>[model.name,y,i+1,p.ticker,p.name,p.sector,p.score,
        1/model.picks[y].length,p.ret,...factors.map(f=>p.factors[f])]))];
    const field = v => {
      const raw=String(v??'');
      const safe=typeof v==='string' && /^[=+@\-\t\r]/.test(raw) ? "'"+raw : raw;
      return '"'+safe.replaceAll('"','""')+'"';
    };
    const blob=new Blob([rows.map(row=>row.map(field).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'});
    const a=document.createElement('a');
    a.href=URL.createObjectURL(blob);
    a.download='strata-lab-'+model.id+'-'+(years.length>1?years[0]+'-'+years.at(-1):years[0])+'.csv';
    a.click();
    setTimeout(()=>URL.revokeObjectURL(a.href),5000);
  }

  window.renderLab = function renderLab(container, labData) {
    observer?.disconnect();
    const {models,dates:allDates,meta}=labData;
    const review=!!meta.review, targets=!!meta.targets, adjustable=review||targets;
    let fees=defaultFees;
    const benchmarks=models.filter(m=>m.group==='Benchmark');
    const choices=models.filter(m=>!['Stock','Benchmark'].includes(m.group));
    const stocks=models.filter(m=>m.group==='Stock');
    let extra=null;
    const lookup=Object.fromEntries(models.map(m=>[m.id,m]));
    const allYears=[...new Set(allDates.slice(1).map(yr))];
    const lastYear=allYears.at(-1);
    const testEnd=Number(meta.test.match(/\d{4}/g).at(-1));
    const yearLabel=y=>y===lastYear && y>testEnd && +allDates.at(-1).slice(8)<28 ? y+' YTD' : String(y);
    const defaults={start:allYears[0], end:testEnd, capital:10000, ...(adjustable?{bps:10}:{})};
    const state={...defaults};
    const visible=new Set(['spy','qqq']);
    let active=lookup.ensemble || choices[0], mode='values', currentYear=testEnd, breakdown='summary';
    let results,dates,years;
    container.innerHTML='<div class="model-lab"></div>';
    const root=container.firstElementChild;
    const get=q=>root.querySelector(q);

    function scaled(m){
      const ratios=m.ratios?.[state.bps];
      return ratios?{curve:m.curve.map((v,i)=>v*(ratios[yr(allDates[i])]??1))}:m;
    }
    function trailing(){
      const first=allDates.indexOf(meta.trailing);
      const dates=allDates.slice(first);
      return `<details class="forecast-audit trailing"><summary>Latest five years · ${when(dates[0])} – ${when(dates.at(-1))}</summary>
        <p class="intro">This separate window includes part of 2026. It uses the selected capital and trading costs. Apple, Microsoft and Nvidia were chosen with hindsight.</p>
        <div class="scroll"><table><thead><tr><th>Portfolio</th><th>Ending value</th><th>Total return</th><th>Annualized</th><th>Max drawdown</th></tr></thead>
        <tbody>${models.map(m=>{
          const r=rebased(scaled(m),dates,first,state.capital);
          return `<tr><td>${titleFor(m)}</td><td>${usd(r.end)}</td><td>${gain(r.ret)}</td><td>${pct(r.cagr)}</td><td>${pct(r.draw)}</td></tr>`;
        }).join('')}</tbody></table></div></details>`;
    }

    function update() {
      const first=allDates.findIndex(d=>yr(d)===state.start)-1;
      const end=allDates.findLastIndex(d=>yr(d)===state.end);
      dates=allDates.slice(first,end+1);
      years=allYears.filter(y=>y>=state.start&&y<=state.end);
      if(targets)fees=`Forecast portfolios pay ${state.bps} bps per dollar traded. Earlier refit and prior top 10 use 10 bps. ETFs and single stocks exclude costs.`;
      if(review)fees=`Reviewed accounts pay ${state.bps} bps per dollar bought or sold. Earlier ensemble and prior top 10 keep 10 bps. ETFs and individual stocks exclude trading costs.`;
      results=Object.fromEntries(models.map(m=>{
        return [m.id,rebased(scaled(m),dates,first,state.capital)];
      }));
    }

    function periodSelector() {
      const ranges = [[defaults.start,defaults.end],[defaults.start,lastYear],...allYears.map(y=>[y,y]),[state.start,state.end]];
      const entries = new Set(ranges.map(r=>r.join('-')));
      const title=(a,b)=>a===b?yearLabel(a):a+' – '+yearLabel(b);
      return `<label class="btn lab-period">${icon('calendar')}${title(state.start,state.end)}${icon('chevron',15)}
        <select aria-label="Lab simulation period" data-lab-period>${[...entries].map(k=>{
          const [a,b]=k.split('-').map(Number);
          return `<option value="${k}" ${a===state.start&&b===state.end?'selected':''}>${title(a,b)}</option>`;
        }).join('')}</select></label>`;
    }

    function chooser() {
      const groups=[...new Set(choices.map(m=>m.group))];
      return `<section class="card lab-models"><div class="row"><h2>Models</h2><small>Total return</small></div>
        ${groups.map(g=>`<div class="lab-group"><div>${esc(g)}</div>${choices.filter(m=>m.group===g).map(m=>{
          const r=results[m.id];
          return `<button data-lab-model="${esc(m.id)}" aria-pressed="${m===active}">
            <i></i><span>${esc(m.name)}</span>${spark(r.ratios,m===active?'#3168f5':'#99aac6')}${gain(r.ret)}</button>`;
        }).join('')}</div>`).join('')}
        ${targets?forecastNote():review?reviewNote():''}</section>`;
    }

    function chartPanel(){
      const r=results[active.id];
      return `<section class="card lab-performance">
        <div class="row"><h2><label class="lab-active">${titleFor(active)} ${icon('chevron',17)}
          <select aria-label="Select lab model" data-lab-choice>${choices.map(m=>`<option value="${esc(m.id)}" ${m===active?'selected':''}>${esc(m.name)}</option>`).join('')}</select>
        </label></h2>${toggle('lab-mode',[['values','Value'],['ratios','Return'],['drawdowns','Drawdown']],mode)}</div>
        <p>${esc(active.description)}</p>
        <div class="lab-summary" aria-live="polite">
          <div><small>Ending value</small><strong>${usd(r.end)}</strong></div>
          <div><small>Total return</small><strong class="${cls(r.ret)}">${pct(r.ret)}</strong></div>
          <div><small>Max drawdown</small><strong>${pct(r.draw)}</strong></div>
        </div>
        <div class="legend lab-legend"><b>${dots(palette.active)}${titleFor(active)}</b>${benchmarks.map(m=>
          `<button aria-pressed="${visible.has(m.id)}" data-lab-line="${esc(m.id)}"><span style="--color:${colorFor(m)}">${icon('check',13)}</span>${titleFor(m)}</button>`).join('')}
          <label class="lab-extra">${extra?dots(colorFor(extra)):''}<select aria-label="Compare one high-performing stock" data-lab-extra>
           <option value="">+ Compare stock</option>
           ${stocks.map(m=>`<option value="${esc(m.id)}" ${extra===m?'selected':''}>${titleFor(m)}</option>`).join('')}</select></label></div>
        ${extra?'<small class="lab-hindsight">These comparison stocks were chosen with hindsight. Their returns exclude trading costs.</small>':''}
        <div class="lab-chart" role="img" tabindex="0" aria-label="Daily results. Use the left and right arrow keys to inspect dates."></div>
        <div class="row lab-caption"><small>From ${amount(state.capital)} · ${when(dates[0])} – ${when(dates.at(-1))}</small>
          <button class="link" data-lab-jump="picks">See picks ${icon('arrow',15)}</button></div>
      </section>`;
    }

    function drawChart() {
      const host=get('.lab-chart');
      if(!host?.isConnected) return;
      const lines=[active,...benchmarks.filter(m=>visible.has(m.id)),...(extra?[extra]:[])].map(m=>({
        title:titleFor(m),color:colorFor(m),series:results[m.id][mode]
      }));
      plot(host,dates,lines,mode);
    }

    function comparisonRows(){
      const others=breakdown==='all' ? choices.filter(m=>m!==active) : [];
      const all=[active,...others,...benchmarks,...(extra?[extra]:[])];
      const name=m=>`<td>${dots(others.includes(m)?'#a3b1cb':colorFor(m))}<b>${titleFor(m)}</b></td>`;
      if(breakdown==='annual'){
        return `<div class="scroll"><table><thead><tr><th>Portfolio</th>${years.map(y=>`<th>${yearLabel(y)}</th>`).join('')}</tr></thead>
          <tbody>${all.map(m=>`<tr>${name(m)}${years.map(y=>`<td>${gain(results[m.id].annual[y])}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
          <p class="note">Each column shows one year’s return, measured from the previous December close. ${fees}</p>`;
      }
      return `<div class="scroll"><table><thead><tr><th>Portfolio</th><th>Ending value</th><th>Total return</th><th>vs. SPY</th><th>Annualized</th><th>Max drawdown</th></tr></thead>
        <tbody>${all.map(m=>{
          const r=results[m.id],diff=r.ret-results.spy.ret;
          return `<tr>${name(m)}<td>${usd(r.end)}</td><td>${gain(r.ret)}</td>
            <td>${m.id==='spy'?'—':points(diff)}</td><td>${pct(r.cagr)}</td><td>${pct(r.draw)}</td></tr>`;
        }).join('')}</tbody></table></div>
        <p class="note">Differences from SPY are in percentage points. Annualized returns use the exact number of days. ${fees}</p>`;
    }

    function comparison(){
      return `<section class="card tableCard lab-compare">
        <div class="row"><h2>Market comparison</h2>
          ${toggle('lab-breakdown',[['summary','Summary'],['annual','By year'],['all','All models']],breakdown)}</div>
        <div class="lab-rows">${comparisonRows()}</div>${targets?trailing():""}</section>`;
    }

    function diagnostics(){
      if(!meta.audit)return '';
      const {sensitivity,random}=meta.audit;
      const stats=[['5th percentile',random.p05],['Median',random.median],['95th percentile',random.p95]];
      const mentions=sensitivity.find(s=>s.scenario.startsWith('Most mentioned'));
      const sentiment=sensitivity.find(s=>s.scenario==='Sentiment model');
      const caution=mentions?.total>sentiment?.total
        ? 'Ranking stocks by the number of matched news clusters alone beat the sentiment model. Attention may explain some of the gains.'
        : 'The mention-count rule ranks stocks by the number of matched news clusters alone, ignoring tone.';
      const open=get('.lab-audit')?.open;
      return `<details class="card tableCard lab-audit" ${open?'open':''}>
        <summary><span>Model diagnostics</span>
          <small>Fixed period · ${esc(meta.test)}</small>${icon('chevron',18)}</summary>
        <p class="intro">These checks use the full ${esc(meta.test)} period regardless of your simulation settings. We chose the scenarios after reviewing the results, so they cannot establish a predictive edge.</p>
        <div class="lab-checks">
          <section>
            <h3>News sensitivity</h3>
            <div class="scroll"><table aria-label="News sensitivity">
              <thead><tr><th>Scenario</th><th>Total return</th><th>Stress return</th><th>Max drawdown</th></tr></thead>
              <tbody>${sensitivity.map(row=>`<tr><td>${esc(row.scenario)}</td><td>${gain(row.total)}</td>
                <td>${gain(row.stress)}</td><td>${pct(row.drawdown)}</td></tr>`).join('')}</tbody>
            </table></div>
            <p>${caution} All rows use stocks with recent GDELT tone data. The two exclusion rows successively remove platforms and other names that may appear in unrelated coverage.</p>
            <p>When quotes stop before year-end, the base case keeps the last price and writes off identified bank failures. The stress case values every such holding at zero after its last quote. Drawdowns use the base case.</p>
          </section>
          <section>
            <h3>${count(random.trials)} random portfolios</h3>
            <p>Each year, random rankings selected 12 equally weighted stocks eligible for the ensemble, with up to two per sector and one per issuer. Returns include 10 bps per dollar traded.</p>
            <dl>${stats.map(([label,value])=>`<div><dt>${label}</dt><dd>${pct(value)}</dd></div>`).join('')}</dl>
            <p><b>${pct(random.belowEnsemble,2,false)}</b> of the random portfolios earned less than the ensemble. All trials share the same five market years. This comparison describes those years only.</p>
          </section>
        </div>
      </details>`;
    }

    const explanations={
      Momentum:'Relative strength of past price trends.',
      Fundamentals:'Financial measures from company reports.',
      Value:'Valuation relative to other eligible stocks.',
      Sentiment:'Tone of the available historical text.',
      Risk:'A higher rank means lower historical volatility.'
    };
    function factorCard(p){
      const fields=Object.entries(p.factors);
      return `<div class="lab-factor-detail">
        <div class="row"><b>${esc(p.name)} · ${esc(p.sector)}</b><small>Ranks out of 100</small></div>
        ${p.status&&p.status!=='observed'?`<p class="walk-status">Accounting · ${esc(p.status)}</p>`:''}
        <div class="lab-bars">${fields.map(([f,v])=>`<div>
          <div class="factor"><div class="row"><b>${esc(f)}</b><span>${rank(v)}</span></div>
          <i style="width:${Number.isFinite(v)?v:0}%"></i></div><small>${esc(explanations[f]||'')}</small>
        </div>`).join('')}</div>
      </div>`;
    }

    function holdings(){
      const picks=active.picks[currentYear];
      if(!picks?.length||picks.length>20||new Set(picks.map(p=>p.ticker)).size!==picks.length)
        return '<p class="note">No verified portfolio for this period.</p>';
      if(targets)return forecastPicks(picks);
      const factors=[...new Set(picks.flatMap(p=>Object.keys(p.factors)))];
      const cells = p=>factors.map(f=>{
        const v=p.factors[f];
        return `<td class="lab-rank"><span style="--int:${Number.isFinite(v)?v/100:0}" title="${esc(f)} · ${rank(v)}">${rank(v)}</span></td>`;
      }).join('');
      return `<div class="row"><h2>Annual picks</h2><button class="link" data-lab-export="current">${icon('download',16)} Export ${currentYear} picks</button></div>
        <div class="lab-yearbar">${years.map(y=>`<button data-lab-year="${y}" aria-pressed="${currentYear===y}">
          ${yearLabel(y)} ${gain(results[active.id].annual[y])}</button>`).join('')}</div>
        <p class="lab-allocation"><b>${titleFor(active)} · ${yearLabel(currentYear)}</b> &nbsp; ${picks.length} of 20 slots · ${pct(1/picks.length,2,false)} at entry per stock. ${review?`<b>${picks.filter(p=>p.ret>results.spy.annual[currentYear]).length} of ${picks.length}</b> beat SPY before costs.`:''} Select a holding to inspect its ranks.</p>
        <div class="scroll"><table class="lab-holdings">
          <thead><tr><th>Holding</th><th>Score</th>${factors.map(f=>`<th class="lab-rank">${esc(f)}</th>`).join('')}<th>Return</th></tr></thead>
          <tbody>${picks.map((p,i)=>`<tr data-lab-stock="${i}">
            <td><button aria-expanded="false" aria-controls="lab-detail-${i}">${icon('chevron',15)}
            ${stock(p.ticker,p.name)}</button></td><td><b>${rank(p.score)}</b></td>${cells(p)}<td>${gain(p.ret)}</td></tr>
            <tr id="lab-detail-${i}" hidden><td colspan="${factors.length+3}">${factorCard(p)}</td></tr>`).join('')}</tbody></table></div>
        <p class="note">Annual returns include trading costs. Individual stock returns exclude them. Darker cells indicate higher factor ranks on a 0–100 scale. A dash means unavailable. Ranks describe the stock at selection and do not measure each factor’s impact on the model.
        ${years.length>1?`<button class="link" data-lab-export="all">${icon('download',15)} Export picks for all ${years.length} years</button>`:''}</p>`;
    }

    function forecastNote(){
      const a=meta.fits.find(t=>t.year===(active.id==='frozen'?2021:state.end));
      const unpriced=years.flatMap(y=>active.picks[y]).filter(p=>p.status.includes('last mark'));
      return `<div class="walk-note"><small>Fit for ${a.year} · ${a.months} months</small>
        <div class="row"><b>${count(a.terminal_rows)} returns</b><small>${count(a.terminal_missing)} omitted</small></div>
        <p>${unpriced.length?`<b>Stale prices</b> · ${unpriced.map(p=>esc(p.ticker)).join(', ')} held at last close. Treat these results as provisional.`:
        'Each model selects 12 stocks, with one per issuer and up to two per industry group.'}</p>
        <button class="link" data-lab-jump="paper">2027 paper account ${icon('arrow',15)}</button></div>`;
    }

    function forecastPicks(picks){
      const first=picks[0];
      const won=picks.filter(p=>p.ret>results.spy.annual[currentYear]).length;
      return `<div class="row"><h2>Annual picks</h2>
        <button class="link" data-lab-export="current">${icon('download',16)} Export ${currentYear} picks</button></div>
        <div class="lab-yearbar">${years.map(y=>`<button data-lab-year="${y}" aria-pressed="${currentYear===y}">
          ${yearLabel(y)} ${gain(results[active.id].annual[y])}</button>`).join('')}</div>
        <p class="lab-allocation"><b>${titleFor(active)} · ${yearLabel(currentYear)}</b> &nbsp; ${picks.length} of 20 slots · ${pct(1/picks.length,2,false)} each at entry.
        <b>${won} of ${picks.length}</b> beat SPY before costs. Select a stock to see its source dates.</p>
        <div class="scroll"><table class="lab-holdings forecast-holdings">
          <thead><tr><th>Holding</th><th>Chance vs. SPY</th><th>Upside · P80</th><th>Est. drawdown</th><th>Actual drawdown</th><th>Return</th></tr></thead>
          <tbody>${picks.map((p,i)=>`<tr data-lab-stock="${i}">
           <td><button aria-expanded="false" aria-controls="lab-detail-${i}">${icon('chevron',15)}
             ${stock(p.ticker,p.name)}</button></td>
           <td><b>${pct(p.beat_prob,1,false)}</b></td><td>${pct(p.upside,1)}</td>
           <td>${pct(-p.downside,1)}</td><td>${p.loss==null?'—':pct(-p.loss,1)}</td>
           <td>${gain(p.ret)}${p.status==='observed'?'':' *'}</td></tr>
           <tr id="lab-detail-${i}" hidden><td colspan="6"><div class="lab-factor-detail">
            <b>${esc(p.sector)}</b> · ${esc(p.security_id)} · Combined score ${rank(p.score)}/100 · Valuation ${esc(p.status)}
            <br>Classification ${p.classification_date?when(p.classification_date):'unavailable'} · Filing ${p.filing_date?when(p.filing_date):'unavailable'} · News screen ${p.news_date?when(p.news_date):'unavailable'}
           </div></td></tr>`).join('')}</tbody></table></div>
        <p class="note">Forecasts use data through ${when(first.signal)}. Entry was at the ${when(first.entry)} close. Upside is an optimistic one-year return that the model expects the stock to exceed about 20% of the time. Drawdown measures the worst peak-to-trough decline. Stock returns exclude costs. A dash indicates an incomplete year or price history.
        ${picks.some(p=>p.status!=='observed')?`<br>* ${picks.filter(p=>p.status!=='observed').map(p=>esc(p.ticker)+' · '+esc(p.status)).join(' &nbsp; ')}`:''}
        ${years.length>1?`<button class="link" data-lab-export="all">${icon('download',15)} Export all ${years.length} years</button>`:''}</p>`;
    }

    function forecastTraining(){
      const v=meta.validation.at(-1), c=meta.coverage, paper=meta.paper;
      const metrics=[['Chance of beating SPY','Brier score','brier',v.measured],
        ['Upside · P80','Quantile loss','pinball',v.measured],['Peak-to-trough loss','Root mean square error','rmse',v.paths]];
      const metric=(v,k)=>k==='rmse'?pct(v,2,false):v.toFixed(4);
      const annual=meta.validation.slice(0,-2);
      return `<section class="card tableCard lab-training walk-training">
        <div class="row"><h2>Forecast accuracy</h2><small>Rolling fits · 2021–2025</small></div>
        <p class="intro">We scored all ${count(v.candidates)} candidates across five annual decisions, including stocks that were never picked. Each baseline uses that year’s training history. Lower errors are better.</p>
        <div class="scroll"><table><thead><tr><th>Forecast</th><th>Measure</th><th>Scored</th><th>Model error</th><th>Baseline error</th><th>Error reduction</th></tr></thead>
        <tbody>${metrics.map(([key,label,k,n])=>`<tr><td><b>${key}</b></td><td>${label}</td><td>${count(n)}</td>
          <td>${metric(v[k],k)}</td><td>${metric(v['prior_'+k],k)}</td><td>${gain(1-v[k]/v['prior_'+k])}</td></tr>`).join('')}</tbody></table></div>
        <p class="note">On average the model gave stocks a ${pct(v.predicted_beats,1,false)} chance of beating SPY. In practice ${pct(v.realized_beats,1,false)} did. Annual returns fell at or below the upside estimate ${pct(v.below_upper,1,false)} of the time, compared with an 80% target. Probability calibration increased Brier error from ${v.raw_brier.toFixed(4)} to ${v.brier.toFixed(4)}.</p>
        <details class="forecast-audit"><summary>Inspect each year and probability range</summary>
        <div class="scroll"><table><thead><tr><th>Year</th><th>Scored</th><th>Brier score</th><th>Quantile loss</th><th>Drawdown error</th><th>Beat SPY</th></tr></thead>
        <tbody>${annual.map(f=>`<tr><td>${f.period}</td><td>${f.measured} / ${f.candidates}</td><td>${f.brier.toFixed(4)}</td><td>${f.pinball.toFixed(4)}</td><td>${pct(f.rmse,2,false)}</td><td>${pct(f.realized_beats,1,false)}</td></tr>`).join('')}</tbody></table></div>
        <p class="note">2016–2020 supplied early validation forecasts. From 2020 onward, each fit adjusts its probabilities using three earlier annual predictions with known outcomes. The five groups below divide 2021–2025 candidates by predicted probability, lowest to highest.</p>
        <div class="scroll"><table><thead><tr><th>Group</th><th>Scored</th><th>Avg. probability</th><th>Beat SPY</th></tr></thead>
        <tbody>${meta.calibration.map(g=>`<tr><td>${g.quintile}</td><td>${count(g.n)}</td><td>${pct(g.estimated,1,false)}</td><td>${pct(g.observed,1,false)}</td></tr>`).join('')}</tbody></table></div></details>
      </section>
      <section class="card tableCard walk-training">
        <div class="row"><h2>Training history</h2><small>105 inputs · Three LightGBM models</small></div>
        <p class="intro">The first test fit recovered ${count(c.recovered)} missing outcomes. Among companies leaving the index, ${pct(c.new_exit[0].rate,1,false)} of observations still lack returns, down from ${pct(c.old_exit[0].rate,1,false)}. The rate for stocks that stayed was ${pct(c.new_exit[1].rate,1,false)}. This imbalance can bias every forecast.</p>
        <div class="scroll"><table><thead><tr><th>Fit</th><th>Training through</th><th>Months</th><th>Returns</th><th>Missing</th><th>Full paths</th><th>Calibration years</th></tr></thead>
        <tbody>${meta.fits.filter(f=>f.year>=2021).map(f=>`<tr><td><b>${f.year}</b></td><td>${when(f.through)}</td><td>${f.months}</td><td>${count(f.terminal_rows)}</td><td>${count(f.terminal_missing)}</td><td>${count(f.risk_rows)}</td><td>${f.calibration_years.join(' · ')}</td></tr>`).join('')}</tbody></table></div>
        <p class="note">Each row uses monthly observations of historical S&amp;P 500 constituents. Overlapping years share market conditions. Inputs include prices, SEC filings, sampled GDELT news and economic releases. Social posts are excluded from training. Dated company identifiers and historical industries set allocation limits. The fixed fit uses the 2021 row throughout. The lower-risk account omits at least one Duke Realty dividend because the archive lacks the adjustment. The upside account assumes a full loss on Silicon Valley Bank.</p>
      </section>
      ${paperPanel(paper)}`;
    }

    function paperPanel(p){
      const status=p.recorded?(p.asof?'Marked through '+when(p.asof):'Awaiting entry'):(p.sealed?'Model sealed':'Awaiting seal');
      return `<section class="card tableCard walk-training lab-paper">
        <div class="row"><h2>2027 paper account</h2><span class="badge">${status}</span></div>
        <p class="intro">The combined model gets one decision after the December 30, 2026 close and before the next open. The $10,000 simulation uses 12 equal positions at the December 31 close and charges 10 bps on purchases. No brokerage orders are sent.</p>
        ${p.recorded?`<div class="scroll"><table><thead><tr><th>Position</th><th>Group</th><th>Chance vs. SPY</th><th>Upside · P80</th><th>Est. drawdown</th></tr></thead>
        <tbody>${p.picks.map(r=>`<tr><td><b>${esc(r.ticker)}</b></td><td>${esc(r.sector)}</td><td>${pct(r.beat_prob,1,false)}</td><td>${pct(r.upside,1)}</td><td>${pct(-r.downside,1)}</td></tr>`).join('')}</tbody></table></div>`:
          '<p class="intro">No decision recorded in this snapshot. No forward return is available.</p>'}
        ${p.asof?`<div class="scroll"><table><thead><tr><th>Account</th><th>Latest value</th><th>Since entry</th></tr></thead><tbody>${['paper','SPY','QQQ'].map(k=>`<tr><td>${k==='paper'?'Combined':k}</td><td>${usd(p.values[k])}</td><td>${gain(p.returns[k])}</td></tr>`).join('')}</tbody></table></div>
          ${p.events?.length?'<p class="note">Review price exceptions in the paper record before interpreting these values.</p>':''}`:''}
        ${p.sealed?`<p class="note">Sealed ${when(p.sealed.slice(0,10))} · SHA-256 <code>${esc(p.digest)}</code>${p.recorded?' · Recorded '+esc(p.recorded):''}<br>Local checksums detect edits. An independent timestamp is needed to verify timing.</p>`:''}
      </section>`;
    }

    function reviewNote(){
      const a=meta.training.find(t=>t.year===state.end);
      return `<div class="walk-note"><small>Annual fit · ${a.year}</small>
       <div class="row"><b>${count(a.rows)} training rows</b><small>${count(a.omitted)} omitted</small></div>
       <p>Missing outcomes occurred in <b>${pct(a.left_rate,1,false)}</b> of examples for stocks that left the index during the year, versus <b>${pct(a.stayed_rate,1,false)}</b> for stocks that stayed.</p>
       <button class="link" data-lab-jump="training">Inspect data quality ${icon('arrow',15)}</button></div>`;
    }
    function reviewedTraining(){
      const fits=meta.training.filter(t=>years.includes(t.year)), check=meta.accounting;
      const item=meta.changes.find(t=>t.model==='ensemble');
      return `<section class="card tableCard lab-training walk-training">
        <div class="row"><h2>Annual training history</h2><small>105 inputs · five models</small></div>
        <p class="intro">We refit each December using completed 12-month returns. The last outcome must precede the signal. Orders are simulated at the next session’s close. Fixed training always reuses the 2021 fit.</p>
        <div class="scroll"><table><thead><tr><th>Portfolio</th><th>Last outcome</th><th>Signal date</th><th>Trade date</th><th>Fit rows</th><th>Omitted</th><th>Eligible</th><th>SEC filing</th><th>News tone</th><th>Rank IC</th></tr></thead>
        <tbody>${fits.map(t=>`<tr><td><b>${yearLabel(t.year)}</b></td><td>${when(t.last_outcome)}</td><td>${when(t.signal)}</td><td>${when(t.entry)}</td>
         <td>${count(t.rows)}</td><td>${count(t.omitted)}</td><td>${t.candidates} / ${t.members}</td><td>${t.financials}</td><td>${t.news}</td><td>${t.rank_ic==null?'Pending':t.rank_ic.toFixed(3)}</td></tr>`).join('')}</tbody></table></div>
         <p class="note">Rank IC measures how closely the annual ensemble’s scores tracked realized returns across stocks with known outcomes. Zero means no rank correlation. A negative value means the higher-ranked names tended to do worse. A partial year has no completed score. SEC and news counts show eligible stocks with a lagged filing or current monthly news match.</p>
         </section>
         <section class="card tableCard walk-training">
          <div class="row"><h2>Missing outcomes</h2><small>LightGBM sensitivity</small></div>
          <p class="intro">Unknown outcomes stay out of the main fit. In two stress tests, we retrain one model with each unknown return ranked either last or first for its month. The last two columns show how many of its original 12 picks survive the change.</p>
          <div class="scroll"><table><thead><tr><th>Fit year</th><th>Missing if left</th><th>Missing if stayed</th><th>Rank last</th><th>Rank first</th></tr></thead>
          <tbody>${fits.map(t=>`<tr><td><b>${t.year}</b></td><td>${pct(t.left_rate,2,false)}</td><td>${pct(t.stayed_rate,2,false)}</td>
             <td>${t.low_overlap} / 12</td><td>${t.high_overlap} / 12</td></tr>`).join('')}</tbody></table></div>
          <p class="note">These groups use subsequent index departures to diagnose bias after fitting. Departure dates never enter predictions. The two extreme assumptions are sensitivity checks only.</p>
         </section>
         <section class="card tableCard walk-training">
           <div class="row"><h2>Acquisitions and accounting</h2><small>Source records</small></div>
           <p class="intro">An independent ledger matched all ${count(check.marks)} earlier account balances within $0.000001. Replacing last quotes with merger proceeds moved the original ensemble’s five-year return from ${pct(item.previous)} to ${pct(item.reviewed)} at 10 bps. Cash earns no interest. Stock consideration follows the successor’s adjusted returns.</p>
           <div class="scroll"><table><thead><tr><th>Holding</th><th>Effective date</th><th>Per share</th><th>Filed</th><th>Evidence</th></tr></thead>
           <tbody>${meta.actions.map(a=>`<tr><td><b>${esc(a.ticker)}</b></td><td>${when(a.effective)}</td>
             <td>${a.action==='cash'?usd(+a.per_share)+' cash':esc(a.per_share)+' '+esc(a.successor)}</td><td>${when(a.filed)}</td>
             <td><a class="link" style="display:inline" href="${esc(a.source)}" target="_blank" rel="noopener noreferrer">SEC 8-K ↗</a></td></tr>`).join('')}</tbody></table></div>
           <p class="note">Market quotes and adjusted returns are historical reconstructions. Sector classifications are approximate. Early exclusions and unobserved delistings can bias the fit. The partial 2026 figures end ${when(allDates.at(-1))}. For the earlier models, open <a class="link" style="display:inline" href="#lab">Model lab</a>.</p>
         </section>`;
    }
    function training(){
      if(review)return reviewedTraining();
      const timing = Number.isFinite(meta.fitSeconds) ? meta.fitSeconds.toFixed(1)+' s' : '—';
      const stats=[['Tickers',meta.companies],['Months',meta.months],['Features',meta.featureCount],['Training rows',meta.trainingRows]];
      const rows=choices.filter(m=>Number.isFinite(m.ic)||Number.isFinite(m.weight));
      return `<section class="card section lab-training"><div class="row"><h2>Training and evaluation</h2>
        <small>Fit time · ${timing}</small></div>
        <div class="lab-split">${[['Training signals',showDate(meta.firstSignal)+' – '+showDate(meta.lastTrain)],['Validation',esc(meta.validation)],['Exploratory test',esc(meta.test)]].map(([k,v])=>`<div><small>${k}</small><b>${v}</b></div>`).join('')}</div>
        <div class="lab-stats">${stats.map(([k,v])=>`<div><small>${k}</small><b>${count(v)}</b></div>`).join('')}</div>
      </section>
      <div class="method">
        <section class="card tableCard"><div class="row"><h2>Validation results</h2></div>
          <div class="scroll"><table><thead><tr><th>Model</th><th>Rank IC</th><th>Ensemble weight</th></tr></thead>
            <tbody>${rows.map(m=>`<tr><td><b>${titleFor(m)}</b></td><td>${Number.isFinite(m.ic)?m.ic.toFixed(3):'—'}</td>
            <td>${Number.isFinite(m.weight)?pct(m.weight,1,false):'—'}</td></tr>`).join('')}</tbody></table></div>
          <p class="note">Rank IC is the average monthly Spearman correlation between predicted ranks and returns over the next 12 months. Positive values favor higher-ranked stocks. Overlapping months share much of the same return history.</p>
        </section>
        <section class="card section lab-coverage"><h2>Historical coverage</h2>
          ${meta.coverage.map(c=>`<div class="factor"><div class="row"><b>${esc(c.name)}</b><span>${Number.isFinite(c.fraction)?pct(c.fraction,1,false):'—'}</span></div><i style="width:${Number.isFinite(c.fraction)?100*c.fraction:0}%"></i></div><small>${esc(c.detail)}</small>`).join('')}
          ${meta.notes.map(n=>`<p>${esc(n)}</p>`).join('')}
        </section>
      </div>`;
    }

    function simulateDialog() {
      const dialog=get('dialog');
      const opts=selected=>allYears.map(y=>`<option value="${y}" ${y===selected?'selected':''}>${yearLabel(y)}</option>`).join('');
      dialog.innerHTML=`<div class="row"><h2 id="lab-modal-title">Run simulation</h2>
        <button class="plain" aria-label="Close simulation" data-lab-close>${icon('close',19)}</button></div>
        <form><p>Scale ${titleFor(active)} and every comparison to the same starting amount. This replays existing accounts, preserving their trading costs and annual picks.</p>
        <label>Starting amount (USD)<input type="number" required min="100" max="100000000" step=".01" name="capital" value="${state.capital}"></label>
        <div class="pair">
          <label>Start year<select name="start">${opts(state.start)}</select></label>
          <label>End year<select name="end">${opts(state.end)}</select></label>
        </div>
        ${adjustable?`<label>Cost per dollar traded<select name="bps">${[0,10,25,50].map(k=>`<option value="${k}" ${k===state.bps?'selected':''}>${k} bps · ${(k/100).toFixed(2)}%</option>`).join('')}</select></label>`:''}
        <p>${review?'Costs apply to all six reviewed accounts. Benchmark costs stay fixed.':fees}</p><p class="error" role="alert" hidden></p>
        <div class="row"><button class="link" type="button" data-lab-defaults>Reset defaults</button>
        <button class="btn primary">Run simulation ${icon('arrow',16)}</button></div></form>`;
      const form=dialog.querySelector('form');
      get('[data-lab-close]').onclick=()=>dialog.close();
      get('[data-lab-defaults]').onclick=()=>{
        for(const [key,v] of Object.entries(defaults)) form.elements[key].value=v;
        get('.error').hidden=true;
      };
      form.onsubmit=e=>{
        e.preventDefault();
        const next=Object.fromEntries([...new FormData(form)].map(([key,value])=>[key,+value]));
        if(next.start>next.end) {
          get('.error').hidden=false;
          get('.error').textContent='The end year must be the same as the start year or later.';
          return;
        }
        dialog.close(); Object.assign(state,next);
        currentYear=state.end; render('[data-lab-sim]');
      };
      dialog.showModal();
    }

    function render(focus){
      observer?.disconnect();
      update();
      root.innerHTML=`<div class="pagehead">
          <h1>${targets?"Stock forecasts":review?"Training audit":"Model lab"} <span class="badge">Exploratory</span></h1>
          <div class="actions">${periodSelector()}<button class="btn primary" data-lab-sim>${icon('settings',18)} Run simulation</button></div>
        </div>
        <div class="lab-disclaimer"><p>${targets?`Annual simulation · ${state.bps} bps per trade. The historical test years were visible during development.`:review?`Simulated orders with ${state.bps} bps of trading costs. These market years were already known during development.`:`Exploratory comparisons use previously observed market years. <a class="link" style="display:inline" href="#training">See the annual retraining audit</a>.`}</p>
        <button class="link" data-lab-jump="training">${targets?"Forecast accuracy":"Training &amp; data"} ${icon('arrow',15)}</button></div>
        <div class="dashboard lab-dashboard">${chartPanel()}${chooser()}</div>
        ${comparison()}
        ${diagnostics()}
        <section class="card tableCard lab-picks" tabindex="-1">${holdings()}</section>
        ${targets?forecastTraining():training()}
        <dialog aria-labelledby="lab-modal-title"></dialog>`;
      drawChart();
      observer=new ResizeObserver((entries,watch)=>{
        if(!root.isConnected) {watch.disconnect();return}
        if(entries.length) drawChart();
      });
      observer.observe(get('.lab-chart'));
      if(focus) get(focus)?.focus({preventScroll:true});
    }

    root.onchange=e=>{
      const a=e.target.dataset;
      if('labExtra' in a){extra=stocks.find(m=>m.id===e.target.value);render('[data-lab-extra]');return}
      if('labPeriod' in a){
        [state.start,state.end]=e.target.value.split('-').map(Number);
        currentYear=state.end; render('[data-lab-period]');
      }
      if('labChoice' in a){active=lookup[e.target.value];render('[data-lab-choice]')}
    };
    root.onclick=e=>{
      const item=e.target.closest('[data-lab-stock]')||e.target.closest('button');
      if(!item)return;
      const a=item.dataset;
      if('labSim' in a)simulateDialog();
      if(a.labModel){
        active=lookup[a.labModel];render('[data-lab-model="'+CSS.escape(active.id)+'"]');
        if(get('.lab-performance').getBoundingClientRect().bottom<200)get('.lab-performance').scrollIntoView({block:'start'});
      }
      if(a.labLine){
        if(visible.has(a.labLine))visible.delete(a.labLine);else visible.add(a.labLine);
        item.setAttribute('aria-pressed',visible.has(a.labLine));
        drawChart();
      }
      if(a.labBreakdown){
        breakdown=a.labBreakdown;
        root.querySelectorAll('[data-lab-breakdown]').forEach(b=>b.setAttribute('aria-pressed',b===item));
        get('.lab-rows').innerHTML=comparisonRows();
      }
      if(a.labMode){
        mode=a.labMode;
        root.querySelectorAll('[data-lab-mode]').forEach(b=>b.setAttribute('aria-pressed',b===item));
        drawChart();
      }
      if(a.labJump)get('.lab-'+a.labJump).scrollIntoView({block:'start'});
      if(a.labYear){
        currentYear=Number(a.labYear);get('.lab-picks').innerHTML=holdings();
        get('[data-lab-year="'+currentYear+'"]').focus({preventScroll:true});
      }
      if('labStock' in a){
        const tr=item.nextElementSibling;
        tr.hidden=!tr.hidden;item.querySelector('button').setAttribute('aria-expanded',!tr.hidden);
      }
      if(a.labExport)exportPicks(active,a.labExport==='current'?[currentYear]:years);
    };
    render();
  };
})();

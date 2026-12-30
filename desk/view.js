(()=>{
const first=/*PAYLOAD*/;
const fmt=(v,d=2)=>Number.isFinite(v)?v.toLocaleString('en-US',{maximumFractionDigits:d,minimumFractionDigits:d}):'—';
const usd=x=>Number.isFinite(x)?(x<0?'−$':'$')+fmt(Math.abs(x)):'—';
const pct=x=>Number.isFinite(x)?(x>0?'+':'')+fmt(x*100)+'%':'—';
const text=t=>String(t??'').replace(/[&<>"']/g,k=>'&#'+k.charCodeAt(0)+';');
const day=t=>t?new Date(t).toLocaleDateString('en-US',{month:'short',day:'numeric',year:'numeric',timeZone:'UTC'}):'—';
const gain=(x,v=pct(x))=>'<b class="'+(x>0?'green':x<0?'red':'')+'">'+v+'</b>';
function link(u,label){
  try{let x=new URL(u);if(x.protocol==='https:')return '<a target="_blank" rel="noopener noreferrer" href="'+text(x.href)+'">'+text(label)+' ↗</a>'}catch{}
  return text(label)
}
const tab=(labels,rows)=>'<div class="scroll" tabindex="0"><table><thead><tr>'+labels.map(s=>'<th>'+s+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
const card=(title,body)=>'<section><h2>'+title+'</h2>'+body+'</section>';
const note=x=>'<p>'+x+'</p>';
const fact=(x,y)=>'<div class="fact"><span>'+x+'</span><strong>'+y+'</strong></div>';
const empty=a=>a.length?a.join(''):'<p>No observations in this capture.</p>';
const btn=(key,v,s,on=false)=>'<button data-'+key+'="'+text(v)+'" aria-pressed="'+on+'">'+s+'</button>';
const last=a=>a.history.at(-1);
function plot(a,accounts){
 const refs=[a,...accounts.filter(x=>'FG'.includes(x.id)&&a!==x)];
 if(a.history.length<2)return '';
 const calendar=[...new Set(refs.flatMap(x=>x.history.map(h=>h.date)))].sort();
 let values=refs.flatMap(x=>x.history.map(h=>h.value));
 const low=Math.min(...values,10000)*.996,high=Math.max(...values,10000)*1.004;
 const X=d=>54+calendar.indexOf(d)*494/(calendar.length-1),Y=v=>16+147*(high-v)/(high-low);
 let svg='<svg viewBox="0 0 556 193" role="img" aria-label="Paper account values in dollars">';
 for(let i=0;i<4;i++){
   let v=low+(high-low)*i/3;
   svg+='<path stroke="#e2e8f0" d="M54 '+Y(v)+' h494"/><text x="0" y="'+(Y(v)+4)+'">'+usd(Math.round(v)).split('.')[0]+'</text>';
 }
 let key='';
 refs.forEach((r,i)=>{
   const c=['#235ae6','#048471','#bf7500'][i];
   svg+='<polyline fill="none" stroke-width="2" stroke="'+c+'" points="'+r.history.map(p=>X(p.date)+','+Y(p.value)).join(' ')+'"/>';
   key+='<b style="color:'+c+'">'+text(r.id)+' '+usd(last(r)?.value)+'</b>　';
 });
 return svg+'<text x="54" y="186">'+day(calendar[0])+'</text><text text-anchor="end" x="548" y="186">'+day(calendar.at(-1))+'</text></svg>'+note(key)
}
window.showDesk=function(main){
 const host=document.createElement('div');main.replaceChildren(host);
 const root=host.attachShadow({mode:'open'}),find=s=>root.querySelector(s);
 let data=first,book='H',page='Portfolios',fail='',month='',busy=false;
 const online=/^https?:$/.test(location.protocol)&&!window.STRATA&&!window.DESK_COPY;
 /*SOURCES*/
 function portfolios(){
  const a=data.accounts.find(x=>x.id===book);
  const rows=data.accounts.slice().sort((x,y)=>{
   const current=t=>last(t)?.date===data.due?last(t).value:-1;
   return current(y)-current(x)||x.id.localeCompare(y.id)
  }).map(x=>[btn('book',x.id,'<i>'+x.id+'</i>'+text(x.name),x.id===book),
    last(x)?day(last(x).date):text(x.status),usd(last(x)?.value),gain(last(x)?last(x).value/10000-1:null)]);
  const h=data.history[book],v=last(a);
  const stats=h?'<h3>Historical comparison</h3><div class="facts">'+fact('Annual growth',pct(h.cagr))+fact('Years above SPY',h.wins+' / '+h.years)+fact('95% interval',Math.round(h.lo*100)+'–'+Math.round(h.hi*100)+'%')+'</div>'+
   note(text(h.source)+' · '+(book==='A'?'':'2011–25. ')+'The interval describes uncertainty in the historical win rate under an independent-year assumption. It ignores strategy selection and does not predict future odds.'):'';
  const positions=a.holdings.length?tab(['Position','Weight','Value'],a.holdings.map(r=>[text(r.ticker),pct(r.weight),usd(r.value)])):'';
  const trades=a.actions?.length?'<h3>Latest paper signals</h3>'+tab(['Stock','Action','Target','Reason'],a.actions.map(r=>[text(r.ticker),text(r.action),pct(r.weight),text(r.reason)]))+note('Signal '+day(a.actions[0].signal)+' · intended close '+day(a.actions[0].entry)):'';
  const pnl=a.attribution?.length?'<h3>Contribution before fees</h3>'+tab(['Stock','Cumulative gain'],a.attribution.map(r=>[text(r.ticker),gain(r.pnl,usd(r.pnl))])):'';
  return '<div class="split">'+card('2027 paper leaderboard',note('Separate $10,000 starts. Only accounts marked on the latest session are ranked by return. Select an account for details.')+tab(['Portfolio','Last mark','Balance','Return'],rows))+
  card('<i>'+book+'</i>'+text(a.name),note(text(a.rule))+'<div class="facts">'+fact('Status',text(a.status))+fact(v?'Latest balance':'Start amount',usd(v?.value??10000))+fact('Next date',day(a.nextDate))+'</div>'+
   a.warnings.map(x=>'<p class="warning">'+text(x)+'</p>').join('')+
   (v?plot(a,data.accounts)+note('Cash '+usd(a.cash)+' · cumulative costs '+usd(a.fees)):!a.signal?note(a.status==='missed'?'The selection window was missed.':'Awaiting market data. No holdings or performance have been recorded.'):'')+
   (Number.isFinite(a.stressValue)?note('At 50 bp per side '+usd(a.stressValue)+' · stale positions written off '+usd(a.zeroRecovery)):'')+
   trades+positions+pnl+stats)+'</div>';
 }
 function news(f){
  const leads=f.news.map(x=>'<article><small>'+text(x.source)+' · '+day(x.published)+' · '+(x.tone>0?'Positive':x.tone<0?'Negative':'Neutral')+'</small><br>'+link(x.url,x.title)+'</article>');
  return '<div class="split">'+card('Headlines',note('Tone uses simple word counts. The current feed cannot change sealed trading rules.')+empty(leads))+
   '<div>'+card('Market closes',tab(['Symbol','Date','Close','Day'],f.quotes.map(x=>[text(x.ticker),day(x.date),fmt(x.close),gain(x.change)])))+
   card('Economy',tab(['Series','Date','Value'],f.macro.map(x=>[text(x.series),day(x.date),fmt(x.value)+' '+text(x.unit)])))+
   card('Social attention',note('Trending symbols at capture. Rank measures attention only.')+empty((f.social||[]).map(x=>'<span class="pill">'+text(x.rank)+' · '+text(x.ticker)+'</span>')))+'</div></div>'
 }
 function filings(f){
  return card('Insider disclosures',note('A filing can contain multiple transactions. Purchases and sales can reflect many motives.')+tab(['Ticker','Date','Code','Type','Shares','Price'],(f.transactions||[]).map(x=>[link(x.url,x.ticker),day(x.date),text(x.code),text(x.action),fmt(x.shares,0),usd(x.price)])))+
  card('Company filings',note('Public SEC reports from the monitored universe. An earnings filing indicates an event, without estimating a surprise.')+tab(['Issuer','Filed','Form','Category','Accession'],f.filings.map(x=>[text(x.ticker),day(x.date),text(x.form),text(x.kind),link(x.url,x.accession)])))
 }
 function reports(f){
   let r=data.reports.find(x=>x.month===month)||data.reports.at(-1);
   let msg=note('The first portfolio report covers the December 31 entry. Missing month-end marks remain blank.');
   if(r){
     msg='<div class="tabs">'+data.reports.map(x=>btn('month',x.month,x.month,x.month===r.month)).join('')+'</div>'+
       note((r.closed?'Closed month':'Month to date')+' · '+day(r.end)+' · H minus I '+(r.spread===null?'unavailable':fmt(r.spread*100)+' pp')+' · J minus SPY '+(r.jVsSpy===null?'unavailable':fmt(r.jVsSpy*100)+' pp'))+
       tab(['Portfolio','End value','Return','Fees','Largest driver'],r.rows.map(x=>[text(x.id),usd(x.value),gain(x.net),usd(x.fees),x.driver?text(x.driver.ticker)+' '+usd(x.driver.pnl):'—']))+
       note('Largest absolute monthly stock contribution before fees for B–J. A reports on its own schedule.');
   }
   return card('Monthly paper results',msg)+card('Collection history',tab(['Month','Sessions','Stories','Filings','Insider','Earnings'],f.monthly.map(x=>[text(x.month),x.sessions,x.stories,x.filings,x.insiders,x.earnings])))+
   card('Source status',note('Captured '+text(f.asOf)+' · A successful capture can still contain earlier publications.')+
     tab(['Feed','Status','Records','Latest'],f.sources.map(x=>[text(x.name),text(x.status),x.count,text(x.latest||'—')])))
 }
 function draw(){
  const f=data.feed;
  const prices=['SPY','QQQ','IWM','DIA','GLD','^VIX'].map(k=>f.quotes.find(x=>x.ticker===k)).filter(Boolean);
  const gaps=data.accounts.filter(x=>'HI'.includes(x.id)).map(last);
  const diff=gaps[0]&&gaps[0].date===gaps[1]?.date?fmt((gaps[0].value-gaps[1].value)/100)+' pp':'Pending';
  const stamp=new Date(data.asOf);
  let alerts=[...data.warnings,...f.warnings];
  if(fail)alerts.unshift(fail);
  if(online&&Date.now()-stamp.getTime()>36*3600000)alerts.push('No refresh for more than 36 hours. Check the recorded dates.');
  root.innerHTML='<style>/*STYLE*/</style><div class="top"><div><h1>Market desk</h1>'+
   note('Paper trading · '+day(data.due)+' close · '+(online?'Published ':'Saved ')+stamp.toLocaleString('en-US',{timeZone:'America/New_York'})+' ET')+
   '</div><div>'+(online?btn('do','refresh',busy?'Checking…':'Refresh'):'')+btn('do','export','Export CSV ↓')+'</div></div>'+
   (alerts.length?'<details class="warning"><summary>'+alerts.length+' data notice'+(alerts.length===1?'':'s')+'</summary>'+alerts.map(x=>note(text(x))).join('')+'</details>':'')+
   '<div class="strip">'+prices.slice(0,5).map(q=>'<div><small>'+text(q.ticker)+' · '+text(q.date).slice(5)+'</small><br><strong>'+fmt(q.close)+'</strong> '+gain(q.change)+'</div>').join('')+'<div><small>Tone effect · H − I</small><br><strong>'+diff+'</strong></div></div>'+
   '<div class="tabs">'+['Portfolios','Markets','Sources','Filings','Reports'].map(k=>btn('page',k,k,page===k)).join('')+'</div>'+
   ({Portfolios:portfolios,Markets:news,Sources:sourceView,Filings:filings,Reports:reports})[page](f)+
   note('Simulations only. A–G retain their original mandates. H and I isolate sampled news tone. J tests selling and repurchasing. Closing data can be delayed or revised.');
 }
 async function refresh(){
  if(!online||busy)return;
  busy=true;
  try{
   const r=await fetch('desk.json',{cache:'no-store',signal:AbortSignal.timeout(15000)});
   if(!r.ok)throw Error();
   const x=await r.json();
   if(JSON.stringify(first.mandates)!==JSON.stringify(x.mandates)||x.accounts.map(a=>a.id).join('')!=='ABCDEFGHIJ'||
      !x.accounts.every(a=>a.verified)||!(Date.parse(x.asOf)>=Date.parse(data.asOf)))throw Error();
   data=x;fail='';
  }catch{fail='Could not verify the latest snapshot. Showing saved data.'}
  busy=false;if(host.isConnected)draw();
 }
 root.addEventListener('click',e=>{
  const b=e.target.closest('button')?.dataset;if(!b)return;
  if(b.do==='refresh')return refresh();
  if(b.do==='export'){
    let rows=[['account','name','state','date','usd','net_return','verified'],...data.accounts.map(a=>[a.id,a.name,a.status,last(a)?.date,last(a)?.value,last(a)?last(a).value/10000-1:null,a.verified])];
    if(page==='Reports'&&data.reports.length)rows=[['month','account','date','usd','return','fees_usd','driver','contribution_usd'],...data.reports.flatMap(r=>r.rows.map(x=>[r.month,x.id,r.end,x.value,x.net,x.fees,x.driver?.ticker,x.driver?.pnl]))];
    if(page==='Sources')rows=sourceExport();
    const csv=rows.map(row=>row.map(c=>'"'+String(c??'').replaceAll('"','""')+'"').join(',')).join('\n');
    const url=URL.createObjectURL(new Blob([csv],{type:'text/csv'}));
    const a=document.createElement('a');a.href=url;a.download='Strata-'+(page==='Sources'?'sources':page==='Reports'&&data.reports.length?'months':'accounts')+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),3000);return;
  }
  if(b.do==='clear'){selected='';stream=''}
  if(b.symbol)selected=selected===b.symbol?'':b.symbol;
  if(b.page)page=b.page;if(b.book)book=b.book;if(b.month)month=b.month;
  draw();if(b.book&&innerWidth<870)find('section:nth-child(2)').scrollIntoView({block:'start'});
 });
 draw();
 if(online){
   refresh();
   const timer=setInterval(()=>{if(!host.isConnected)clearInterval(timer);else if(!document.hidden)refresh()},120000);
 }
};
})();

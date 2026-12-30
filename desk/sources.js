let selected='',stream='';
 const moment=s=>new Date(s).toLocaleString('en-US',{timeZone:'America/New_York',month:'short',day:'numeric',year:'numeric',hour:'numeric',minute:'2-digit'})+' ET';
 const field=(name,label,first,opts,val)=>'<label>'+label+'<select data-field="'+name+'"><option value="">'+first+'</option>'+opts.map(v=>'<option value="'+text(v)+'"'+(v===val?' selected':'')+'>'+text(v)+'</option>').join('')+'</select></label>';
 const bySymbol=x=>!selected||x.ticker===selected;
 function filteredNews(){
    return (data.sources?.overview?.news||[]).filter(n=>(!selected||n.tickers.includes(selected))&&(!stream||n.source===stream));
 }
 function sourceExport(){
    const records=[['source','observation_or_publication','recorded_utc','series_or_ticker','value','unit','url']];
    for(const row of filteredNews())records.push([row.source,row.published,row.firstSeen,row.tickers.join(' '),'','headline',row.url]);
    const {overview,finra}=data.sources||{};
    for(const row of overview?.observations||[])records.push([row.source,row.date,row.received,row.key,row.value,row.unit,row.url]);
    for(const row of (finra?.rows||[]).filter(bySymbol))records.push(['FINRA',finra.date,finra.received,row.ticker,row.ratio,'short / volume',finra.url]);
    return records;
 }
 function sourceView(){
    const {overview:m,finra:z,reconciled}=data.sources||{};
    const leads=filteredNews();
    const rows=m?.observations||[];
    const tags=[...new Set([...(z?.rows||[]).map(v=>v.ticker),...(m?.news||[]).flatMap(v=>v.tickers)])].sort();
    const sources=[...new Set((m?.news||[]).map(v=>v.source))].sort();
    const stat=(key,label)=>{const v=rows.find(x=>x.key===key);return fact(label,v?fmt(v.value)+(v.unit==='%'?'%':''):'—')};
    const preview='<div class="facts">'+stat('VIX','VIX · 30 days')+stat('VIX3M','VIX · 3 months')+stat('10Y','10-year yield')+stat('SOFR','SOFR')+'</div>';
    const cards=leads.map(n=>'<article><small>'+text(n.publisher||n.source)+(n.publisher?' via '+text(n.source):'')+' · '+moment(n.published)+'</small><br>'+link(n.url,n.title)+
       (n.tickers.length?'<div class="linked">'+(selected?[selected,...n.tickers.filter(k=>k!==selected)]:n.tickers).slice(0,5).map(k=>btn('symbol',k,text(k),selected===k)).join('')+
       (n.tickers.length>5?'<small title="'+text(n.tickers.join(', '))+'"> +'+(n.tickers.length-5)+'</small>':'')+'</div>':'')+
       '<small>First captured '+moment(n.firstSeen)+'</small></article>');
    const pick='<div class="filters">'+field('ticker','Ticker','All tickers',tags,selected)+field('stream','Source','All sources',sources,stream)+btn('do','clear','Reset')+'</div>';
    const vol=(z?.rows||[]).filter(bySymbol);
    const ratios=z?card('FINRA short-sale volume',note(link(z.url,day(z.date))+' · '+z.matched+' of '+z.rows.length+' symbols. Off-exchange trades only. Daily short sales can be covered the same day. This figure does not measure outstanding short interest.')+
      tab(['Symbol','Short shares','Total shares','Short share'],vol.map(x=>[btn('symbol',x.ticker,text(x.ticker),x.ticker===selected),fmt(x.short,0),fmt(x.total,0),Number.isFinite(x.ratio)?fmt(100*x.ratio,1)+'%':'—']))+
      note('Captured '+moment(z.received)+' · displayed shares rounded.')):card('FINRA short-sale volume',note('Verified feed unavailable.'));
    const panel=m?card('Market risk and rates',note('Direct from Cboe, the U.S. Treasury and the New York Fed. Dates identify the observation. Rates are in percent.')+
       preview+tab(['Series','Source','Date','Value'],rows.map(r=>[text(r.key),link(r.url,r.source),day(r.date),fmt(r.value)+(r.unit==='%'?'%':'')]))+
       note('Captured '+moment(m.asOf)+' · '+m.feeds.filter(f=>f.ok).length+' of '+m.feeds.length+' feeds available. '+
       (reconciled?.length?'Same-date checks against existing feeds covered '+reconciled.map(r=>text(r.key)).join(', ')+'.':'No same-date cross-checks available.'))):'';
    return pick+'<div class="split"><div>'+card('Headlines and releases · '+leads.length,note('Select a ticker to filter both the headlines and FINRA table. Publisher tags can include brief mentions. Coverage is a rolling sample.')+
       '<div class="reading">'+(cards.length?cards.join(''):note('No matching releases in this capture.'))+'</div>')+'</div><div>'+ratios+panel+'</div></div>'+
       (m?'<details><summary>Check individual sources</summary>'+tab(['Feed','Records','Captured'],m.feeds.map(f=>[link(f.url,f.key),f.ok?f.rows:'Failed',moment(f.received)]))+'</details>':'');
 }
 root.addEventListener('change',e=>{
    const key=e.target.dataset.field;
    if(key==='ticker')selected=e.target.value;
    if(key==='stream')stream=e.target.value;
    if(key)draw();
 });

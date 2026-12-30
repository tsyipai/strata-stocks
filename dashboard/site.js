'use strict';
const $=s=>document.querySelector(s), all=s=>[...document.querySelectorAll(s)];
const names=['Staged 139','Aligned J','SPY'], colors=['#008069','#3d6bb1','#b06025'];
const money=x=>'$'+Math.round(x*10000).toLocaleString('en-US');
const pct=x=>(100*x).toFixed(2)+'%';
const label=i=>'<div class="label"><i style="background:'+colors[i]+'"></i>'+names[i]+'</div>';
const month=i=>new Date(2026-years,i-1,1).toLocaleString('en-US',{month:'short',year:'numeric'});
let years=15, mode='growth', index=180, cursor=()=>{}, at=()=>{};
const svg=$('#plot');
function render(){
  if(!svg.clientWidth)return;
  all('#mode button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.mode===mode));
  all('#periods button').forEach(b=>b.setAttribute('aria-pressed',parseInt(b.textContent)===years));
  const d=DATA.periods[years], growth=mode==='growth', n=years*12;
  const arr=[Array(3).fill(growth?1:0),...d[mode]], end=d.growth.at(-1);
  const w=svg.clientWidth,h=svg.clientHeight,left=48,right=w-14,base=h-32;
  const raw=Math.max(...arr.flat().map(Math.abs))/4;
  const scale=growth?.1:.01;
  const step=Math.ceil(raw/scale)*scale||scale;
  const X=i=>left+(right-left)*i/n;
  const Y=v=>growth?base-(base-12)*v/(step*4):12-(base-12)*v/(step*4);
  const line=(x,y,s,t,opts='')=>'<line x1="'+x+'" y1="'+y+'" x2="'+s+'" y2="'+t+'" stroke="#dce4e4" '+opts+'/>';
  const text=(x,y,msg,anchor='middle')=>'<text x="'+x+'" y="'+y+'" text-anchor="'+anchor+'">'+msg+'</text>';
  let html='<defs><linearGradient x2="0" y2="1" id="shade"><stop stop-color="#009678" stop-opacity=".16"/><stop offset="1" stop-color="#009678" stop-opacity=".01"/></linearGradient></defs>';
  for(let k=0;k<=4;k++){
    const y=Y(step*k*(growth?1:-1));
    html+=line(left,y,right,y)+text(left-9,y+4,growth?'$'+Math.round(step*k*10)+'k':Math.round(-step*k*100)+'%','end');
  }
  const ticks=w<510||years===5?3:years===15?5:6;
  for(let i=0;i<=ticks;i++){
    const m=Math.round(n*i/ticks);
    html+=text(X(m),h-5,years<=3?month(m).replace(' 20',' ’'):m?2025-years+Math.round(m/12):2026-years,i===0?'start':i===ticks?'end':'middle');
  }
  const path=j=>arr.map((row,i)=>(i?'L':'M')+X(i).toFixed(1)+' '+Y(row[j]).toFixed(2)).join('');
  if(growth)html+='<path fill="url(#shade)" d="'+path(0)+' L'+right+' '+base+' L'+left+' '+base+' Z"/>';
  for(const i of [2,1,0])html+='<path stroke-width="'+(i?2:2.7)+'" stroke-linejoin="round" d="'+path(i)+'" fill="none" stroke="'+colors[i]+'"/>';
  svg.innerHTML=html+'<g id="cursor"></g>';
  cursor=i=>{
    index=Math.max(0,Math.min(n,i));
    $('#cursor').innerHTML=line(X(index),12,X(index),base,'stroke-dasharray="4 3"')+colors.map((c,j)=>'<circle cx="'+X(index)+'" cy="'+Y(arr[index][j])+'" r="4.6" fill="'+c+'" stroke="white" stroke-width="2"/>').join('');
    $('#asof').textContent=index?month(index):'Initial value';
    $('#legend').innerHTML=names.map((_,j)=>'<div class="item">'+label(j)+'<div class="stat">'+(growth?money:pct)(arr[index][j])+'</div></div>').join('');
  };
  at=e=>cursor(Math.round((e.clientX-svg.getBoundingClientRect().left-left)*n/(right-left)));
  cursor(n);
  $('#range').textContent='Jan '+(2026-years)+' – Dec 2025  ·  Month-end observations. The table uses daily values for maximum drawdown.';
  $('#comparison').innerHTML=names.map((_,j)=>'<tr><td>'+label(j)+'</td><td>'+money(end[j])+'</td><td>'+pct(end[j]-1)+'</td><td>'+pct(d.cagr[j])+'</td><td>'+pct(d.drawdown[j])+'</td></tr>').join('');
}
svg.onpointermove=e=>at(e);
svg.onpointerdown=e=>at(e);
svg.onpointerleave=e=>{if(e.pointerType==='mouse')cursor(12*years)};
svg.onkeydown=e=>{if(['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();cursor(index+(e.key==='ArrowRight'?1:-1))}};
all('#periods button').forEach(b=>b.onclick=()=>{years=parseInt(b.textContent);render()});
all('#mode button').forEach(b=>b.onclick=()=>{mode=b.dataset.mode;render()});
const labels=['Original ML portfolio','Rank-weighted momentum','Eight-stock momentum','Cash-backed value','ML downside protection','SPY · S&P 500','QQQ · Nasdaq-100','News and momentum','Momentum without news tone','Shock exit and recovery'];
function paper(p){
  $('#date').textContent='Verified through '+p.through;
  $('#accounts').innerHTML=labels.map((name,j)=>{
    const [date,ret,state]=p.accounts[j];
    const status=({missed:'Missed',selected:'Selected',complete:'Complete',live:'Live',pending:'Pending'})[state]||'Pending';
    return '<tr><td><span class="letter">'+String.fromCharCode(65+j)+'</span>'+name+'</td><td>'+(date||status)+'</td><td>'+(ret===null?'—':pct(ret))+'</td></tr>';
  }).join('');
}
paper(DATA.paper);
function route(){
  const tab=all('main section').find(s=>'#'+s.id===location.hash)||$('#performance');
  all('main section').forEach(s=>s.hidden=s!==tab);
  all('nav a').forEach(a=>{const on=a.hash==='#'+tab.id;a.classList.toggle('active',on);a.setAttribute('aria-current',on?'page':'false')});
  window.scrollTo(0,0);render();
}
window.addEventListener('hashchange',route);
new ResizeObserver(render).observe($('#graph'));
route();

// The only changing payload contains ten tuples of dates, numeric returns and fixed states.
function validStatus(p){
  const date=s=>typeof s==='string' && /^\d{4}-\d{2}-\d{2}$/.test(s) &&
    Number.isFinite(Date.parse(s)) && new Date(s).toISOString().slice(0,10)===s;
  return p && date(p.through) && p.through>=DATA.paper.through &&
    p.through<=new Date().toISOString().slice(0,10) &&
    Array.isArray(p.accounts) && p.accounts.length===10 &&
    p.accounts.every(a=>Array.isArray(a) && a.length===3 &&
      (a[0]===null ? a[1]===null && ['pending','selected','missed'].includes(a[2]) :
       date(a[0]) && a[0]>='2026-12-31' && a[0]<=p.through &&
       Number.isFinite(a[1]) && a[1]>=-1 && ['complete','live'].includes(a[2])));
}
if(location.protocol==='https:'){
  fetch('https://raw.githubusercontent.com/tsyipai/strata-stocks/main/dashboard/status.json',
    {cache:'no-store',credentials:'omit',referrerPolicy:'no-referrer',signal:AbortSignal.timeout(8000)})
    .then(res=>{if(!res.ok)throw Error('Status unavailable');return res.json()})
    .then(p=>{if(!validStatus(p))throw Error('Rejected snapshot');paper(p)})
    .catch(()=>{$('#freshness').textContent='Refresh unavailable. Showing the bundled snapshot.'});
}

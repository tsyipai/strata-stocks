'use strict';
// No re-ranking. Replace positions by the index, including the resulting change in trading volume.
const fs=require('node:fs'), assert=require('node:assert/strict');
const {path}=require('../campaign/sim.cjs');
const {orders}=require('../campaign/allocation.cjs');
process.chdir(__dirname+'/..');
const runs='campaign/runs/research-01/';
const read=file=>JSON.parse(fs.readFileSync(file));
const state=read(runs+'protocol.json');
const annual=fs.globSync('campaign/cache/*/annual.json').filter(f=>{
  const x=read(f).state;
  return JSON.stringify(state).includes(x.dataset)&&JSON.stringify(state).includes(x.code);
});
assert.equal(annual.length,1,'Replay the registered campaign to restore the annual cache');
const {years}=read(annual[0]);
const [columns,...lines]=fs.readFileSync('lab/results/targets/daily.csv','utf8').trim().split(/\r?\n/);
const idx=columns.split(',').indexOf('spy');
const series=new Map(lines.filter(s=>s.slice(0,10)<='2025-12-31').map(s=>{const a=s.split(',');return [a[0],+a[idx]]}));
const control=[],distribution=[];
function spread(values){
  const mean=values.reduce((a,b)=>a+b)/values.length;
  return Math.sqrt(values.reduce((a,b)=>a+(b-mean)**2,0)/values.length);
}
for (const y of years){
  const spy=y.sessions.map(day=>series.get(day)/series.get(y.info.entry));
  assert(Math.abs(spy.at(-1)-1-y.info.spy)<1e-8);
  y.tape.SPY={filled:true,security:'SPY',successor:'SPY',path:spy,cashRatio:0,unresolved:false};
  const basket=orders({rule:'blend',cap:2,size:12},y.signal);
  control.push(basket);
  const rows=y.signal.rows;
  distribution.push({year:y.info.year,n:rows.length,original:basket.map(p=>p.ticker),
    ...Object.fromEntries(['raw_prob','beat_prob','upside','downside'].map(k=>[k,spread(rows.map(x=>x[k]))]))});
}
const base=path(years,control);
assert(Math.abs(1e4*(1+base)-14523.228839)<1e-5);
const outcomes=[];
const n=Number(process.argv[2]||50);
for(let i=1;i<=n;i++){
  const r=read(runs+'trial-'+String(i).padStart(2,'0')+'.json');
  const f=r.output.folds;
  const baskets=f.map(y=>y.picks);
  assert(Math.abs(path(years,baskets)-r.summary.total)<1e-12);
  const tops=baskets.map((b,k)=>b.map(p=>({year:f[k].year,ticker:p.ticker,
       lift:p.weight*(p.gross-f[k].spy)})).sort((a,b)=>b.lift-a.lift)[0]);
  const largest=tops.reduce((a,b)=>a.lift>b.lift?a:b);
  function replay(allYears){
    return path(years,baskets.map((b,k)=>b.map(p=>p.ticker===tops[k].ticker&&tops[k].lift>0&&
       (allYears||tops[k]===largest)?{...p,ticker:'SPY'}:p)));
  }
  outcomes.push({id:i,largest,substituteOnce:replay(false),substituteAnnual:replay(true),tops,
      overlap:baskets.map((b,k)=>b.filter(p=>control[k].some(q=>q.ticker===p.ticker)).length)});
}
fs.writeFileSync('study/concentration.json',JSON.stringify({distribution,outcomes},null,2)+'\n');
console.log(n,'concentration checks, base accounts reproduced');

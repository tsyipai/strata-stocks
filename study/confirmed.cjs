'use strict';
const fs=require('node:fs'), assert=require('node:assert/strict'),cp=require('node:child_process');
const {orders}=require('../campaign/allocation.cjs');
const {firstCycle}=require('../campaign/runner.cjs');
const {path}=require('../campaign/sim.cjs');
const {install}=require('../campaign/launch.cjs');
process.chdir(__dirname+'/..');
const read=f=>JSON.parse(fs.readFileSync(f));
const key='campaign/runs/research-01/';
const {signals,models,state}=read(0);
const data=read(fs.globSync('campaign/cache/*/annual.json').find(f=>read(f).state.code===state.code));
const close=(x,y)=>assert(Math.abs(x-y)<1e-9,'numerical mismatch '+x+' '+y);
const panels=[];
for(const y of data.years){
  const subset=p=>new Map(signals[p].filter(x=>x.year===y.info.year).map(x=>[x.ticker,x]));
  const ref=subset('original'),newer=subset('confirmed');
  for(const r of y.signal.rows){
    for(const k of ['roa','book','growth','score','raw_prob','beat_prob','upside','downside']){
      close(r[k],ref.get(r.ticker)[k]);
      r[k]=newer.get(r.ticker)[k];
    }
  }
  panels.push({day:y.info.signal,tickers:y.signal.rows.slice().sort((a,b)=>b.score-a.score||
    (a.ticker<b.ticker?-1:1)).slice(0,60).map(r=>r.ticker)});
}
const executable=process.env.STRATA_PYTHON||__dirname+'/../.venv/bin/python';
const corr=JSON.parse(cp.execFileSync(executable,['-B','-m','study.correlations',JSON.stringify(panels)],{
  stdio:['ignore','pipe','inherit'],maxBuffer:1024*1024*4
}));
install(data,{state,results:models});
for(const y of data.years)for(const r of y.signal.rows)
  r.correlations=corr[y.info.signal][r.ticker]||{};
const spy=data.years.reduce((v,y)=>v*(1+y.info.spy),1)-1;
const results=[];
for (const t of read('campaign/plan.json')){
  const orig=read(key+'trial-'+String(t.id).padStart(2,'0')+'.json'),b=[];
  for(const {signal} of data.years){
    const basket=t.id<=10?firstCycle(t,signal.rows):orders(t.spec,signal,b.at(-1));
    assert.equal(new Set(basket.map(p=>p.issuer)).size,t.spec.size);
    assert(basket.length<=20);
    b.push(basket);
  }
  const a=path(data.years,b,10,1,true);
  const overlap=b.map((g,i)=>g.filter(p=>orig.output.folds[i].picks.some(q=>q.ticker===p.ticker)).length);
  if([11,12,13,14,17,20,21,48].includes(t.id))close(a.total,orig.summary.total);
  results.push({id:t.id,rule:t.spec.rule,original:orig.summary.total,confirmed:a.total,spy,
    both_above_spy:a.total>spy&&orig.summary.total>spy,drawdown:a.drawdown,sharpe:a.sharpe,
    stress:path(data.years,b,50),zero_unresolved:path(data.years,b,10,0),
    unresolved:a.folds.reduce((v,f)=>v+f.unresolved,0),
    wins:a.folds.filter((f,i)=>f.net>data.years[i].info.spy).length,
    replaced:5*t.spec.size-overlap.reduce((v,w)=>v+w,0),
    ...Object.fromEntries(b.map((g,i)=>['picks_'+data.years[i].info.year,g.map(p=>p.ticker).join(' ')]))});
}
process.stdout.write(JSON.stringify(results));

'use strict';
const {orders}=require('../campaign/allocation.cjs');
const {firstCycle}=require('../campaign/runner.cjs');
const {path}=require('../campaign/sim.cjs');
const plan=require('../campaign/plan.json');
const years=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const results={};
for(const id of [0,4,11,17,48,49]){
  const trial=id===0?{spec:{rule:'blend',size:12,cap:2}}:plan[id-1];
  const baskets=years.map(y=>id===4?firstCycle(trial,y.signal.rows):orders(trial.spec,y.signal));
  if(id===0)years.forEach((y,i)=>{
    if(JSON.stringify(baskets[i].map(p=>p.ticker))!==JSON.stringify(y.baseline))throw Error('blend differed');
  });
  const main=path(years,baskets,10,1,true);
  results[trial.spec.rule]={id,baskets,...main,stress:path(years,baskets,50),loss:path(years,baskets,10,0),high:path(years,baskets,10,1.5)};
  years.forEach((y,i)=>baskets[i].forEach(p=>{
    const q=y.tape[p.ticker];
    Object.assign(p,{status:q.status,unresolved:q.unresolved,filled:q.filled,gross:q.path.at(-1)-1});
  }));
}
process.stdout.write(JSON.stringify(results));

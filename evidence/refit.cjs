'use strict';
const fs=require('fs'), assert=require('assert/strict');
const {path}=require('../campaign/sim.cjs');
const {orders}=require('../campaign/allocation.cjs');
const {firstCycle}=require('../campaign/runner.cjs');
const [annual,trialFile,policy]=process.argv.slice(2);
const {years}=JSON.parse(fs.readFileSync(annual));
const original=JSON.parse(fs.readFileSync(trialFile));
assert.equal(original.trial.spec.rule,'level_utility');
assert.deepEqual(years.map(y=>y.info.year),[2021,2022,2023,2024,2025]);
const scores=JSON.parse(fs.readFileSync(0,'utf8'));
const compare=(a,b)=>assert(Math.abs(a-b)<1e-10,`Drift ${a} vs ${b}`);
const signals=years.map(y=>{
    const lookup=new Map(scores.filter(r=>r.year===y.info.year).map(r=>[r.ticker,r]));
    assert.equal(lookup.size,y.signal.rows.length);
    const rows=y.signal.rows.map(current=>{
        const item=lookup.get(current.ticker);
        assert.equal(item.date,y.info.signal);
        const fields=['raw_prob','beat_prob','upside','downside','score'];
        if(policy==='original') for(const c of fields) compare(item[c],current[c]);
        return {...current,...Object.fromEntries(fields.map(c=>[c,item[c]]))};
    });
    return {...y.signal,rows};
});
const results={};
for(const rule of ['blend','level_utility','chance','upper','defense']){
    const trial=rule==='level_utility';
    const b=signals.map(s=>trial?firstCycle(original.trial,s.rows):orders({rule,size:12,cap:2},s));
    const base=path(years,b,10,1,true);
    if(policy==='original'){
        const untouched=years.map(y=>trial?firstCycle(original.trial,y.signal.rows):
                                      orders({rule,size:12,cap:2},y.signal));
        assert.deepEqual(b.map(g=>g.map(p=>p.ticker)),untouched.map(g=>g.map(p=>p.ticker)));
        const truth=path(years,untouched,10,1,true);
        base.nav.forEach((v,i)=>compare(v,truth.nav[i]));
    }
    const stress=path(years,b,50,1,true);
    const downside=path(years,b,10,0);
    if(policy==='original' && trial){
        assert.equal(base.nav.length,original.output.nav.length);
        base.nav.forEach((v,i)=>compare(v,original.output.nav[i]));
        for(const [i,basket] of b.entries()){
            const f=original.output.folds[i];
            assert.deepEqual(basket.map(p=>p.ticker),f.picks.map(p=>p.ticker));
            basket.forEach((p,k)=>compare(p.score,f.picks[k].score));
            compare(base.folds[i].fees,f.fees);
        }
    }
    const details=years.map((y,i)=>({year:y.info.year,spy:y.info.spy,...base.folds[i],picks:b[i].map(p=>{
        const v=y.tape[p.ticker];
        return {...p,status:v.status,unresolved:v.unresolved};
    })}));
    results[rule]={nav:base.nav,total:base.total,drawdown:base.drawdown,stress:stress.total,
                   unresolved_zero:downside,years:details};
}
process.stdout.write(JSON.stringify(results));

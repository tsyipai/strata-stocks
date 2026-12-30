'use strict';
// Runs in Node 18+ or any JS host providing the same synchronous adapter.
const SEAL='492028de37c7ed401199e13256672f23d140ee06853f924d8087b864e4c71564';
const YEARS=[2021,2022,2023,2024,2025];
function requireTrue(x,s){ if(!x) throw Error(s) }
function key(x){
  if(Array.isArray(x))return '['+x.map(key).join(',')+']';
  if(x && typeof x==='object')return '{'+Object.keys(x).sort().map(k=>JSON.stringify(k)+':'+key(x[k])).join(',')+'}';
  requireTrue(x!==undefined && (typeof x!=='number'||Number.isFinite(x)),'invalid value');
  return JSON.stringify(x);
}
function validatePlan(plan){
  requireTrue(plan.length===50,'need 50 experiments');
  const seen=new Set();
  for(const [i,t] of plan.entries()){
    requireTrue(t.id===i+1 && typeof t.hypothesis==='string' && t.hypothesis.length>16 && t.control && t.spec,'bad experiment');
    const signature=key(t.spec);
    requireTrue(!seen.has(signature),'duplicate experiment');
    seen.add(signature);
    requireTrue(Number.isInteger(t.spec.size) && t.spec.size>=1 && t.spec.size<=20,'annual limit');
  }
}
function pSign(x){
  // Illustrative exact paired sign flips under conditional sign symmetry.
  const target=x.reduce((a,b)=>a+b,0);
  let n=0;
  for(let b=0;b<2**x.length;b++){
    let s=0;
    x.forEach((v,i)=>{s+=b>>i&1?v:-v});
    if(s>=target-1e-12)n++;
  }
  return n/2**x.length;
}
function holm(ps){
  requireTrue(ps.length===50 && ps.every(p=>Number.isFinite(p)&&p>=0&&p<=1),'incomplete test family');
  const q=[];let max=0;
  ps.map((p,i)=>[p,i]).sort((a,b)=>a[0]-b[0]).forEach(([p,i],j)=>{
    max=Math.max(max,Math.min(1,(ps.length-j)*p));q[i]=max;
  });
  return q;
}
function basketKey(picks){
  return key(picks.map(p=>[p.security||p.ticker,p.issuer,Math.round(p.weight*1e12)]).sort((a,b)=>key(a).localeCompare(key(b))));
}
function duplicates(done){
  const seen=new Map(),matches=[];
  for(const row of done){
    const path=key(row.output.folds.map(f=>basketKey(f.picks)));
    const match=seen.get(path);
    const inactive=row.output.folds.every(f=>f.sameControl===true);
    if(match||inactive)matches.push({id:row.trial.id,matched:match||row.trial.control,identicalControl:inactive});
    if(!match)seen.set(path,row.trial.id);
  }
  return {distinctPaths:seen.size,matches};
}
function metrics(trial,out){
  const diffs=[],paired=[];
  let nav=1,spy=1;
  requireTrue(out.folds.length===5,'incomplete historical evaluation');
  for(const [i,f] of out.folds.entries()){
    const y=YEARS[i], iso=d=>typeof d==='string'&&/^\d{4}-\d\d-\d\d$/.test(d)&&Number.isFinite(Date.parse(d))&&new Date(d).toISOString().slice(0,10)===d;
    const fitOk=f.training==='rule'?f.known===null:iso(f.known)&&f.known<f.signal;
    requireTrue(f.year===y && [f.signal,f.entry,f.end].every(iso) &&
      fitOk && f.signal<f.entry && f.entry<f.end &&
      f.signal.startsWith((y-1)+'-12-') && f.entry.startsWith((y-1)+'-12-') &&
      f.end.startsWith(y+'-12-') && (!i||out.folds[i-1].end===f.entry),'date boundary');
    requireTrue(f.picks.length===trial.spec.size,'position count');
    for(const k of ['ticker','issuer']){
      const names=new Set(f.picks.map(p=>p[k]));
      requireTrue(names.size===f.picks.length && [...names].every(s=>typeof s==='string'&&s.trim()&&!s.startsWith('UNKNOWN:')),'duplicate or unknown '+k);
    }
    const sectors=new Map();
    for(const p of f.picks){
      requireTrue(p.sector && Number.isFinite(p.weight) && p.weight>0,'bad position');
      sectors.set(p.sector,(sectors.get(p.sector)||0)+1);
      requireTrue(sectors.get(p.sector)<=(trial.spec.cap||2),'industry limit');
    }
    requireTrue(Math.abs(f.picks.reduce((s,p)=>s+p.weight,0)-1)<1e-8,'weight sum');
    requireTrue([f.net,f.control,f.spy,f.qqq,f.simple,f.legacy,f.stress].every(r=>Number.isFinite(r)&&r>=-1),'missing return');
    requireTrue(Number.isFinite(f.fees)&&f.fees>=0 && Number.isInteger(f.unresolved)&&f.unresolved>=0,'unverified accounting');
    nav*=1+f.net;spy*=1+f.spy;
    diffs.push(f.net-f.spy);paired.push(f.net-f.control);
  }
  requireTrue(out.randomN===10000 && Number.isInteger(out.randomAtLeast) && out.randomAtLeast>=0 && out.randomAtLeast<=out.randomN,'random control');
  requireTrue([out.sharpe,out.drawdown,out.volatility].every(Number.isFinite)&&out.volatility>=0&&out.drawdown>=-1&&out.drawdown<=0,'missing risk');
  return {total:nav-1,excess:nav-spy,wins:diffs.filter(x=>x>0).length,paired,
    p:pSign(diffs),controlP:pSign(paired),randomTail:(1+out.randomAtLeast)/10001,missing:out.folds.reduce((n,f)=>n+f.unresolved,0)};
}
function campaign(adapter,plan){
  validatePlan(plan);
  function verify(){
    const state=adapter.verify();
    requireTrue(state.seal===SEAL && state.dataset && state.code,'integrity check failed');
    return key({plan,state,years:YEARS});
  }
  const identity=verify();
  const {get,put}=adapter;
  function pin(id,value){
    const original=key(value);
    if(get(id)==null)put(id,value);
    requireTrue(key(get(id))===original,'changed checkpoint '+id);
  }
  pin('protocol',JSON.parse(identity));
  const done=[];
  for(const trial of plan){
    const id='trial-'+String(trial.id).padStart(2,'0');
    const cached=get(id);
    if(trial.id%10===1 && !cached)requireTrue(identity===verify(),'inputs changed before batch');
    if(cached){
      requireTrue(key(cached.trial)===key(trial)&&key(cached.summary)===key(metrics(trial,cached.output)),'invalid checkpoint');
      if(adapter.replay){
        const replay=adapter.replay(trial);
        requireTrue(key(replay)===key(cached.output),'cached replay differs '+id);
      }
      done.push(cached);
    }else{
      const attempt=adapter.start(id,trial);
      try{
        const output=adapter.run(trial);
        const summary=metrics(trial,output);
        const conclusion=adapter.explain(trial,summary,output);
        requireTrue(typeof conclusion==='string'&&conclusion.length>10,'missing conclusion');
        const row={trial,output,summary,conclusion,attempt};
        pin(id,row);
        done.push(row);
      }catch(err){adapter.fail(id,attempt,String(err));throw err}
    }
    if(done.length%10===0){
      requireTrue(identity===verify(),'inputs changed during batch');
      const name='review-'+done.length;
      if(!get(name)){
        const note=adapter.review(done.slice(-10),done.length);
        requireTrue(note.finding && note.failures && note.next,'missing review');
        pin(name,note);
      }
      if(adapter.pauseAfter===done.length)return {completed:done.length,...duplicates(done)};
    }
  }
  const corrected=holm(done.map(r=>r.summary.p));
  const pairedHolm=holm(done.map(r=>r.summary.controlP));
  const report=done.map((r,i)=>({id:r.trial.id,...r.summary,holm:corrected[i],controlHolm:pairedHolm[i]}));
  pin('duplicates',duplicates(done));
  pin('family',report);
  return {completed:done.length,report,...duplicates(done)};
}
if(typeof module!=='undefined')module.exports={campaign,metrics,validatePlan,pSign,holm,SEAL,basketKey,duplicates};
function firstCycle(trial,rows){
  if(trial.id<1||trial.id>10)throw Error('unsupported trial');
  if(rows.length<12||new Set(rows.map(r=>r.ticker)).size!==rows.length||
    new Set(rows.map(r=>r.date)).size!==1) throw Error('bad cross section');
  const rank=(source,reverse=false)=>{
    if(!source.every(Number.isFinite))throw Error('invalid forecast');
    const sorted=source.slice().sort((a,b)=>reverse?b-a:a-b);
    const ranks=new Map();
    for(let i=0;i<sorted.length;){
      let k=i+1;while(k<sorted.length&&sorted[k]===sorted[i])k++;
      ranks.set(sorted[i],(i+1+k)/(2*sorted.length));i=k;
    }
    return source.map(x=>ranks.get(x));
  };
  const a=rank(rows.map(r=>r.beat_prob)), b=rank(rows.map(r=>r.upside)), c=rank(rows.map(r=>r.downside),true);
  const combined=rows.map((_,i)=>(2*a[i]+b[i]+c[i])/4);
  const relative=new Map();
  for(const sector of new Set(rows.map(r=>r.sector))){
    const positions=rows.map((_,i)=>i).filter(i=>rows[i].sector===sector);
    rank(positions.map(i=>combined[i])).forEach((s,j)=>relative.set(positions[j],s));
  }
  const scored=rows.map((r,i)=>{
    if(!(r.raw_prob>=0&&r.raw_prob<=1&&r.beat_prob>=0&&r.beat_prob<=1&&r.downside>=0&&r.downside<=1&&r.upside>=-1))
       throw Error('invalid range');
    const scores=[(2*a[i]+b[i])/3,(2*a[i]+c[i])/3,(b[i]+c[i])/2,
      r.beat_prob+r.upside-r.downside,c[i]>.2?(2*a[i]+b[i])/3:null,
      a[i]>.5?b[i]:null,Math.min(a[i],b[i],c[i]),relative.get(i),
      r.beat_prob*r.upside-r.downside,r.raw_prob+r.upside-r.downside];
    return {ticker:r.ticker,issuer:r.issuer_id,sector:r.sector,score:scores[trial.id-1],weight:1/trial.spec.size};
  }).filter(p=>p.score!==null);
  scored.sort((a,b)=>b.score-a.score||(a.ticker<b.ticker?-1:a.ticker>b.ticker?1:0));
  const picks=[],seen=new Set(),groups=new Map();
  for(const p of scored){
    if(!p.issuer||p.issuer.startsWith('UNKNOWN:')||seen.has(p.issuer)||(groups.get(p.sector)||0)>=trial.spec.cap)continue;
    seen.add(p.issuer);groups.set(p.sector,(groups.get(p.sector)||0)+1);picks.push(p);
    if(picks.length===trial.spec.size)break;
  }
  if(picks.length!==trial.spec.size)throw Error('too few eligible issuers');
  return picks;
}
if(typeof module!=='undefined')module.exports.firstCycle=firstCycle;

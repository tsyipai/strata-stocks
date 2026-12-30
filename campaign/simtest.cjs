'use strict';
const {step,path,population,evaluate}=require('./sim.cjs');
const {orders,sampler}=require('./allocation.cjs');
const {metrics}=require('./runner.cjs');
const plan=require('./plan.json');
let passed=0;
function ok(b){if(!b)throw Error('failed test '+(passed+1));passed++}
const near=(a,b)=>ok(Math.abs(a-b)<1e-8);
const one=[{ticker:'A',weight:1}];
const tape={A:{security:'A',path:[1,.8,1.10],filled:true,successor:'B',cashRatio:.2,unresolved:false}};
const a=step(10000,new Map(),one,tape,10,1,true);
near(a.closing,10000/1.001*1.10);near(a.book.get('B'),10000/1.001*.9);
near(a.curve[1],10000/1.001*.8);
const b=step(a.closing,a.book,one,{A:{...tape.A,security:'B'}},10);
near(b.fees,10000/1.001*.2*.001/1.001);
const lost=step(10000,new Map(),one,{A:{...tape.A,filled:false}},10);
near(lost.closing,10000);near(lost.book.size,0);
const sale=step(10000,new Map(),one,{A:{...tape.A,successor:null}},10);
near(sale.book.size,0);near(sale.closing,a.closing);
const days=Array.from({length:5},(_,i)=>2021+i);
const years=days.map((year,j)=>{
  const tape={};
  const rows=Array.from({length:100},(_,i)=>{
    const ticker='T'+i;
    tape[ticker]={security:ticker,path:[1,.88+i/950,.60+(i*37+j*19)%91/100],filled:true,unresolved:i===3,status:'test'};
    const correlations=Object.fromEntries(Array.from({length:100},(_,k)=>['T'+k,((k+i)%10)/10]));
    const predictions=Object.fromEntries(plan.slice(20,40).map(t=>[t.spec.rule,(i*t.id%113)/113]));
    return {ticker,issuer_id:'I'+Math.floor(i/2),sector:'G'+(Math.floor(i/2)%12),score:(i*59)%103,
      date:(year-1)+'-12-28',mom:i%9,lowvol:i%8,months_up:i%11,reversal:i%13,roa:i%17,book:i%3,
      growth:i%15,tone:i%31,beat_prob:i%23/23,raw_prob:i%29/29,upside:i%49/50,downside:i%33/33,
      volatility:.2+i/1000,correlations,predictions};
  });
  const info={year,signal:(year-1)+'-12-28',known:(year-1)+'-11-30',end:year+'-12-29',
    entry:(year-1)+'-12-29',spy:.08,qqq:.1,legacy:.03};
  const baseFit={cutoff:info.signal,known:info.known,through:info.known,n:1600};
  const fits=Object.fromEntries(plan.slice(20,40).map(t=>[t.spec.rule,
    {cutoff:info.signal,known:(year-1)+'-09-30',through:(year-1)+'-09-30',n:1200}]));
  return {info,baseFit,fits,tape,signal:{year,rows,trend:j%2===0,highvol:j%2!==0}};
});
const draw=sampler(years[0].signal);
const reversed=sampler({...years[0].signal,rows:years[0].signal.rows.slice().reverse()});
ok(JSON.stringify(draw(plan[0].spec,1))===JSON.stringify(reversed(plan[0].spec,1)));
for(const t of plan){
  const random=draw(t.spec,14);
  ok(new Set(random.map(r=>r.issuer)).size===t.spec.size);
  const selected=orders(t.id<=10?{...t.spec,rule:'blend'}:t.spec,years[0].signal);
  ok(selected.length===t.spec.size);
}
const api=evaluate(years,plan);
const results=plan.slice(0,10).map(t=>metrics(t,api.run(t)));
ok(results.every(r=>Number.isFinite(r.excess)));
const out=api.run(plan[0]);
ok(out.randomN===10000 && out.randomAtLeast>=0&&out.randomAtLeast<=10000);
ok(out.sensitivity.affected>0 && out.sensitivity.downside<=out.sensitivity.upside);
ok(out.folds.every(f=>f.picks.length===12));
const exact=[11860.721063,9982.454296,10932.668131,12657.184184,14523.228839];
const spy=[.28729,-.18175,.26176,.24886,.17719];
ok(exact.filter((v,i)=>v/(exact[i-1]||10000)-1>spy[i]).length===1);
console.log({passed,fixtureRandomPaths:out.randomN,syntheticTrials:results.length});
const {campaign,SEAL}=require('./runner.cjs');
const db=new Map(),state={seal:SEAL,code:'test',dataset:'synthetic'};
const adapter={verify:()=>state,get:id=>db.get(id),put:(id,x)=>db.set(id,JSON.parse(JSON.stringify(x))),
  start:id=>id,fail:(_,id,why)=>{throw Error(id+' '+why)},
  run:t=>api.run(t),replay:t=>api.run(t),explain:()=> 'Synthetic coverage only.',review:()=>({finding:'fixture',failures:'fixture',next:'fixture'})};
for(let n of [10,20,30,40,50]){
 adapter.pauseAfter=n===50?0:n;
 const run=campaign(adapter,plan);
 ok(run.completed===n);
 if(n===50)ok(run.report.every(r=>r.holm===1));
}
const later=api.run(plan[20]);
ok(later.folds.every((f,i)=>f.known===years[i].fits.prices_only.known && f.fit.n===1200));
ok(api.run(plan[10]).folds.every(f=>f.known===null && f.training==='rule'));
function rejects(fn,msg){
  let failed=false;
  try{fn()}catch(e){failed=String(e).includes(msg)}
  ok(failed);
}
const prior=years[0].fits.no_accounts.known;
years[0].fits.no_accounts.known=years[0].info.signal;
rejects(()=>api.run(plan[21]),'unverified prediction dates');
years[0].fits.no_accounts.known=prior;
const old=db.get('trial-01'),clean=JSON.stringify(old);
old.output.nav[2]+=.01;
rejects(()=>campaign(adapter,plan),'cached replay differs');
const restored=JSON.parse(clean);
restored.output.folds[0].picks[0].ticker='DIFFERENT';
db.set('trial-01',restored);
rejects(()=>campaign(adapter,plan),'cached replay differs');
db.set('trial-01',JSON.parse(clean));
const example=JSON.parse(clean).output;
for(const f of example.folds){f.net=.05;f.control=.06;f.spy=.04}
const m=metrics(plan[0],example);
ok(m.p===1/32 && m.controlP===1);
const {duplicates}=require('./runner.cjs');
const foo=JSON.parse(clean),bar=JSON.parse(clean);
bar.trial.id=99;
for(const f of bar.output.folds){f.picks.reverse();f.sameControl=true}
const aliases=duplicates([foo,bar]);
ok(aliases.distinctPaths===1 && aliases.matches.at(-1).matched===1 && aliases.matches.at(-1).identicalControl);
const flat=years.map(y=>({...y,signal:{...y.signal,trend:true,highvol:false}}));
for(const id of [48,49]){
  const flatPicks=flat.map(y=>orders(plan[id-1].spec,y.signal));
  const refPicks=flat.map(y=>orders({rule:plan[id-1].control,cap:2,size:12},y.signal));
  const {basketKey}=require('./runner.cjs');
  ok(flatPicks.every((p,i)=>basketKey(p)===basketKey(refPicks[i])));
}
console.log({passed,fixtures:50,matchedDrawGroups:new Set([...db.entries()].filter(([k])=>k.startsWith('trial-')).map(([k,v])=>v.output.randomGroup)).size});

const {readBatch,page,html}=require('./report.cjs');
const reportRun=campaign(adapter,plan);
const payload=readBatch(adapter,reportRun);
ok(payload.rows.length===50&&payload.reviews.length===5);
let elements={};
const doc={getElementById:k=>elements[k]??={value:({year:'2025',ref:'spy',cost:'net',trial:'1'})[k]||'',focus(){},scrollIntoView(){}}};
const render=html(payload),script=render.split('<script>')[1].split('</script>')[0];
const document=doc;
eval(script);
ok(Object.keys(elements).every(k=>render.includes('id="'+k+'"')));
const previous=elements.metrics.innerHTML;
elements.ref.value='control';elements.cost.value='stress';elements.cost.onchange();
ok(elements.metrics.innerHTML!==previous&&elements.note.textContent.includes('50 bps'));
elements.year.value='2023';
elements.all.onclick({target:{closest:()=>({dataset:{open:'21'}})}});
ok(elements.timing.textContent.includes('2022-09-30'));
ok(elements.picks.innerHTML.split('<tr>').length===14);
elements.trial.value='11';elements.trial.onchange();
ok(elements.timing.textContent.includes('no fit'));
ok(!Object.values(elements).some(x=>/NaN|undefined/.test((x.innerHTML||'')+(x.textContent||''))));
payload.rows[0].trial.hypothesis='</script><img src=x>';
ok(!html(payload).includes('</script><img'));
console.log({reportPassed:passed,renderedBytes:render.length});

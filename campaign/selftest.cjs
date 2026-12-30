function selftest(api,plan){
 const {campaign,pSign,metrics,SEAL}=api;
 const db=new Map();let calls=0,failures=0,sealed=true,crash=true,checks=0;
 const assert=b=>{if(!b)throw Error("test failed");checks++};
 function rejects(f,reason){try{f()}catch(e){assert(String(e).includes(reason));return}throw Error("unexpected success")}
 function synthetic(t){
   return {drawdown:-.1,sharpe:.7,volatility:.2,randomN:10000,randomAtLeast:200,
    folds:[2021,2022,2023,2024,2025].map(year=>({year,known:(year-1)+'-11-30',signal:(year-1)+'-12-28',
      entry:(year-1)+'-12-29',end:year+'-12-29',fees:.001,unresolved:0,net:.1,spy:.08,qqq:.07,simple:.04,
      legacy:.075,control:.06,stress:.09,picks:Array.from({length:t.spec.size},(_,i)=>({ticker:'T'+i,issuer:'I'+i,
        sector:'G'+(i%10),weight:1/t.spec.size}))}))};
 }
 const io={get:id=>db.get(id),put:(id,x)=>{if(db.has(id))throw Error("overwrite");db.set(id,JSON.parse(JSON.stringify(x)))},
  verify:()=>({seal:sealed?SEAL:'wrong',dataset:'fixture',code:'test'}),start:(id)=>id+'-attempt',fail:()=>failures++,
  run:t=>{calls++;if(t.id===17&&crash){crash=false;throw Error("interrupted")}return synthetic(t)},
  explain:()=> 'Fixture only, no market evidence.',review:()=>({finding:'fixture',failures:'simulated',next:'continue'})};
 sealed=false;rejects(()=>campaign(io,plan),'integrity');assert(!db.size);
 sealed=true;rejects(()=>campaign(io,plan),'interrupted');assert(calls===17&&failures===1&&db.has('trial-16')&&!db.has('trial-17'));
 io.pauseAfter=20;assert(campaign(io,plan).completed===20 && calls===21);
 io.pauseAfter=0;const result=campaign(io,plan);assert(result.completed===50 && calls===51);
 assert(result.report.every(r=>r.p===1/32 && r.holm===1 && r.wins===5));
 assert([...db.keys()].filter(k=>k.startsWith('review-')).length===5);
 campaign(io,plan);assert(calls===51);
 const copy=()=>JSON.parse(JSON.stringify(plan));const alt=copy();alt[0].control='modified';rejects(()=>campaign(io,alt),'changed checkpoint');
 const dup=copy();dup[1].spec=dup[0].spec;rejects(()=>campaign(io,dup),'duplicate experiment');
 const cap=copy();cap[0].spec.size=21;rejects(()=>campaign(io,cap),'annual limit');
 const bad=(fn,why)=>{const t=plan[0],o=synthetic(t);fn(o.folds[0]);rejects(()=>metrics(t,o),why)};
 bad(f=>f.known=f.signal,'date boundary');
 bad(f=>f.end='2027-12-31','date boundary');
 bad(f=>f.picks[0].issuer='I1','duplicate');
 bad(f=>f.net=NaN,'missing return');
 bad(f=>f.picks[0].weight=.9,'weight sum');
 bad(f=>f.picks.forEach(p=>p.sector='one'),'industry limit');
 assert(pSign([0,0,0,0,0])===1);
 return {checks,completedFixtures:result.completed,simulatedFailures:failures};
}
function smoke(api,plan){
  const rows=Array.from({length:150},(_,i)=>({ticker:'T'+i,date:'2020-12-30',
    sector:'G'+i%12,issuer_id:'I'+Math.floor(i/2),beat_prob:(i*7%23)/23,
    upside:(i*31%67)/50-.3,downside:(i*43%79)/94,raw_prob:(i*5%73)/73}));
  const ran=new Set();
  for(const t of plan.slice(0,10)){
    const orders=api.firstCycle(t,rows);
    const changed=api.firstCycle(t,rows.slice().reverse().map(r=>({...r,loss:999,ret:-1,spy:.99,end:'2027-12-31'})));
    if(orders.length!==12 || new Set(orders.map(p=>p.issuer)).size!==12 ||
       orders.some(p=>orders.filter(o=>o.sector===p.sector).length>2)||
       JSON.stringify(orders)!==JSON.stringify(changed))throw Error('bad order');
    ran.add(orders.map(p=>p.ticker).sort().join(','));
  }
  if(ran.size!==10)throw Error('duplicate fixture baskets');
  return {syntheticStrategies:ran.size};
}
const api=require('./runner.cjs');
const plan=require('./plan.json');
console.log(selftest(api,plan),smoke(api,plan));

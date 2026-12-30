'use strict';
const {orders,sampler}=require('./allocation.cjs');
const {firstCycle,basketKey}=require('./runner.cjs');
const check=(b,s)=>{if(!b)throw Error(s)};
const sum=xs=>xs.reduce((a,b)=>a+b,0);
function step(opening,previous,picks,tape,bps,shock=1,daily=false){
  // Conditional on the submitted orders, missing entry prices leave cash.
  const positions=picks.map(p=>tape[p.ticker]);
  check(positions.every(x=>x&&x.path.length>=2&&Number.isFinite(x.path.at(-1))),'missing valuation');
  const inherited=sum([...previous.values()]);
  let rate=bps/10000;
  check(rate>=0&&rate<=.01,'invalid fee');
  let after=opening,turnover=0;
  const live=positions.filter(x=>x.filled);
  check(new Set(live.map(p=>p.security)).size===live.length,'security collision');
  for(let k=0;k<12;k++){
    turnover=inherited;
    for(let i=0;i<picks.length;i++)if(positions[i].filled){
      const need=after*picks[i].weight;
      turnover+=need-2*Math.min(previous.get(positions[i].security)||0,need);
    }
    const next=opening-rate*turnover;
    if(Math.abs(next-after)<1e-10){after=next;break}
    after=next;
  }
  const book=new Map();
  const curve=daily?new Float64Array(positions[0].path.length):null;
  let missing=0,exposure=0,closing=0,cash=0;
  for(let i=0;i<positions.length;i++){
    const p=positions[i],w=picks[i].weight,amount=after*w;
    if(p.unresolved){missing++;exposure+=w}
    const gross=p.filled?p.path.at(-1)*(p.unresolved?shock:1):1;
    check(Number.isFinite(gross)&&gross>=0,'invalid closing mark');
    const value=amount*gross;
    closing+=value;
    const fixed=p.filled && p.successor!==null ? amount*(p.cashRatio||0) : value;
    check(fixed>=0&&fixed<=value+1e-7,'invalid cash component');
    cash+=fixed;
    const key=p.successor??p.security;
    if(value>fixed)book.set(key,(book.get(key)||0)+value-fixed);
    if(curve){
      check(p.path.length===curve.length,'different session counts');
      for(let j=1;j<curve.length;j++)curve[j]+=amount*(p.filled?p.path[j]:1);
    }
  }
  check(Math.abs(sum([...book.values()])+cash-closing)<1e-6,'unbalanced closing');
  if(curve){
    curve[0]=opening;curve[curve.length-1]=closing;
    check(curve.every(v=>Number.isFinite(v)&&v>=0),'invalid daily mark');
  }
  return {book,closing,net:closing/opening-1,unresolved:missing,exposure,fees:rate*turnover,turnover:turnover/opening,curve};
}
function path(years,baskets,bps=10,shock=1,daily=false){
  let book=new Map(),cash=10000;
  const nav=[cash],folds=[];
  for(let i=0;i<years.length;i++){
    const a=step(cash,book,baskets[i],years[i].tape,bps,shock,daily);
    if(daily){
      nav.push(...a.curve.slice(1));
      const {book:_,curve:__,...details}=a;
      folds.push(details);
    }
    book=a.book;cash=a.closing;
  }
  if(!daily)return cash/10000-1;
  const r=nav.slice(1).map((x,i)=>x/nav[i]-1);
  const avg=sum(r)/r.length;
  const volatility=Math.sqrt(sum(r.map(x=>(x-avg)**2))/(r.length-1)*252);
  let peak=0,drawdown=0;
  for(const x of nav){peak=Math.max(peak,x);drawdown=Math.min(drawdown,x/peak-1)}
  check(volatility>0&&Number.isFinite(volatility),'unmeasurable risk');
  return {nav,folds,drawdown,volatility,sharpe:avg*252/volatility,total:cash/10000-1};
}
function population(years,spec,n=10000){
  const random=years.map(y=>sampler(y.signal));
  const base=[],loss=[],gain=[];
  let affected=0;
  for(let i=0;i<n;i++){
    const b=random.map(draw=>draw(spec,i));
    const t=path(years,b);
    base.push(t);
    if(b.some((p,y)=>p.some(r=>years[y].tape[r.ticker].unresolved))){
      affected++;loss.push(path(years,b,10,0));gain.push(path(years,b,10,1.5));
    }else{loss.push(t);gain.push(t)}
  }
  for(const s of [base,loss,gain])s.sort((a,b)=>a-b);
  return {base,loss,gain,affected};
}
function decide(spec,years,trial){
  const picks=[];
  for(const y of years){
    const basket=trial&&trial.id<=10?firstCycle(trial,y.signal.rows):orders(spec,y.signal,picks.at(-1));
    picks.push(basket);
  }
  return picks;
}
function quantile(x,p){
  const pos=(x.length-1)*p,i=Math.floor(pos);
  return x[i]+(pos-i)*((x[i+1]??x[i])-x[i]);
}
function evaluate(years,plan){
  const cache=new Map(),random=new Map();
  function account(rule){
    if(!cache.has(rule)){
      const t=plan.find(r=>r.spec.rule===rule);
      const spec=t?.spec||{rule,cap:2,size:12};
      const baskets=decide(spec,years,t);
      cache.set(rule,{baskets,...path(years,baskets,10,1,true)});
    }
    return cache.get(rule);
  }
  function run(t){
    const spec=t.spec,rule=spec.rule;
    const k=[spec.size,spec.cap,['inv_vol','risk_weights'].includes(rule)?rule:'equal'].join('-');
    const a=account(rule);
    const control=t.control==='spy'?null:account(t.control);
    const simple=account('momentum_skip');
    const stress=path(years,a.baskets,50,1,true);
    if(!random.has(k))random.set(k,population(years,spec));
    const dist=random.get(k);
    const downside=path(years,a.baskets,10,0),upside=path(years,a.baskets,10,1.5);
    const tail=(v,s)=>s.filter(r=>r>=v).length;
    function training(y){
      if((t.id>=11&&t.id<=20)||t.id===48)return {known:null,training:'rule',signalAsOf:y.info.signal};
      const alternative=t.id>=21&&t.id<=40;
      const fit=alternative?y.fits?.[rule]:y.baseFit;
      check(fit && fit.cutoff===y.info.signal && fit.known<fit.cutoff && fit.through<fit.cutoff && fit.n>0,'unverified prediction dates '+rule);
      return {training:alternative?rule:'original',fit,known:fit.known};
    }
    const folds=years.map((y,i)=>({
      ...y.info,...training(y),...a.folds[i],
      sameControl:!!control&&basketKey(a.baskets[i])===basketKey(control.baskets[i]),
      picks:a.baskets[i].map(r=>{
        const x=y.tape[r.ticker];
        return {...r,security:x.security,gross:x.path.at(-1)-1,status:x.status,unresolved:x.unresolved};
      }),stress:stress.folds[i].net,simple:simple.folds[i].net,
      control:control?control.folds[i].net:y.info.spy
    }));
    const {sharpe,volatility,drawdown,nav}=a;
    return {folds,sharpe,volatility,drawdown,nav,randomN:dist.base.length,
      randomAtLeast:tail(a.total,dist.base),randomGroup:k,
      randomQuantiles:[.05,.5,.95].map(q=>quantile(dist.base,q)),
      sensitivity:{affected:dist.affected,downside,upside,stress:stress.total,
        downsideAtLeast:tail(downside,dist.loss),upsideAtLeast:tail(upside,dist.gain)}};
  }
  return {run,account};
}
module.exports={step,path,population,evaluate};

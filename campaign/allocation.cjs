'use strict';
const check=(ok,msg)=>{if(!ok)throw Error(msg)};
const compare=(a,b)=>a.ticker<b.ticker?-1:a.ticker>b.ticker?1:0;
function weights(rule,rows){
  const risk=rule==='inv_vol'?'volatility':rule==='risk_weights'?'downside':null;
  const raw=rows.map(r=>{
    if(!risk)return 1;
    check(Number.isFinite(r[risk])&&r[risk]>=0,'invalid risk');
    return 1/Math.max(.01,r[risk]);
  });
  const sum=raw.reduce((s,x)=>s+x,0);
  return rows.map((r,i)=>({ticker:r.ticker,sector:r.sector,issuer:r.issuer_id,score:r.value??null,weight:raw[i]/sum}));
}
function take(rows,spec,diversify=false){
  const seen=new Set(),counts=new Map(),held=[];
  const canPick=r=>r.issuer_id&&!r.issuer_id.startsWith('UNKNOWN:')&&!seen.has(r.issuer_id)
    &&(counts.get(r.sector)||0)<spec.cap;
  function add(r){
    seen.add(r.issuer_id);counts.set(r.sector,(counts.get(r.sector)||0)+1);held.push(r);
  }
  if(diversify){
    const short=rows.slice(0,60);
    while(held.length<spec.size){
      let top=null,best=-Infinity;
      for(const r of short){
        if(!canPick(r))continue;
        const corr=held.reduce((s,h)=>s+Math.max(0,r.correlations[h.ticker]),0)/Math.max(1,held.length);
        check(Number.isFinite(corr),'missing correlation');
        const value=r.value-25*corr;
        if(value>best){best=value;top=r}
      }
      check(top,'cannot diversify');add({...top,value:best});
    }
  }else for(const r of rows){
    if(canPick(r))add(r);
    if(held.length===spec.size)break;
  }
  check(held.length===spec.size && held.length<=20,'infeasible roster');
  return weights(spec.rule,held);
}
function orders(spec,signal,prior=[]){
  const rows=signal.rows,rule=spec.rule;
  const retained=new Set(prior.map(p=>p.ticker));
  const factors={
    momentum_skip:'mom',low_vol:'lowvol',trend_consistency:'months_up',
    relative_reversal:'reversal',roa:'roa',book_value:'book',sales_growth:'growth',
    quality_value:['roa','book'],quality_momentum:['roa','mom'],news_tone:['tone','mom']
  };
  const modes=['blend','broader','concentrated','tight_cap','loose_cap','inv_vol','risk_weights','buffer','diversify_corr'];
  const ranking=rows.map(r=>{
    let score;
    if(modes.includes(rule))score=r.score;
    else if(rule==='trend_regime')score=signal.trend?r.mom:r.lowvol;
    else if(rule==='vol_regime')score=signal.highvol?-r.downside:r.upside;
    else if(rule==='chance')score=r.beat_prob;
    else if(rule==='defense')score=-r.downside;
    else if(rule==='upper')score=r.upside;
    else if(Object.hasOwn(factors,rule)){
      const cols=[factors[rule]].flat();
      score=cols.reduce((a,k)=>a+r[k],0)/cols.length;
    }else score=r.predictions?.[rule];
    check(Number.isFinite(score),'invalid score '+rule);
    return {...r,value:score};
  }).sort((a,b)=>b.value-a.value||compare(a,b));
  if(rule==='buffer'){
    const head=ranking.slice(0,24).filter(r=>retained.has(r.ticker));
    return take(head.concat(ranking),spec);
  }
  return take(ranking,spec,rule==='diversify_corr');
}
function sampler(signal){
  const grouped=new Map();
  for(const row of signal.rows.slice().sort(compare)){
    if(!row.issuer_id||row.issuer_id.startsWith('UNKNOWN:'))continue;
    if(!grouped.has(row.issuer_id))grouped.set(row.issuer_id,[]);
    grouped.get(row.issuer_id).push(row);
  }
  const issuers=[...grouped.values()];
  return function(spec,draw){
    // Seed by draw number and year. Sample issuers first, then share classes.
    let s=(0x51A7A+draw*1009+signal.year*10000019)>>>0;
    const next=()=>{
      let z=(s+=0x6D2B79F5)>>>0;
      z=Math.imul(z^(z>>>15),z|1);z^=z+Math.imul(z^(z>>>7),z|61);
      return ((z^(z>>>14))>>>0)/4294967296;
    };
    function* permute(){
      const a=issuers.slice();
      for(let i=a.length-1;i>=0;i--){
        const j=Math.floor((i+1)*next());const pool=a[j];a[j]=a[i];
        yield pool[Math.floor(next()*pool.length)];
      }
    }
    return take(permute(),spec);
  };
}
module.exports={orders,sampler,weights};

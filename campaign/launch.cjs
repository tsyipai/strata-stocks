'use strict';
const {campaign,SEAL}=require('./runner.cjs');
const {evaluate}=require('./sim.cjs');
const {disk}=require('./disk.cjs');
const path=require('node:path');
const {execFileSync}=require('node:child_process');
const plan=require('./plan.json');
const ROOT=path.resolve(__dirname,'..');
const program=process.env.STRATA_PYTHON||path.join(ROOT,'.venv','bin','python');
const directory=path.join(__dirname,'runs','research-01');
function check(v,s){if(!v)throw Error(s)}
function python(mod,action){
  return JSON.parse(execFileSync(program,['-B','-m','campaign.'+mod,action],
    {cwd:ROOT,encoding:'utf8',maxBuffer:128*1024*1024,stdio:['ignore','pipe','inherit']}));
}
function verify(){
  const state=python('bridge','verify');
  check(state.seal===SEAL,'incorrect paper hash');
  return state;
}
function same(a,b){
  check(a.code===b.code&&a.dataset===b.dataset&&a.seal===SEAL&&b.seal===SEAL,'research provenance changed');
}
function replay(data){
  const model=evaluate(data.years,plan);
  const test=model.account('blend');
  const reference=data.years.flatMap((y,i)=>y.baseline.slice(i?1:0));
  check(reference.length===test.nav.length && reference.every((v,i)=>Math.abs(v-test.nav[i])<1e-5),'independent daily reconciliation failed');
  check(Math.abs(test.nav.at(-1)-14523.228839)<1e-5,'prior closing balance');
  return model;
}
function install(data,cache){
  same(data.state,cache.state);
  for(const [rule,byYear] of Object.entries(cache.results)){
    for(const y of data.years){
      const fit=byYear[y.info.year];
      check(fit.cutoff===y.info.signal && fit.known<fit.cutoff && fit.through<fit.cutoff,'forecast cutoff');
      const {values,...meta}=fit;
      (y.fits??={})[rule]=meta;
      for(const row of y.signal.rows){
        const value=fit.values[row.ticker];
        check(Number.isFinite(value),'forecast missing');
        (row.predictions??={})[rule]=value;
      }
    }
  }
}
const pct=x=>(100*x).toFixed(2)+'%';
function explain(t,s,o){
  const avg=s.paired.reduce((x,y)=>x+y,0)/s.paired.length;
  return 'Beat SPY in '+s.wins+' of five years. Average annual difference from '+t.control+
   ' was '+(100*avg).toFixed(2)+' percentage points. Total return at 50 bps was '+pct(o.sensitivity.stress)+
   '. Unresolved position-years totaled '+s.missing+'.';
}
function review(batch,count){
  const good=batch.filter(r=>r.summary.excess>0);
  const potential=batch.filter(r=>r.summary.paired.filter(x=>x>0).length>=3 && r.output.sensitivity.stress>r.summary.total-r.summary.excess);
  const weak=batch.filter(r=>r.summary.paired.filter(x=>x>0).length<3);
  const todo=['Check whether the same effect survives simple standalone inputs.',
    'Test dependence on statement, valuation, news and macroeconomic coverage.',
    'Compare objective functions using a common feature set.',
    'Assess sensitivity to concentration, risk sizing and regimes.',
    'Review matched random portfolios, missing exits, multiplicity and stability before recommending a new prospective test.'];
  return {finding:good.length+' of 10 exceeded SPY. '+potential.length+' beat their named controls in at least three years and beat SPY at 50 bps.',
    failures:weak.length?'Failed to beat control in three years or more in trials '+weak.map(x=>x.trial.id).join(', ')+'.':'Every rule had a majority of annual control wins. Inspect concentration and errors.',
    missing:batch.reduce((n,r)=>n+r.summary.missing,0),next:todo[count/10-1]};
}
function main(limit){
  check([10,20,30,40,50].includes(limit),'Use the next ten-trial checkpoint');
  const state=verify(),adapter=disk(directory,{verify,pauseAfter:limit===50?0:limit,explain,review});
  const fsCache=require('node:fs');
  const hash=b=>require('node:crypto').createHash('sha256').update(b).digest('hex');
  const exportDir=path.join(__dirname,'cache',hash(JSON.stringify(state)));
  const snapshot=path.join(exportDir,'annual.json');
  const sumfile=snapshot+'.sha256';
  if(!fsCache.existsSync(sumfile)){
    const body=JSON.stringify(python('bridge','export'));
    fsCache.mkdirSync(exportDir,{recursive:true});
    fsCache.writeFileSync(snapshot,body);
    fsCache.writeFileSync(sumfile,hash(body));
  }
  const bytes=fsCache.readFileSync(snapshot);
  check(hash(bytes)===fsCache.readFileSync(sumfile,'utf8'),'annual snapshot checksum');
  const data=JSON.parse(bytes);
  same(state,data.state);
  const model=replay(data);
  function loadFit(name){
    const file='fit-'+name;
    if(!adapter.get(file)){
      console.log('Fitting',name);
      const result=python('train',name);
      same(state,result.state);adapter.put(file,result);
    }
    install(data,adapter.get(file));
  }
  adapter.run=t=>{
    if(t.id>=21&&t.id<=30)loadFit(t.spec.rule);
    if(t.id>=31&&t.id<=40)loadFit('alternative');
    const out=model.run(t);
    console.log(t.id,t.spec.rule,pct(out.nav.at(-1)/10000-1));
    return out;
  };
  adapter.replay=adapter.run;
  const result=campaign(adapter,plan);
  same(state,verify());
  const {readBatch,html}=require('./report.cjs');
  const fs=require('node:fs');
  const reportFile=path.join(directory,'report-'+limit+'.html');
  const content=html(readBatch(adapter,result));
  if(!fs.existsSync(reportFile)){
    const temp=reportFile+'.'+process.pid+'.tmp';
    fs.writeFileSync(temp,content,{flag:'wx'});
    try{fs.linkSync(temp,reportFile)}finally{fs.unlinkSync(temp)}
  }
  check(fs.readFileSync(reportFile,'utf8')===content,'changed research report');
  console.log(reportFile);
  console.log(JSON.stringify({completed:result.completed,distinct:result.distinctPaths,matches:result.matches,review:adapter.get('review-'+limit)},null,2));
}
if(require.main===module)main(Number(process.argv[2]||10));
module.exports={review,explain,replay,install};

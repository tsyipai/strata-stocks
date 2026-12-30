'use strict';
// Run with node dashboard/test.cjs. Exercise the shipped scripts offline.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const root = path.dirname(__dirname);
const read = file => fs.readFileSync(path.join(root,file),'utf8');
const html = read('index.html');
const data = vm.runInNewContext(read('dashboard/data.js') + '\nDATA');
const matches = (str,re) => Array.from(str.matchAll(re), m => m[1]);
const pct = n => (100*n).toFixed(2)+'%';
const money = n => '$'+Math.round(n*10000).toLocaleString('en-US');

function dashboard(paper=data.paper) {
  const element = props => ({...props, classList:{toggle(){}}, setAttribute(k,v){this[k]=String(v)}});
  const ids = Object.fromEntries(matches(html,/\bid="([^"]+)"/g).map(id=>[id,element({id})]));
  const buttons = id => Array.from(html.split('id="'+id+'"')[1].split('</div>')[0]
    .matchAll(/<button([^>]*)>([^<]+)<\/button>/g), ([,attrs,textContent]) =>
      element({textContent,dataset:{mode:attrs.match(/data-mode="(\w+)"/)?.[1]}}));
  const periods = buttons('periods'), modes = buttons('mode');
  const sections = matches(html,/<section id="(\w+)"/g).map(id=>ids[id]);
  const tabs = matches(html.match(/<nav[^>]*>(.*?)<\/nav>/s)[1],/href="([^"]+)"/g).map(hash=>element({hash}));
  const groups = {'#periods button':periods,'#mode button':modes,'main section':sections,'nav a':tabs};
  const document = {querySelectorAll:q=>groups[q],querySelector:q=>ids[q.slice(1)]};
  Object.assign(ids.plot,{clientWidth:760,clientHeight:310,getBoundingClientRect:()=>({left:10})});
  ids.cursor = element({});
  const location = {hash:''}, handlers = {};
  const window = {scrollTo(){},addEventListener(k,fn){handlers[k]=fn}};
  class ResizeObserver {constructor(fn){handlers.resize=fn} observe(node){assert.equal(node,ids.graph)}}
  vm.runInNewContext(read('dashboard/site.js'),{DATA:{...data,paper},document,location,window,ResizeObserver},
                     {filename:'dashboard/site.js'});
  return {...ids,periods,modes,sections,tabs,resize:handlers.resize,
          go(hash){location.hash=hash;handlers.hashchange()}};
}

test('Local links, assets and section navigation',()=>{
  const d=dashboard();
  for(const url of matches(html,/\b(?:href|src)="([^"]+)"/g)) {
    if(url.startsWith('#')) assert.ok(d.sections.some(s=>'#'+s.id===url),url);
    else if(url.startsWith('https://')) assert.ok(new URL(url).hostname);
    else assert.ok(fs.statSync(path.resolve(root,url.split(/[?#]/)[0])).isFile(),url);
  }
  for(const hash of [...d.tabs.map(t=>t.hash),'#unknown']) {
    d.go(hash);
    const active = hash==='#unknown'?'#performance':hash;
    assert.deepEqual(d.sections.filter(s=>!s.hidden).map(s=>'#'+s.id),[active]);
    assert.deepEqual(d.tabs.filter(t=>t['aria-current']==='page').map(t=>t.hash),[active]);
  }
});

test('Every chart mode and period updates the graph, legend and daily summary',()=>{
  const d=dashboard();
  assert.deepEqual(d.periods.map(b=>parseInt(b.textContent)),[1,3,5,10,15]);
  assert.deepEqual(d.modes.map(b=>b.dataset.mode),['growth','loss']);
  for(const b of d.periods) for(const m of d.modes) {
    b.onclick(); m.onclick();
    const y=parseInt(b.textContent), p=data.periods[y], mode=m.dataset.mode;
    assert.equal(p[mode].length,y*12);
    for(const button of [...d.periods,...d.modes])
      assert.equal(button['aria-pressed'],String(button===b||button===m));
    assert.ok(d.range.textContent.startsWith('Jan '+(2026-y)+' – Dec 2025'));
    assert.doesNotMatch(d.plot.innerHTML,/NaN|undefined|Infinity/);
    assert.equal(matches(d.plot.innerHTML,/<path\b([^>]*fill="none"[^>]*)>/g).length,3);
    assert.deepEqual(matches(d.legend.innerHTML,/class="stat">([^<]+)/g),
                     Array.from(p[mode].at(-1),mode==='growth'?money:pct));
    const rows=matches(d.comparison.innerHTML,/<tr>(.*?)<\/tr>/g);
    assert.equal(rows.length,3);
    rows.forEach((row,j)=>{
      const end=p.growth.at(-1)[j];
      assert.deepEqual(matches(row,/<td>([^<]+)<\/td>/g),[money(end),pct(end-1),pct(p.cagr[j]),pct(p.drawdown[j])]);
    });
  }
});

test('Pointer and keyboard cover every month, from January through December 2025',()=>{
  const d=dashboard();
  for(const b of d.periods) {
    b.onclick();
    const years=parseInt(b.textContent);
    d.plot.onpointerdown({clientX:0});
    assert.equal(d.asof.textContent,'Initial value');
    const key=key=>d.plot.onkeydown({key,preventDefault(){}});
    for(let i=0;i<12*years;i++) {
      key('ArrowRight');
      const expected = new Date(2026-years,i,1).toLocaleString('en-US',{month:'short',year:'numeric'});
      assert.equal(d.asof.textContent,expected,b.textContent+' month '+(i+1));
    }
    key('ArrowLeft');
    assert.equal(d.asof.textContent,'Nov 2025');
    d.plot.onpointerleave({pointerType:'mouse'});
    assert.equal(d.asof.textContent,'Dec 2025');
  }
});

test('Axis dates remain distinct at both widths',()=>{
  const d=dashboard();
  for (const width of [760,310]) for(const b of d.periods){
    d.plot.clientWidth=width;
    b.onclick(); d.resize();
    const ticks=matches(d.plot.innerHTML,/<text [^>]*>([^<]+)<\/text>/g).filter(s=>!s.startsWith('$'));
    assert.ok(ticks.length>=2);
    assert.equal(new Set(ticks).size,ticks.length,b.textContent+' '+ticks.join(', '));
    assert.match(ticks.at(-1),/^(2025|Dec (?:[’']|20)25)$/);
  }
});

test('Paper tracker distinguishes pending, unavailable, flat, positive and negative marks',()=>{
  const example={through:'2027-02-01',accounts:Array.from({length:10},()=>[null,null])};
  [null,0,.0125,-.036].forEach((value,i)=>example.accounts[i]=[example.through,value]);
  for(const p of [data.paper,example]){
    const d=dashboard(p);
    d.go('#portfolios');
    assert.equal(d.date.textContent,'Verified through '+p.through);
    const rows=matches(d.accounts.innerHTML,/<tr>(.*?)<\/tr>/g);
    assert.equal(rows.length,10);
    rows.forEach((row,i)=>{
      const [date,value]=p.accounts[i];
      assert.ok(row.includes('>'+String.fromCharCode(65+i)+'</span>'));
      assert.deepEqual(matches(row,/<td>([^<]+)<\/td>/g),[date||'Pending',value===null?'—':pct(value)]);
    });
  }
});

test('Status update restricts states, amounts, dates, account count and embedded content',()=>{
  const valid=vm.runInNewContext(read('dashboard/site.js').split('function validStatus')[1]
    .split('if(location.protocol')[0].replace(/^\(p\)/,'function validStatus(p)')+';validStatus',{DATA:data});
  const fresh=JSON.parse(read('dashboard/status.json'));
  assert.ok(valid(fresh));
  const wrong=a=>({...fresh,accounts:[a,...fresh.accounts.slice(1)]});
  assert.ok(!valid({...fresh,through:'<bad>'}));
  assert.ok(!valid({...fresh,accounts:[]}));
  assert.ok(!valid(wrong(['<script>',1,'live'])));
  assert.ok(!valid(wrong([null,.2,'pending'])));
  assert.ok(!valid(wrong([null,null,'<bad>'])));
});

test('Phase 9 finalists, controls, all policies, transfers, sort and search',()=>{
  const source=read('phase9/Results.html').split('<script>')[1].split('</script>')[0];
  const el={};
  for(const id of ['query','filter','sort','list','bench','count','details']){
    el[id]={value:'',style:{},children:[],add(){}};
  }
  el.filter.value='finalists';
  el.sort.value='id';
  vm.runInNewContext(source,{document:{getElementById:id=>el[id]},Option:class {}});
  assert.equal(matches(el.bench.innerHTML,/<tr>(.*?)<\/tr>/g).length,3);
  assert.equal(el.count.textContent,'6 of 250 trials');
  assert.match(el.details.innerHTML,/V040/);
  assert.match(el.details.innerHTML,/11.52%/);
  assert.match(el.details.innerHTML,/0.9979/);
  for(const [code,n] of Object.entries({all:250,M:30,T:20,V:40,E:50,Q:40,C:30,R:40})){
    el.filter.value=code;
    el.filter.oninput();
    assert.equal(matches(el.list.innerHTML,/data-id="(\w+)"/g).length,n);
    assert.doesNotMatch(el.list.innerHTML,/undefined|NaN/);
  }
  el.filter.value='all';
  el.sort.value='cagr';el.sort.oninput();
  assert.match(el.list.innerHTML,/^<tr data-id="E015"/);
  el.query.value='t008';el.query.oninput();
  assert.equal(el.count.textContent,'1 of 250 trials');
  assert.match(el.details.innerHTML,/Transfer of V040/);
  el.query.value='no results';el.query.oninput();
  assert.equal(el.details.style.display,'none');
});

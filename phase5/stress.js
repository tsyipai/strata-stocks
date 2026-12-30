  const base=converted(ready[0].output.summary.spy);
  const tests=[['cagr','Standard cost'],['stressCagr','Higher cost'],['zeroCagr','Write-offs'],['omit','Exclude two'],['omitStress','Both stresses']];
  const nAbove=k=>ready.filter(t=>t.output.summary[k]>base).length;
  el('gauntlet').innerHTML='<div class="checks card"><div><h3>Above SPY</h3><small>'+pct(base,false)+' annualized</small></div>'+
    tests.map(([k,name])=>'<button data-stress="'+k+'" aria-pressed="false"><small>'+name+'</small><b>'+nAbove(k)+' <em>/ '+ready.length+'</em></b><span><i style="width:'+100*nAbove(k)/ready.length+'%"></i></span></button>').join('')+
    '</div><p class="explain">Sort by a scenario above. Higher costs charge 0.50% per side. Exclusions hold NVIDIA and AMD allocations in cash. The chart always uses standard costs.</p>';
  el('gauntlet').onclick=e=>{
    const b=e.target.closest('[data-stress]');
    if(!b)return;
    el('sort').value=b.dataset.stress;
    el('group').value=el('search').value='';
    view='stress';filter();
    if(el('choose').offsetWidth)browse(true);
  };
  function stress(){
    const t=trial,s=t.output.summary;
    const scenarios=[...tests,['redistributed','Reallocate both'],['redistributedStress','Reallocate at 0.50%']];
    const rows=scenarios.map(([k,l])=>[l,gain(s[k]),gap(s[k],base),nAbove(k)+' / '+ready.length]);
    const windows=periods(t);
    const bound=Math.max(.001,...windows.map(v=>Math.abs(v.gap)));
    const wins=windows.filter(v=>v.gap>0).length;
    const segmentButtons=windows.map(v=>{
      const key=['early','middle','5'][v.j];
      const color=v.gap>0?'#0b9274':'#c04859';
      const w=Math.abs(v.gap)/bound*50;
      return '<button data-period="'+key+'" aria-pressed="'+(range===key)+'" aria-label="Chart '+spans[v.j]+', '+pct(v.gap,true,2,' percentage points')+' versus SPY">'+
        '<header>'+spans[v.j]+'<b>'+gain(v.gap,' pp')+'</b></header>'+
        '<div class="bar"><i style="background:'+color+';width:'+w+'%;left:'+(v.gap<0?50-w:50)+'%"></i></div>'+
        '<div class="line">Trial '+pct(v.net)+' · SPY '+pct(v.spy)+'</div>'+
        '<div class="line">Control '+pct(v.control)+' · QQQ '+pct(v.qqq)+'</div></button>';
    }).join('');
    const members=ready.filter(r=>r.group===t.group);
    const beat=members.filter(r=>r.output.summary.cagr>control(r).summary.cagr).length;
    const recent=members.filter(r=>r.output.summary.recent>control(r).summary.recent).length;
    const context=t.group==='News'?' The underlying adjustment and coverage are held fixed in each control. No archived tone entered the first four annual decisions.':'';
    content.innerHTML='<h2>When did it beat SPY?</h2>'+
      '<p>Trial '+t.id+' led in <strong>'+wins+' of 3</strong> five-year periods. Bars show the annualized gap from SPY in percentage points. Select a period to see its daily path above.</p>'+
      '<div class="phases">'+segmentButtons+'</div>'+
      '<p class="note"><strong>'+esc(t.group)+'</strong> · '+beat+' of '+members.length+' beat their matched controls over 2011–2025. In 2021–2025, '+recent+' of '+members.length+' did.'+context+'</p>'+
      '<div class="twocol"><div><h3>Stress rank '+s.rank+' of '+ready.length+'</h3>'+
      '<p>The first five scenarios determine rank by the smallest annualized gap versus SPY. Ties favor smaller drawdowns, then lower trial numbers.</p>'+
      table(['Scenario','Annualized','vs. SPY','Above SPY'],rows,'Annualized growth by scenario')+
      '<p class="footnote">SPY keeps both companies. The last two cases redistribute their allocations among other selected stocks when possible. ETF targets stay unchanged.</p></div>'+
      '<div><h3>How fragile is the result?</h3>'+
      fact('Worst stress gap vs. SPY',gain(s.worstGap,' pp'))+
      fact('Weakest five-year gap vs. SPY',gain(s.minPeriodGap,' pp'))+
      fact('Years ahead of SPY',s.wins+' / 15')+
      fact('Change at higher cost',gap(s.stressCagr,s.cagr))+
      fact('Change on excluding both stocks',gap(s.omit,s.cagr))+
      fact('Adjusted p-value vs. SPY',dec(t.holm,4))+
      fact('Adjusted p-value vs. control',dec(t.controlHolm,4))+
      fact('Unresolved intervals',String(s.unresolved))+
      '<p class="note">The same years informed earlier research. These summaries, including the five-year comparisons, cannot establish an advantage on new market data.</p></div></div>';
    content.querySelectorAll('tbody tr').forEach((row,i)=>{
      if(i<5 && Math.abs(s[tests[i][0]]-base-s.worstGap)<1e-9)row.classList.add('highlight');
    });
  }

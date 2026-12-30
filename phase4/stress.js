  const base=converted(ready[0].output.summary.spy);
  const tests=[['cagr','Standard cost'],['stressCagr','Higher cost'],['zeroCagr','Write-offs'],['omit','Exclude two'],['omitStress','Both stresses']];
  const nAbove=k=>ready.filter(t=>t.output.summary[k]>base).length;
  el('gauntlet').innerHTML='<div class="checks card"><div><h3>Above SPY</h3><small>'+pct(base,false)+' annualized</small></div>'+
    tests.map(([k,name])=>'<button data-stress="'+k+'" aria-pressed="false"><small>'+name+'</small><b>'+nAbove(k)+' <em>/ 200</em></b><span><i style="width:'+100*nAbove(k)/200+'%"></i></span></button>').join('')+
    '</div><p class="explain">Select a scenario to sort all 200 trials. Higher costs are 0.50% per trade side. Exclusions leave NVIDIA and AMD allocations in cash. Both stresses combine those changes.</p>';
  el('gauntlet').onclick=e=>{
    const b=e.target.closest('[data-stress]');
    if(!b)return;
    el('sort').value=b.dataset.stress;el('group').value=el('search').value='';view='stress';filter();
    if(el('choose').offsetWidth)browse(true);
  };
  function stress(){
    const t=trial, s=t.output.summary;
    const q=payload.boundary.filter(b=>b.trial===t.id);
    const scenarios=[...tests,['redistributed','Exclude and reallocate'],['redistributedStress','Reallocate at 0.50%']];
    const rows=scenarios.map(([k,l])=>[l,gain(s[k]),gap(s[k],base),nAbove(k)+' / 200']);
    const d=payload.matched.find(x=>x.id===t.id);
    const extras=d?'<h3 class="spaced">What did buying back add?</h3>'+
      fact('Re-entry signals',s.restores)+fact('vs. staying out after the sale',gap(s.cagr,control(t).summary.cagr))+
      fact('vs. no discretionary sales',gap(s.cagr,controls.reset.output.summary.cagr))+
      fact('vs. equal weights at the same exposure',gap(s.cagr,d.matchedCagr)):
      '<h3 class="spaced">How much came from two stocks?</h3>'+
      fact('Change on leaving the slots in cash',gap(s.omit,s.cagr))+
      fact('Change on reallocation',gap(s.redistributed,s.cagr))+
      '<p class="footnote">Reallocation spreads the omitted weights over other selected stocks if any remain. Reserve ETFs keep their target weights. These two diagnostics do not affect rank.</p>';
  
    content.innerHTML='<div class="twocol"><div><h2>Stress rank '+s.rank+' of 200</h2>'+
      '<p>Rank uses the smallest annualized gap against SPY across the first five scenarios. Ties favor shallower drawdowns, then lower trial numbers.</p>'+
      table(['Scenario','Annualized','vs. SPY','Above SPY'],rows,'Annual growth by scenario')+
      '<p class="footnote">SPY retains all its holdings. The two omitted winners were identified in earlier studies. The combined test stacks exclusions and higher fees.</p></div>'+
      '<div><h3>Can the result hold up?</h3>'+fact('Worst gap vs. SPY',gain(s.worstGap,' pp'))+
      fact('Adjusted p-value vs. SPY',dec(t.holm,4))+fact('Adjusted p-value vs. control',dec(t.controlHolm,4))+
      fact('Unresolved holding intervals',String(s.unresolved))+extras+
      '<p class="note">Historical simulations only. Reusing these years can favor lucky strategies. A high rank alone does not establish a reliable advantage.</p></div></div>'+
      (d?'<h3 class="spaced">Checks outside 2011–25</h3><p>Separate $10,000 starts. Earlier work used some of these prices. The 2026 period ends December 24.</p>'+
      table(['Period','Re-entry','Stay out','Hold basket','SPY','QQQ'],q.map(b=>[b.year+(b.year===2026?' partial':''),gain(b.net),gain(b.permanent),gain(b.hold),gain(b.SPY),gain(b.QQQ)]),'Additional years'):'');
    if(t.id===163)content.insertAdjacentHTML('beforeend','<p class="note"><strong>Why rank 1 still needs testing</strong> · The rule mixes momentum, sampled news tone and recent returns. Its 17.75% annual return fell to 17.05% when the tone signal was removed while retaining coverage. With higher fees, both exclusions and all uncertain holdings written off together, this trial and SPY each earned 13.95% annualized. Separately, applying two subsequently recovered holding returns moved the base result to 17.79%. These checks did not change the ranking.</p>');
    content.querySelectorAll('tbody tr').forEach((row,i)=>{if(i<5 && Math.abs(s[tests[i][0]]-base-s.worstGap)<1e-9)row.classList.add('highlight')});
  }

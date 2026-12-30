// Return paths start at the prior December close. The first point has no costs yet.
function replay(years, capital, bps, group) {
  const dates = [], values = [], annual = [], costs = [];
  let level = capital, last = {};
  for (const y of years) {
    const basket = ['picks','leaders'].includes(group);
    const syms = basket ? y[group] : [group];
    if (!syms.length || syms.length > 20 || new Set(syms).size !== syms.length)
      throw Error('Invalid holding count');
    const paths = syms.map(t => y.prices[t]);
    const avg = i => paths.reduce((s,p) => s+p[i],0)/paths.length;
    const sold = Object.keys(last).reduce((s,k) => s+(syms.includes(k)?0:last[k]),0);
    let fraction = 1;
    if (basket) {
      for (let i=0; i<10; i++) {
        const gross = syms.reduce((s,k) => s+Math.abs(fraction/syms.length-(last[k]||0)),sold);
        fraction = 1-gross*bps/10000;
      }
    }
    costs.push(level*(1-fraction));
    if (!dates.length) {dates.push(y.dates[0]);values.push(level)}
    for (let i=1; i<y.dates.length; i++) {
      dates.push(y.dates[i]);
      values.push(level*fraction*avg(i));
    }
    annual.push(values.at(-1)/level-1);
    level = values.at(-1);
    const total = avg(y.dates.length-1)*syms.length;
    last = Object.fromEntries(syms.map(t=>[t,y.prices[t].at(-1)/total]));
  }
  let high = capital;
  const drawdowns = values.map(v=>{high=Math.max(high,v);return v/high-1});
  const days = (Date.parse(dates.at(-1))-Date.parse(dates[0]))/86400000;
  const ratios = values.map(v=>v/capital-1);
  const daily = values.slice(1).map((v,i)=>v/values[i]-1);
  const mean = daily.reduce((a,b)=>a+b,0)/daily.length;
  return {dates, values, annual, drawdowns, ratios, costs,
    ret:ratios.at(-1), end:values.at(-1), draw:Math.min(...drawdowns),
    cagr:(1+ratios.at(-1))**(365.2425/days)-1,
    vol:Math.sqrt(daily.reduce((s,d)=>s+(d-mean)**2,0)/Math.max(1,daily.length-1)*252)};
}
if (typeof module !== 'undefined') module.exports = {replay};

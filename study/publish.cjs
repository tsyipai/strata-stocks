'use strict';
// Reuse the read-only, validated report inside Strata. All assets are local.
const fs=require('node:fs'),assert=require('node:assert/strict');
const {page,html}=require('../campaign/report.cjs');
const root=__dirname+'/../';
const read=p=>fs.readFileSync(root+p,'utf8');
const report=read('campaign/runs/research-01/report-50.html');
const marker='('+page.toString()+')(';
assert(report.includes(marker));
const evidence=JSON.parse(report.split(marker).at(-1).split(',document);</script>')[0]);
assert.equal(html(evidence),report);
assert.equal(evidence.distinct,50);
const css=report.split('<style>')[1].split('</style>')[0].replaceAll('body{',':host{');
const area=report.split('<main>')[1].split('</main>')[0];
const data={...evidence, ...JSON.parse(fs.readFileSync(0,'utf8')), audited:read('study/confirmed.csv'),
            concentration:JSON.parse(read('study/concentration.json')).outcomes,
            csv:read('study/results.csv'),yearly:read('study/annual.csv'),holdings:read('study/holdings.csv')};
const quote=value=>JSON.stringify(value).replaceAll('<','\\u003c');
const embedded=page.toString().replace('const references={',"const references={original:'Original blend',");
assert.notEqual(embedded,page.toString());
const script='window.renderCampaign = function(container){\n'+embedded+'\n'+
   'const payload='+quote(data)+', baseCSS='+quote(css)+', body='+quote(area)+';\n'+
   read('study/view.js')+'\n};\n';
assert(!script.includes('</script>'));
fs.writeFileSync(root+'web/campaign.js',script);
console.log('Campaign dashboard built',script.length,'bytes');

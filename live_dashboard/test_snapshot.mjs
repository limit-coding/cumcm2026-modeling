import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const html=fs.readFileSync(new URL('./comparison.html',import.meta.url),'utf8');
const nodes=new Map();
const defaults={count:'all',metric:'mean',singleMode:'all',singleLimit:'10',rawStrategy:'all',rawUnit:'mean',spreadCount:'10',spreadSort:'sd',spreadStrategy:'all'};
const canvas=new Proxy({}, {get:()=>()=>{}});
function element(id){
  if(!nodes.has(id))nodes.set(id,{value:defaults[id]||'',textContent:'',innerHTML:'',hidden:false,
    selectedOptions:[{textContent:'总体平均耗时'}],clientWidth:800,
    addEventListener(){},querySelector(){return {};},getContext(){return canvas;}});
  return nodes.get(id);
}
const context=vm.createContext({console,Intl,Date,
  document:{getElementById:element,querySelectorAll:()=>[]},
  window:{devicePixelRatio:1,addEventListener(){}},
  fetch(){throw Error('Offline snapshot attempted a network request');},
  setInterval(){throw Error('Offline snapshot scheduled network refresh');}});
for(const match of html.matchAll(/<script>([\s\S]*?)<\/script>/g))vm.runInContext(match[1],context);
// refresh() is async; surface any rejected initial render before assertions.
await new Promise(resolve=>setImmediate(resolve));
assert.equal(element('connection').textContent,'离线成绩快照');
assert.equal(element('refresh').disabled,true);
assert.ok(element('subtitle').textContent.includes(`运行 ${context.DASHBOARD_SNAPSHOT.status.active_labels.length} 项`));
assert.equal(vm.runInContext('programMean([{passed:true,program_seconds:2},{passed:true,program_seconds:4},{passed:true,program_seconds:null},{passed:false,program_seconds:100}])',context),3);
assert.equal(vm.runInContext('programMean([{passed:true,wall:18,total_seconds:3000}])',context),null);
assert.ok(element('rawValues').innerHTML.includes('执行 '));
assert.ok(element('singleBoards').innerHTML.includes('执行 '));
assert.ok(element('ranking').innerHTML.includes('局有计时'));
const spread=JSON.parse(vm.runInContext(`JSON.stringify(spreadGroups([
  ...[100,120,140].map(mean=>({name:'A',count:10,passed:true,mean})),
  {name:'A',count:10,passed:false,mean:1000},
  {name:'A',count:10,passed:true,mean:null},
  {name:'A',count:11,passed:true,mean:50},
  {name:'B',count:10,passed:true,mean:80}
]))`,context));
const measured=spread.find(g=>g.name==='A'&&g.count===10);
assert.deepEqual([measured.n,measured.mean,measured.variance,measured.sd,measured.min,measured.max,measured.range],[3,120,400,20,100,140,40]);
assert.equal(spread.find(g=>g.count===11).variance,null);
assert.equal(spread.find(g=>g.name==='B').range,null);
assert.ok(element('spreadChart').innerHTML.includes('<polyline'));
assert.ok(element('spreadChart').innerHTML.includes('不是同一随机场景'));
assert.ok(element('spreadRows').innerHTML.includes('observed-range'));
const chartSeries=JSON.parse(vm.runInContext(`JSON.stringify(scoreSeries([
  {name:'A',index:9,passed:true,mean:280},
  {name:'A',index:2,passed:true,mean:220},
  {name:'A',index:5,passed:true,mean:250},
  {name:'A',index:6,passed:false,mean:999},
  {name:'A',index:7,passed:true,mean:null},
  {name:'B',index:3,passed:true,mean:200}
]))`,context));
assert.deepEqual(chartSeries[0].runs.map(r=>r.mean),[220,250,280]);
assert.equal(chartSeries[1].runs.length,1);
assert.match(vm.runInContext('scoreChart([])',context),/暂无有效成绩/);
const singleton=vm.runInContext("scoreChart([{name:'<A>',color:'#19725e',runs:[{index:1,mean:0}]}])",context);
assert.ok(!/NaN|Infinity/.test(singleton));
assert.ok(singleton.includes('&lt;A&gt;'));
assert.equal((singleton.match(/<circle /g)||[]).length,1);
const sampleRange=JSON.parse(vm.runInContext("JSON.stringify(spreadGroups([220,250,280].map(mean=>({name:'value',count:10,passed:true,mean})))[0])",context));
assert.deepEqual([sampleRange.min,sampleRange.max,sampleRange.range,sampleRange.sd,sampleRange.variance],[220,280,60,30,900]);
// Independent quantity selection filters both chart and table, without mixing counts.
element('spreadCount').value='11';
vm.runInContext('spreadBoard()',context);
assert.match(element('spreadNote').textContent,/11 个干扰源/);
assert.ok(!element('spreadRows').innerHTML.includes('10 个'));
element('spreadCount').value='10';
vm.runInContext('spreadBoard()',context);
const chartName=vm.runInContext("scoreSeries(data.runs.filter(r=>r.question===question&&r.count===10))[0].name",context);
element('spreadStrategy').value=chartName;
vm.runInContext('spreadBoard()',context);
assert.equal((element('spreadChart').innerHTML.match(/<polyline /g)||[]).length,1);
const ordered=JSON.parse(vm.runInContext("JSON.stringify(spreadGroups(data.runs.filter(r=>r.question===question&&r.count===10)).sort((a,b)=>(a.sd??Infinity)-(b.sd??Infinity)||a.name.localeCompare(b.name)).map(g=>esc(short(g.name))))",context));
let previousOffset=-1;
for(const name of ordered){const offset=element('spreadRows').innerHTML.indexOf(`>${name}</td>`);assert.ok(offset>previousOffset);previousOffset=offset;}
assert.ok(element('ranking').innerHTML.includes('learned'));
assert.ok(element('rawValues').innerHTML.includes('raw-chip'));
vm.runInContext("question=4;render()",context);
assert.ok(element('ranking').innerHTML.includes('rl6'));
assert.match(element('rawNote').textContent,/离线成绩快照/);
element('count').value='10';
vm.runInContext('render()',context);
assert.match(element('boardTitle').textContent,/10 个目标/);
assert.ok(element('spreadRows').innerHTML.includes('10 个'));
assert.ok(!element('spreadRows').innerHTML.includes('11 个'));
console.log('Offline HTML renders Q3/Q4, filters counts, and never fetches or polls.');

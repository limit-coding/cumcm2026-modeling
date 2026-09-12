import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const html=fs.readFileSync(new URL('./comparison.html',import.meta.url),'utf8');
const nodes=new Map();
const defaults={count:'all',metric:'mean',singleMode:'all',singleLimit:'10',rawStrategy:'all',rawUnit:'mean'};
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
assert.match(element('subtitle').textContent,/运行 4 项/);
assert.ok(element('ranking').innerHTML.includes('learned'));
assert.ok(element('rawValues').innerHTML.includes('raw-chip'));
vm.runInContext("question=4;render()",context);
assert.ok(element('ranking').innerHTML.includes('rl6'));
assert.match(element('rawNote').textContent,/离线成绩快照/);
element('count').value='10';
vm.runInContext('render()',context);
assert.match(element('boardTitle').textContent,/10 个目标/);
console.log('Offline HTML renders Q3/Q4, filters counts, and never fetches or polls.');

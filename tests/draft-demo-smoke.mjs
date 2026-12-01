import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
const html=fs.readFileSync(new URL('../draft-review.html',import.meta.url),'utf8');
const elements={};
for(const [,id] of html.matchAll(/ id="([^"]+)"/g)) {
  elements[id]={value:'open',children:[],events:{},append(el){this.children.push(el);},addEventListener(k,fn){this.events[k]=fn;}};
}
vm.runInNewContext(html.match(/<script>([\s\S]+?)<\/script>/)[1],{document:{
  getElementById:id=>elements[id], createElement:()=>({dataset:{}})}});
assert.equal(elements.current.children.length,5);assert.equal(elements.draft.children.length,4);
for(const [value,label] of [['open','等待用户决定'],['first_column','可以进入代码复核'],['all_columns','草稿需要改写']]){
  elements.decision.value=value;elements.decision.events.change();assert.equal(elements.status.textContent,label);
}
console.log('Verified three simulated replies and both recorded output sequences.');

// Exercise the actual inline program and its controls with an in-memory DOM fixture.
import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
const html=fs.readFileSync(new URL('../offline-handoff.html',import.meta.url),'utf8');
const elements=Object.create(null);
for(const [,id] of html.matchAll(/ id="([^"]+)"/g)){
  elements[id]={textContent:'',value:'',validity:{valid:true},on:{},addEventListener(name,fn){this.on[name]=fn;}};
}
elements.people.valueAsNumber=2;elements.fare.valueAsNumber=400;
const context=vm.createContext({document:{getElementById:id=>elements[id]}});
vm.runInContext(html.match(/<script>([\s\S]+?)<\/script>/)[1],context);
assert.equal(elements.heading.textContent,'需要澄清');
elements.people.valueAsNumber=1;elements.people.on.input();
assert.equal(elements.heading.textContent,'两种解释对当前输入达成一致');
elements.people.valueAsNumber=2;elements.people.on.input();
elements.choice.value='per_person';elements.choice.selectedOptions=[{text:'每位乘客最多 600 元'}];elements.choice.on.change();
assert.equal(elements.heading.textContent,'已采用你选择的规则');
assert.match(elements.detail.textContent,/预算内/);
elements.choice.value='per_order';elements.choice.selectedOptions=[{text:'整单最多 600 元'}];elements.choice.on.change();
assert.match(elements.detail.textContent,/超过预算/);
elements.fare.validity.valid=false;elements.fare.on.input();
assert.equal(elements.heading.textContent,'输入待补全');
console.log('Passed interactive states: ask, agree, both explicit choices, invalid input.');

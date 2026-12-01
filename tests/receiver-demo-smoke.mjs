// Exercise the released page and its real archive without third-party packages.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

class Element {
  constructor(tag) { this.tag = tag; this.children = []; this.listeners = {}; this.dataset = {}; this.value = ''; }
  append(...items) { for (const item of items) {item.parent=this; this.children.push(item);} }
  replaceChildren(...items) { this.children=[]; this.append(...items); }
  replaceWith(item) { const i=this.parent.children.indexOf(this); item.parent=this.parent; this.parent.children[i]=item; }
  setAttribute(key,value) { this[key]=value; }
  addEventListener(event,handler) { this.listeners[event]=handler; }
  dispatch(event) { this.listeners[event]?.(); }
  focus() { this.focused=true; }
  querySelectorAll(tag) {
    return this.children.flatMap(child => [...(child.tag===tag?[child]:[]), ...child.querySelectorAll(tag)]);
  }
}

const html=fs.readFileSync(new URL('../receiver-lab.html',import.meta.url),'utf8');
const archive=html.match(/<script type="application\/json" id="archive">([\s\S]*?)<\/script>/)[1];
const data=JSON.parse(archive);
const nodes=new Map([...html.matchAll(/ id="([\w-]+)"/g)].map(([,id])=>[id,new Element('div')]));
const get=id=>nodes.get(id);
get('archive').textContent=archive;
const document={getElementById:get,createElement:tag=>new Element(tag),documentElement:{}};
vm.runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],{document,navigator:{language:'en-US'}});
const card=i=>get('cards').children[i];
assert.equal(get('case').children.length,18);
assert.equal(data.count,252);
assert.equal(get('cards').children.length,2);
assert.equal(card(0).querySelectorAll('pre')[0].textContent,data.cases['batch-0'].replies.qwen.prose.text);
const change=(select,value)=>{select.value=value;select.dispatch('change');};
change(get('case'),'cache-2');
assert.equal(get('notice').hidden,false);
change(card(0).querySelectorAll('select')[1],'infix');
change(card(0).querySelectorAll('select')[0],'smollm2');
assert.equal(card(0).querySelectorAll('pre')[0].textContent,data.cases['cache-2'].replies.smollm2.infix.text);
assert.equal(card(0).querySelectorAll('pre')[1].textContent,data.cases['cache-2'].prompts.infix);
assert.deepEqual(JSON.parse(get('ref').textContent),data.cases['cache-2'].expected);
assert.equal(card(0).querySelectorAll('select')[0].focused,true);
get('lang').dispatch('click');
assert.equal(document.documentElement.lang,'zh');
assert.equal(card(0).querySelectorAll('select')[1].value,'infix');
change(get('case'),'stagger-5');
assert.equal(get('notice').hidden,true);
change(card(1).querySelectorAll('select')[1],'prose-schema');
assert.equal(card(1).querySelectorAll('pre')[0].textContent,data.cases['stagger-5'].replies.smollm2['prose-schema'].text);
assert.deepEqual(JSON.parse(card(1).querySelectorAll('pre')[2].textContent),data.response_format);
console.log('Verified the 252-response archive, paired selectors, language switch and decoding constraint.');

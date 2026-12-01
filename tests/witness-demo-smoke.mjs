// Run the exact released HTML script with a small DOM and capture its JSON download.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

class Element {
  children = [];
  listeners = new Map();
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children = nodes; }
  addEventListener(name, handler) { this.listeners.set(name, handler); }
  click() { this.listeners.get('click')?.(); }
  remove() {}
}

const html = fs.readFileSync(new URL('../witness-lab.html', import.meta.url), 'utf8');
const elements = new Map([...html.matchAll(/ id="([^"]+)"/g)].map(([, id]) => [id, new Element()]));
const get = id => elements.get(id);
const document = {body: new Element(), documentElement: {}, getElementById: get, createElement: () => new Element()};
let blob;
const context = {document, navigator: {language: 'en-US'}, Blob,
  URL: {createObjectURL(value) {blob = value; return 'blob:test';}, revokeObjectURL() {}}, setTimeout() {}};
vm.runInNewContext(html.match(/<script>([\s\S]+?)<\/script>/)[1], context);
assert.equal(get('score').textContent, '3 of 3 candidate pairs distinguished');
assert.equal(get('body').children.length, 2);
get('save').click();
const reference = JSON.parse(fs.readFileSync(new URL('../examples/cache.scenarios.json', import.meta.url)));
assert.deepEqual(JSON.parse(await blob.text()), reference.slice(1, 3));

function uncheck(index) {
  const box = get('cases').children[index].children[0];
  box.checked = false;
  box.listeners.get('change')();
}
uncheck(2);
assert.equal(get('score').textContent, '2 of 3 candidate pairs distinguished');
assert.match(get('remaining').textContent, /Fixed < \/ Sliding </);
get('lang').click();
assert.equal(get('score').textContent, '已区分 2 / 3 对候选规则');
assert.equal(get('cases').children[2].children[0].checked, false);
uncheck(1);
assert.equal(get('score').textContent, '已区分 0 / 3 对候选规则');
assert.equal(get('save').disabled, true);
uncheck(0); uncheck(3);
assert.equal(get('score').textContent, '请至少勾选一条观测。');
assert.equal(get('matrix').hidden, true);
console.log('Verified witness selection, unresolved groups, language switching and exported replay inputs.');

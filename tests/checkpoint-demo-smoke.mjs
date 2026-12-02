// The offline replay uses native radio controls and details, including without JavaScript.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const html = readFileSync(new URL('../checkpoint.html', import.meta.url), 'utf8');
assert.doesNotMatch(html, /<script\b|<link\b|<(?:img|iframe)\b/i);
for (const [id, panel, expected] of [
  ['original', 'before', {status: 'ready', exit_code: 0, changed_files: []}],
  ['edited', 'after', {status: 'review_evidence', exit_code: 2, changed_files: ['settings.toml']}],
]) {
  const input = html.match(new RegExp(`<input [^>]*id="${id}"[^>]*>`))[0];
  assert.match(input, /type="radio" name="version"/);
  assert.equal(input.includes(' checked'), id === 'original');
  assert.ok(html.includes(`<label for="${id}">`));
  assert.ok(html.includes(`#${id}:checked~.reports .${panel}`));
  const body = html.match(new RegExp(`<section class="result ${panel}"[^>]*>([\\s\\S]*?)</section>`))[1];
  assert.ok(body.includes(`<h2>${expected.status}</h2>`));
  const json = body.match(/<details>[\s\S]*?<pre[^>]*>([\s\S]*?)<\/pre>[\s\S]*?<\/details>/)[1];
  assert.deepEqual(JSON.parse(json), expected);
}
console.log('Verified both native result selectors and both recorded checkpoint excerpts.');

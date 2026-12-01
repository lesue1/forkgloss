// Pure ES module. observedFiles maps repository paths to SHA-256 digests.
const MAX = 2147483647;
const object = v => v !== null && typeof v === 'object' && !Array.isArray(v);
function insist(ok, message) { if (!ok) throw new Error(message); }
function fields(v, names) {
  const keys = names.split(' ');
  insist(object(v) && Object.keys(v).length === keys.length && keys.every(k => Object.hasOwn(v,k)), 'invalid object fields');
}
// Keep this explicit wire profile in sync with the Python SDK.
const NONBLANK = /[^\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]/u;
const SURROGATE = /[\ud800-\udfff]/u;
export function validateText(value) {
  insist(typeof value === 'string' && NONBLANK.test(value), 'expected nonblank text');
  insist(!SURROGATE.test(value), 'expected Unicode scalar text');
}
function named(v) { insist(typeof v === 'string' && v.length >= 1 && v.length <= 40 && /^[a-z]/u.test(v) && !/[^a-z0-9_]/u.test(v), 'invalid identifier'); }
function nat(v) { insist(Number.isInteger(v) && v >= 0 && v <= MAX, 'value outside unsigned 31-bit integer range'); return v; }

function expression(node, types, values = null, depth = 0, version = 'handoff/0.1') {
  insist(depth <= 24 && Array.isArray(node) && node.length >= 2 && node.length <= 3, 'invalid expression');
  const [op,a,b] = node;
  if (op === 'lit' && node.length === 2) return ['nat',nat(a)];
  if (['var','sum','count'].includes(op) && node.length === 2) {
    named(a);
    insist(Object.hasOwn(types,a) && (op === 'var' ? ['nat','pos'] : ['nats','nats1']).includes(types[a]), 'field has wrong or missing type');
    if (values === null) return ['nat',0];
    const value = values[a];
    if (op === 'sum') return ['nat',value.reduce((acc,n) => nat(acc+n), 0)];
    if (op === 'count') return ['nat',nat(value.length)];
    return ['nat',nat(value)];
  }
  const binary = ['add','mul','le'].includes(op) || (op === 'lt' && version === 'handoff/0.2');
  insist(binary && node.length === 3, 'invalid operation');
  const [lt,left] = expression(a,types,values,depth+1,version);
  const [rt,right] = expression(b,types,values,depth+1,version);
  insist(lt === 'nat' && rt === 'nat', 'numeric operands required');
  if (op === 'le') return ['bool',left <= right];
  if (op === 'lt') return ['bool',left < right];
  if (values === null) return ['nat',0];
  return ['nat',nat(op === 'add' ? left + right : left * right)];
}

export function validate(pack) {
  fields(pack,'version goal quote inputs candidates question selection files');
  insist(['handoff/0.1','handoff/0.2'].includes(pack.version),'unsupported version');
  [pack.goal,pack.quote,pack.question].forEach(validateText);
  const types = pack.inputs;
  insist(object(types) && Object.keys(types).length > 0 && Object.keys(types).length <= 32,'invalid input schema');
  for (const [name,type] of Object.entries(types)) {
    named(name); insist(['nat','pos','nats','nats1'].includes(type),'unknown input type');
  }
  const ids = new Set();
  insist(Array.isArray(pack.candidates) && pack.candidates.length > 0 && pack.candidates.length <= 16,'invalid candidate list');
  for (const item of pack.candidates) {
    fields(item,'id label expr'); named(item.id); validateText(item.label);
    insist(!ids.has(item.id),'repeated candidate'); ids.add(item.id);
    insist(expression(item.expr,types,null,0,pack.version)[0] === 'bool','predicate required');
  }
  if (pack.selection === null) insist(ids.size >= 2,'open decision needs alternatives');
  else {
    fields(pack.selection,'id statement'); named(pack.selection.id);
    insist(ids.has(pack.selection.id),'unknown selected candidate'); validateText(pack.selection.statement);
  }
  insist(object(pack.files) && Object.keys(pack.files).length <= 32,'invalid file manifest');
  for (const [name,digest] of Object.entries(pack.files)) {
    insist(name.split('/').every(p => p.length > 0 && !/[^A-Za-z0-9_.-]/u.test(p) && p !== '.' && p !== '..'),'invalid relative path');
    insist(typeof digest === 'string' && digest.length === 64 && !/[^a-f0-9]/u.test(digest),'invalid sha256');
  }
  return pack;
}

function staleFiles(pack, observedFiles) {
  insist(object(observedFiles),'expected repository digest map');
  return Object.keys(pack.files).filter(k => !Object.hasOwn(observedFiles,k) || observedFiles[k] !== pack.files[k]).sort();
}

export function evaluate(pack,inputs,observedFiles = {}) {
  validate(pack);
  const stale = staleFiles(pack, observedFiles);
  if (stale.length) return {status:'review_evidence',files:stale};
  return evaluateInputs(pack, inputs);
}

function evaluateInputs(pack, inputs) {
  insist(object(inputs) && Object.keys(inputs).every(k => Object.hasOwn(pack.inputs,k)),'unknown input field');
  for (const [name,value] of Object.entries(inputs)) {
    if (['nat','pos'].includes(pack.inputs[name])) {
      nat(value); insist(pack.inputs[name] !== 'pos' || value > 0,'expected positive integer');
    }
    else { insist(Array.isArray(value),'expected integer array'); insist(pack.inputs[name] !== 'nats1' || value.length > 0,'expected nonempty array'); for (const n of value) nat(n); }
  }
  const missing=Object.keys(pack.inputs).filter(k => !Object.hasOwn(inputs,k)).sort();
  if (missing.length) return {status:'need_input',fields:missing};
  const outcomes=Object.create(null);
  for (const item of pack.candidates) {
    if (pack.selection === null || item.id === pack.selection.id)
      outcomes[item.id]=expression(item.expr,pack.inputs,inputs,0,pack.version)[1];
  }
  const verdicts=new Set(Object.values(outcomes));
  if (verdicts.size===1) return {status:pack.selection===null?'agree':'selected',value:[...verdicts][0],outcomes};
  return {status:'ask',question:pack.question,outcomes};
}

export function distinguish(pack, scenarios, observedFiles = {}) {
  validate(pack);
  insist(pack.selection === null, 'distinguish requires an open decision');
  insist(Array.isArray(scenarios) && scenarios.length >= 1 && scenarios.length <= 4096, 'expected 1–4096 scenarios');
  const stale = staleFiles(pack, observedFiles);
  if (stale.length) return {status: 'review_evidence', files: stale};
  const predictions = [];
  for (const [index, inputs] of scenarios.entries()) {
    const result = evaluateInputs(pack, inputs);
    if (result.status === 'need_input') return {index, ...result};
    predictions.push(result.outcomes);
  }
  const ids = pack.candidates.map(candidate => candidate.id);
  const total = ids.length * (ids.length - 1) / 2;
  let groups = [ids];
  let separated = 0;
  const witnesses = [];
  while (separated < total) {
    let bestGain = 0;
    let bestIndex = -1;
    for (const [index, outcomes] of predictions.entries()) {
      let gain = 0;
      for (const group of groups) {
        const positives = group.reduce((count, id) => count + Number(outcomes[id]), 0);
        gain += positives * (group.length - positives);
      }
      if (gain > bestGain) {
        bestGain = gain;
        bestIndex = index;
      }
    }
    if (bestIndex === -1) break;
    const outcomes = predictions[bestIndex];
    witnesses.push({index: bestIndex, inputs: scenarios[bestIndex], outcomes});
    separated += bestGain;
    const refined = [];
    for (const group of groups) {
      for (const value of [false, true]) {
        const part = group.filter(id => outcomes[id] === value);
        if (part.length > 1) refined.push(part);
      }
    }
    groups = refined;
  }
  groups.sort((a, b) => ids.indexOf(a[0]) - ids.indexOf(b[0]));
  return {status: 'sample_coverage', checked: scenarios.length, total_pairs: total,
    separated_pairs: separated, witnesses, unresolved_groups: groups};
}

export function select(pack,id,statement) {
  validate(pack);
  insist(pack.selection===null,'decision already selected');
  return validate({...pack,selection:{id,statement}});
}

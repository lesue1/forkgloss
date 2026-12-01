// Pure ES module. observedFiles maps repository paths to SHA-256 digests.
const MAX = 2147483647;
const object = v => v !== null && typeof v === 'object' && !Array.isArray(v);
function insist(ok, message) { if (!ok) throw new Error(message); }
function fields(v, names) {
  const keys = names.split(' ');
  insist(object(v) && Object.keys(v).length === keys.length && keys.every(k => Object.hasOwn(v,k)), 'invalid object fields');
}
function nonblank(v) { insist(typeof v === 'string' && v.trim().length > 0, 'expected nonblank text'); }
function named(v) { insist(typeof v === 'string' && v.length >= 1 && v.length <= 40 && /^[a-z]/u.test(v) && !/[^a-z0-9_]/u.test(v), 'invalid identifier'); }
function nat(v) { insist(Number.isInteger(v) && v >= 0 && v <= MAX, 'value outside unsigned 31-bit integer range'); return v; }

function expression(node, types, values = null, depth = 0) {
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
  insist(['add','mul','le'].includes(op) && node.length === 3, 'invalid operation');
  const [lt,left] = expression(a,types,values,depth+1);
  const [rt,right] = expression(b,types,values,depth+1);
  insist(lt === 'nat' && rt === 'nat', 'numeric operands required');
  if (op === 'le') return ['bool',left <= right];
  if (values === null) return ['nat',0];
  return ['nat',nat(op === 'add' ? left + right : left * right)];
}

export function validate(pack) {
  fields(pack,'version goal quote inputs candidates question selection files');
  insist(pack.version === 'handoff/0.1','unsupported version');
  [pack.goal,pack.quote,pack.question].forEach(nonblank);
  const types = pack.inputs;
  insist(object(types) && Object.keys(types).length > 0 && Object.keys(types).length <= 32,'invalid input schema');
  for (const [name,type] of Object.entries(types)) {
    named(name); insist(['nat','pos','nats','nats1'].includes(type),'unknown input type');
  }
  const ids = new Set();
  insist(Array.isArray(pack.candidates) && pack.candidates.length > 0 && pack.candidates.length <= 16,'invalid candidate list');
  for (const item of pack.candidates) {
    fields(item,'id label expr'); named(item.id); nonblank(item.label);
    insist(!ids.has(item.id),'repeated candidate'); ids.add(item.id);
    insist(expression(item.expr,types)[0] === 'bool','predicate required');
  }
  if (pack.selection === null) insist(ids.size >= 2,'open decision needs alternatives');
  else {
    fields(pack.selection,'id statement'); named(pack.selection.id);
    insist(ids.has(pack.selection.id),'unknown selected candidate'); nonblank(pack.selection.statement);
  }
  insist(object(pack.files) && Object.keys(pack.files).length <= 32,'invalid file manifest');
  for (const [name,digest] of Object.entries(pack.files)) {
    insist(name.split('/').every(p => p.length > 0 && !/[^A-Za-z0-9_.-]/u.test(p) && p !== '.' && p !== '..'),'invalid relative path');
    insist(typeof digest === 'string' && digest.length === 64 && !/[^a-f0-9]/u.test(digest),'invalid sha256');
  }
  return pack;
}

export function evaluate(pack,inputs,observedFiles = {}) {
  validate(pack);
  insist(object(observedFiles),'expected repository digest map');
  const stale = Object.keys(pack.files).filter(k => !Object.hasOwn(observedFiles,k) || observedFiles[k] !== pack.files[k]).sort();
  if (stale.length) return {status:'review_evidence',files:stale};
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
      outcomes[item.id]=expression(item.expr,pack.inputs,inputs)[1];
  }
  const verdicts=new Set(Object.values(outcomes));
  if (verdicts.size===1) return {status:pack.selection===null?'agree':'selected',value:[...verdicts][0],outcomes};
  return {status:'ask',question:pack.question,outcomes};
}

export function select(pack,id,statement) {
  validate(pack);
  insist(pack.selection===null,'decision already selected');
  return validate({...pack,selection:{id,statement}});
}

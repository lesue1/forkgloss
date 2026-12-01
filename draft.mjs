// Node SDK for receiving a local-draft/0.1 envelope written by the Python writer.
import {createHash} from 'node:crypto';
import {isDeepStrictEqual} from 'node:util';
import {validate} from './handoff.mjs';
import {evaluateRepository} from './repo.mjs';

function requireValue(ok, message) {
  if (!ok) throw new Error(message);
}
function exactKeys(record, keys) {
  requireValue(record && typeof record==='object' && !Array.isArray(record)
    && Object.keys(record).length===keys.length && keys.every(key=>Object.hasOwn(record,key)),
    'invalid object fields');
}
function nonblank(value) {
  requireValue(typeof value==='string' && value.trim().length>0,'expected nonblank text');
}

export function reviewDraft(draft, repo, decision=null) {
  exactKeys(draft,['version','handoff','assumption','witness','patch']);
  requireValue(draft.version==='local-draft/0.1','unsupported draft version');
  const pack=validate(draft.handoff);
  requireValue(pack.selection===null,'expected the original open decision');
  exactKeys(draft.assumption,['id','reason']);
  nonblank(draft.assumption.reason);
  const assumed=draft.assumption.id;
  requireValue(pack.candidates.some(c=>c.id===assumed),'unknown assumed candidate');
  exactKeys(draft.patch,['sha256','text']);
  nonblank(draft.patch.text);
  requireValue(createHash('sha256').update(draft.patch.text,'utf8').digest('hex')===draft.patch.sha256,'patch checksum mismatch');
  exactKeys(draft.witness,['input','outcomes']);
  const result=evaluateRepository(pack,draft.witness.input,repo);
  if(result.status==='review_evidence') return result;
  requireValue(result.status==='ask','saved example does not distinguish the candidates');
  requireValue(isDeepStrictEqual({...result.outcomes},draft.witness.outcomes),'saved witness predictions differ from replay');
  const pending={status:'awaiting_user',assumed,question:pack.question};
  if(decision===null) return pending;
  validate(decision);
  requireValue(isDeepStrictEqual({...decision,selection:null},pack),'decision belongs to a different handoff');
  if(decision.selection===null) return pending;
  const chosen=decision.selection.id;
  return {status:chosen===assumed?'ready_for_review':'revise_draft',assumed,chosen,
    witness_expected:result.outcomes[chosen],statement:decision.selection.statement};
}

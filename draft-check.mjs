import {readFileSync} from 'node:fs';
import {reviewDraft} from './draft.mjs';
const [draft,repo,decision,...rest]=process.argv.slice(2);
const read=file=>JSON.parse(readFileSync(file,'utf8').replace(/^\uFEFF/u,''));
if(!draft||!repo||rest.length) {
  console.error('Usage: node draft-check.mjs DRAFT REPO [DECISION]');process.exit(1);
}
try {
  const result=reviewDraft(read(draft),repo,decision?read(decision):null);
  console.log(JSON.stringify(result,null,2));
  process.exitCode=result.status==='ready_for_review'?0:2;
} catch(error){console.error(error.message);process.exitCode=1;}

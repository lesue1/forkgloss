import {readFileSync} from 'node:fs';
import {evaluateRepository} from './repo.mjs';
const [pack,inputs,repo,...extra]=process.argv.slice(2);
if (!pack || !inputs || !repo || extra.length) {
  console.error('Usage: node cli.mjs PACK.json INPUT.json REPO_DIR'); process.exit(2);
}
const read=name => JSON.parse(readFileSync(name,'utf8').replace(/^\uFEFF/u,''));
try {console.log(JSON.stringify(evaluateRepository(read(pack),read(inputs),repo),null,2));}
catch(err){console.error(err.message);process.exitCode=1;}

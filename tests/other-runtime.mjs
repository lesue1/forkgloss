import fs from 'node:fs';
import {evaluateRepository} from '../repo.mjs';
const rows=JSON.parse(fs.readFileSync(0,'utf8'));
const results=rows.map(({pack,input,repo})=>{
  try {return evaluateRepository(pack,input,repo);}
  catch {return {status:'invalid'};}
});
process.stdout.write(JSON.stringify(results));

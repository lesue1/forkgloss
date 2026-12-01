import fs from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {validate, evaluate} from './handoff.mjs';

export function evaluateRepository(pack, inputs, repo) {
  validate(pack);
  const root=fs.realpathSync(repo);
  if (!fs.statSync(root).isDirectory()) throw new Error('repository must be a directory');
  const digests=Object.create(null);
  for (const name of Object.keys(pack.files)) {
    try {
      const file=fs.realpathSync(path.join(root, ...name.split('/')));
      const relative=path.relative(root,file);
      if(relative==='..'||relative.startsWith('..'+path.sep)||path.isAbsolute(relative)||!fs.statSync(file).isFile()) continue;
      digests[name]=createHash('sha256').update(fs.readFileSync(file)).digest('hex');
    } catch (err) {
      if (!(err instanceof Error) || !err.code) throw err;
    }
  }
  return evaluate(pack, inputs, digests);
}

#!/usr/bin/env node
import {readFileSync} from 'node:fs';
import {evaluateRepository, distinguishRepository} from './repo.mjs';
const args = process.argv.slice(2);
const batch = args.length === 4 && args[0] === 'distinguish';
const [pack,inputs,repo,...extra] = batch ? args.slice(1) : args;
if (!pack || !inputs || !repo || extra.length) {
  console.error('Usage: node cli.mjs PACK.json INPUT.json REPO_DIR\n       node cli.mjs distinguish PACK.json SCENARIOS.json REPO_DIR'); process.exit(2);
}
const read=name => JSON.parse(readFileSync(name,'utf8').replace(/^\uFEFF/u,''));
const run = batch ? distinguishRepository : evaluateRepository;
try {console.log(JSON.stringify(run(read(pack),read(inputs),repo),null,2));}
catch(err){console.error(err.message);process.exitCode=1;}

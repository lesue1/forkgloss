// Regenerate the benchmark's TOON segments with an isolated upstream SDK install.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { resolve } from 'node:path'
import { pathToFileURL } from 'node:url'

const root = resolve(process.argv[2])
const pkg = JSON.parse(readFileSync(resolve(root, 'node_modules/@toon-format/toon/package.json'), 'utf8'))
assert.equal(pkg.name, '@toon-format/toon')
assert.equal(pkg.version, '4.4.0')
const requireFromInstall = createRequire(resolve(root, 'package.json'))
const { encode, decode } = await import(pathToFileURL(requireFromInstall.resolve(pkg.name)))
const values = JSON.parse(readFileSync(0, 'utf8'))
const encoded = {}
for (const [digest, value] of Object.entries(values)) {
  const text = encode(value)
  assert.deepEqual(JSON.parse(JSON.stringify(decode(text))), value, digest)
  encoded[digest] = text
}
console.log(JSON.stringify(encoded))

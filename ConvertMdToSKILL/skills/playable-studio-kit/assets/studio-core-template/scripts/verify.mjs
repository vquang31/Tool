import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';

const run = (args) => { const out = spawnSync(process.execPath, args, { cwd: process.cwd(), stdio: 'inherit' }); if (out.status) process.exit(out.status || 1); };
const hashTree = (dir) => { const hash = createHash('sha256'); const walk = (root) => fs.readdirSync(root, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name)).forEach((entry) => { const full = path.join(root, entry.name), rel = path.relative(dir, full).replaceAll('\\', '/'); if (entry.isDirectory()) walk(full); else hash.update(rel).update(fs.readFileSync(full)); }); walk(dir); return hash.digest('hex'); };
run(['--test', 'tests/contracts.test.mjs']);
for (let i = 0; i < 2; i++) { const out = spawnSync('npm', ['run', 'build'], { cwd: process.cwd(), stdio: 'inherit', shell: process.platform === 'win32' }); if (out.error) throw out.error; if (out.status !== 0) process.exit(out.status || 1); const hash = hashTree('dist'); if (i === 0) globalThis.first = hash; else if (hash !== globalThis.first) throw new Error(`non-deterministic build: ${globalThis.first} != ${hash}`); }
console.log(`VERIFY PASS: contracts and deterministic build ${globalThis.first}`);

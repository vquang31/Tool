#!/usr/bin/env node
// Kit purity gate (G2/G5): game-agnostic directories must not mention the game or import from game/ directories.
// usage: node check-kit-purity.mjs --dirs src/kit,src/studio --token SandBus --token __SANDBUS__ [--forbid-import src/sandbus] [--json]
import fs from 'node:fs';
import path from 'node:path';

const args = process.argv.slice(2);
const multi = (flag) => args.flatMap((a, i) => (a === flag ? [args[i + 1]] : []));
const dirs = multi('--dirs').flatMap((d) => d.split(','));
const tokens = multi('--token');
const forbid = multi('--forbid-import').map((p) => path.resolve(p));
if (!dirs.length || !tokens.length) { console.error('need --dirs and at least one --token'); process.exit(2); }
const hasToken = (l) => tokens.some((t) => l.includes(t));
const hits = [];
const walk = (d) => {
  if (!fs.existsSync(d)) return;
  for (const e of fs.readdirSync(d, { withFileTypes: true })) {
    const p = path.join(d, e.name);
    if (e.isDirectory()) { if (!/^(node_modules|dist)$/.test(e.name)) walk(p); continue; }
    if (!/\.(m?js|css|html)$/.test(e.name) || e.name === 'generated-data.js') continue;
    const lines = fs.readFileSync(p, 'utf8').split(/\r?\n/);
    lines.forEach((l, i) => {
      if (hasToken(l)) hits.push({ file: p.split(path.sep).join('/'), line: i + 1, kind: 'token', text: l.trim().slice(0, 120) });
      const m = /(?:from|import)\s*\(?\s*['"](\.[^'"]+)['"]/.exec(l);
      if (m) {
        const target = path.resolve(path.dirname(p), m[1]);
        if (forbid.some((f) => target === f || target.startsWith(f + path.sep))) hits.push({ file: p.split(path.sep).join('/'), line: i + 1, kind: 'import', text: l.trim().slice(0, 120) });
      }
    });
  }
};
dirs.forEach(walk);
if (args.includes('--json')) console.log(JSON.stringify(hits, null, 2));
else {
  for (const h of hits) console.log(`${h.kind.padEnd(6)} ${h.file}:${h.line}  ${h.text}`);
  console.log(hits.length ? `PURITY FAIL (${hits.length})` : 'PURITY PASS');
}
process.exit(hits.length ? 1 : 0);

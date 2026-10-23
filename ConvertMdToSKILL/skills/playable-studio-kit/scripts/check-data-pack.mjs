#!/usr/bin/env node
// Stage-0 gate (G0) of the playable-studio-kit skill: validates a game data pack (`data/`) WITHOUT any game or studio code.
// usage: node check-data-pack.mjs <dataDir> [--strict] [--json]
// exit 0 = pack is self-contained and consistent; 1 = errors (strict: warnings count as errors).
import fs from 'node:fs';
import path from 'node:path';

const dir = path.resolve(process.argv[2] || 'data');
const strict = process.argv.includes('--strict');
const errors = [], warnings = [];
const err = (m) => errors.push(m), warn = (m) => warnings.push(m);
const readJson = (rel) => {
  const p = path.join(dir, rel);
  if (!fs.existsSync(p)) return null;
  try { return JSON.parse(fs.readFileSync(p, 'utf8')); } catch (e) { err(`${rel}: invalid JSON (${e.message})`); return null; }
};
if (!fs.existsSync(dir)) { console.error(`no such directory: ${dir}`); process.exit(1); }

// 1. container: pack.json is the generic header (legacy packs without it only warn).
const pack = readJson('pack.json');
if (!pack) warn('pack.json missing (legacy layout): add { schema:"game-data-pack-1", game:{id,name}, units }');
else {
  if (pack.schema !== 'game-data-pack-1') err(`pack.json: schema must be "game-data-pack-1", got ${JSON.stringify(pack.schema)}`);
  if (!pack.game?.id || !/^[a-z0-9][a-z0-9-]*$/.test(pack.game.id)) err('pack.json: game.id must be kebab-case');
  if (!pack.units) err('pack.json: units missing (state metres/seconds/axes once)');
}

// 2. required documents: config + at least one asset manifest.
const config = readJson('config.json');
if (!config) err('config.json missing (game constants / rules the sim and renderer read)');
else {
  if (typeof config.schema !== 'string') err('config.json: "schema" missing');
  if (!config.units && !pack?.units) err('config.json: "units" missing');
}
readJson('actors.json');

// 3. manifests: every entry points at a real file inside data/, bytes match, ids unique, flags typed.
const manifests = [
  ['audio.json', 'sounds', 'audio'], ['ui.json', 'sprites', 'ui'], ['sprites.json', 'sprites', 'sprites'], ['models/models.json', 'models', 'models'],
];
let totalBytes = 0, unused = 0, entries = 0;
const claimed = new Set();
for (const [rel, key, folder] of manifests) {
  const m = readJson(rel);
  if (!m) continue;
  if (!m[key] || typeof m[key] !== 'object') { err(`${rel}: "${key}" missing`); continue; }
  const base = path.posix.dirname(rel) === '.' ? folder : path.posix.dirname(rel);
  for (const [id, e] of Object.entries(m[key])) {
    entries++;
    if (typeof e.file !== 'string') { err(`${rel}: ${id} has no "file"`); continue; }
    if (/^([a-zA-Z]:|\/|\.\.)/.test(e.file)) { err(`${rel}: ${id} file escapes data/: ${e.file}`); continue; }
    const rf = path.posix.join(base, e.file), abs = path.join(dir, rf);
    claimed.add(rf);
    if (!fs.existsSync(abs)) { err(`${rel}: ${id} -> ${rf} does not exist`); continue; }
    const size = fs.statSync(abs).size; totalBytes += size;
    if (typeof e.bytes === 'number' && e.bytes !== size) err(`${rel}: ${id} bytes ${e.bytes} != file ${size}`);
    if (typeof e.used !== 'boolean') warn(`${rel}: ${id} has no boolean "used" (needed so unused assets are not shipped)`); else if (!e.used) unused++;
    for (const k of ['orig', 'source']) if (typeof e[k] === 'string' && /^[a-zA-Z]:[\/]|^\//.test(e[k])) warn(`${rel}: ${id}.${k} is an absolute path (${e[k]})`);
  }
}
// 4. orphans: files under the asset folders that no manifest claims.
for (const folder of ['audio', 'ui', 'sprites', 'models']) {
  const root = path.join(dir, folder);
  if (!fs.existsSync(root)) continue;
  for (const f of fs.readdirSync(root)) {
    const rel = `${folder}/${f}`;
    if (!/\.json$/.test(f) && !claimed.has(rel)) warn(`orphan file not in any manifest: ${rel}`);
  }
}
// 5. independence: no code, no levels, no absolute source path in the headers.
for (const f of fs.readdirSync(dir, { recursive: true })) {
  const rel = String(f).split(path.sep).join('/');
  if (/\.(m?js|ts|cjs)$/.test(rel)) err(`code inside the pack: ${rel} (a pack is data only)`);
  if (/^levels\//.test(rel)) warn(`levels/ inside the pack: ${rel} (levels are authored in the studio; keep them separate unless the brief says otherwise)`);
}
for (const [rel, j] of [['config.json', config]]) if (j?.source && /^[a-zA-Z]:[\/]|^\//.test(String(j.source))) warn(`${rel}: "source" is an absolute path (${j.source})`);

const result = { dir, entries, totalBytes, unused, errors, warnings };
if (process.argv.includes('--json')) console.log(JSON.stringify(result, null, 2));
else {
  console.log(`data pack ${dir}: ${entries} asset entries, ${(totalBytes / 1048576).toFixed(2)} MB, ${unused} marked unused`);
  for (const e of errors) console.log(`  ERROR   ${e}`);
  for (const w of warnings) console.log(`  warning ${w}`);
  console.log(errors.length || (strict && warnings.length) ? 'G0 FAIL' : 'G0 PASS');
}
process.exit(errors.length || (strict && warnings.length) ? 1 : 0);

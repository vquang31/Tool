#!/usr/bin/env node
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const script = path.join(path.dirname(fileURLToPath(import.meta.url)), 'check-data-pack.mjs');
const base = () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'data-pack-'));
  fs.mkdirSync(path.join(dir, 'ui')); fs.writeFileSync(path.join(dir, 'ui', 'icon.bin'), 'ok');
  fs.writeFileSync(path.join(dir, 'pack.json'), JSON.stringify({ schema: 'game-data-pack-1', game: { id: 'test-game', name: 'Test' }, units: { length: 'm', time: 's', up: 'y' } }));
  fs.writeFileSync(path.join(dir, 'config.json'), JSON.stringify({ schema: 'config-1', fixedStep: .02 }));
  fs.writeFileSync(path.join(dir, 'actors.json'), JSON.stringify({ actors: {} }));
  fs.writeFileSync(path.join(dir, 'ui.json'), JSON.stringify({ sprites: { icon: { file: 'icon.bin', bytes: 2, used: true } } }));
  return dir;
};
const run = (dir) => spawnSync(process.execPath, [script, dir, '--strict'], { encoding: 'utf8' });
const valid = base(); assert.equal(run(valid).status, 0, run(valid).stdout);
for (const mutate of [
  (d) => fs.writeFileSync(path.join(d, 'ui.json'), JSON.stringify({ sprites: { icon: { file: '../escape.bin', bytes: 2, used: true } } })),
  (d) => fs.writeFileSync(path.join(d, 'ui.json'), JSON.stringify({ sprites: { icon: { file: 'icon.bin', bytes: 999, used: true } } })),
  (d) => fs.writeFileSync(path.join(d, 'ui', 'orphan.bin'), 'x'),
  (d) => fs.writeFileSync(path.join(d, 'ui.json'), JSON.stringify({ sprites: { icon: { file: 'icon.bin', bytes: 2 } } })),
  (d) => fs.writeFileSync(path.join(d, 'bad.js'), 'export default 1'),
  (d) => { fs.mkdirSync(path.join(d, 'levels')); fs.writeFileSync(path.join(d, 'levels', '1.json'), '{}'); },
]) { const dir = base(); mutate(dir); assert.notEqual(run(dir).status, 0); }
console.log('VALIDATOR PASS: valid, traversal, bytes, orphan, used, code, and levels cases');

#!/usr/bin/env node
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHash } from 'node:crypto';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const destination = path.resolve(process.env.CODEX_HOME || path.join(os.homedir(), '.codex'), 'skills');
const names = ['playable-studio-kit', 'playable-game-pack', 'playable-studio-test-suite', 'playable-ad-network-export', 'unity-to-playable-studio', 'threejs-procedural-character-anim'];
const stamp = new Date().toISOString().replace(/[:.]/g, '-');
const hashTree = (dir) => { const hash = createHash('sha256'); const walk = (root) => fs.readdirSync(root, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name)).forEach((entry) => { const full = path.join(root, entry.name); if (entry.isDirectory()) walk(full); else hash.update(path.relative(dir, full).replaceAll('\\', '/')).update(fs.readFileSync(full)); }); walk(dir); return hash.digest('hex'); };
for (const name of names) {
  const source = path.join(root, name), target = path.join(destination, name);
  if (!fs.existsSync(source)) throw new Error(`missing canonical skill: ${source}`);
  if (fs.existsSync(target)) { const backup = path.join(destination, '.backup', stamp, name); fs.mkdirSync(path.dirname(backup), { recursive: true }); fs.cpSync(target, backup, { recursive: true }); fs.rmSync(target, { recursive: true, force: true }); console.log(`backup ${name} -> ${backup}`); }
  fs.mkdirSync(destination, { recursive: true }); fs.cpSync(source, target, { recursive: true });
  const sourceHash = hashTree(source), targetHash = hashTree(target); if (sourceHash !== targetHash) throw new Error(`install hash mismatch for ${name}`);
  console.log(`installed ${name} -> ${target} (${sourceHash.slice(0, 12)})`);
}
console.log('INSTALL PASS: skills are available on the next turn.');

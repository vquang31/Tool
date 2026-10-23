#!/usr/bin/env node
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const source = path.resolve(here, '..', 'assets', 'studio-core-template');
const target = path.resolve(process.argv[2] || 'playable-studio');
const idArg = process.argv.indexOf('--id'), nameArg = process.argv.indexOf('--name');
const id = idArg >= 0 ? process.argv[idArg + 1] : 'new-game', name = nameArg >= 0 ? process.argv[nameArg + 1] : 'New Game';
const includeExamples = process.argv.includes('--examples');
if (!/^[a-z0-9][a-z0-9-]*$/.test(id)) throw new Error('--id must be kebab-case');
if (fs.existsSync(target) && fs.readdirSync(target).length) throw new Error(`target is not empty: ${target}`);
fs.mkdirSync(target, { recursive: true });
fs.cpSync(source, target, { recursive: true, filter: (entry) => !['node_modules', 'dist', 'test-results'].includes(path.basename(entry)) });
if (!includeExamples) fs.rmSync(path.join(target, 'games', 'jam-sort'), { recursive: true, force: true });
const gameDir = path.join(target, 'games', id);
if (!fs.existsSync(gameDir)) fs.cpSync(path.join(target, 'games', 'mock'), gameDir, { recursive: true });
const gameFile = path.join(gameDir, 'pack.js');
let gameSource = fs.readFileSync(gameFile, 'utf8');
gameSource = gameSource.replaceAll("id: 'mock'", `id: '${id}'`).replaceAll("game: 'mock'", `game: '${id}'`).replaceAll('Mock Game', name).replaceAll('Mock Project', `${name} Project`).replaceAll('mock-', `${id}-`);
fs.writeFileSync(gameFile, gameSource);
const imports = [`import mock from './mock/pack.js';`, `import gamePack from './${id}/pack.js';`];
const rows = [`mock`, `'${id}': gamePack`];
if (includeExamples && id !== 'jam-sort') { imports.push(`import jamSort from './jam-sort/pack.js';`); rows.push(`'jam-sort': jamSort`); }
fs.writeFileSync(path.join(target, 'games', 'index.js'), `${imports.join('\n')}\nexport const packs = { ${rows.join(', ')} };\nexport const pickPack = (id = new URLSearchParams(location.search).get('game') || '${id}') => packs[id] || gamePack;\n`);
if (!includeExamples) {
  const contractsPath = path.join(target, 'tests', 'contracts.test.mjs');
  let contracts = fs.readFileSync(contractsPath, 'utf8');
  contracts = contracts.replace("import jam from '../games/jam-sort/pack.js';", `import gamePack from '../games/${id}/pack.js';`).replace('for (const pack of [mock, jam])', 'for (const pack of [mock, gamePack])').replace(/\ntest\('Jam Sort is solvable through bot contract',[\s\S]*?\n\}\);\n/, '\n');
  fs.writeFileSync(contractsPath, contracts);
  const browserPath = path.join(target, 'tests', 'studio.browser.mjs');
  let browser = fs.readFileSync(browserPath, 'utf8');
  browser = browser.replace("['mock', 'jam-sort']", `['mock', '${id}']`).replace("assert.equal(await page.evaluate(() => window.__studio.pack), 'jam-sort')", `assert.equal(await page.evaluate(() => window.__studio.pack), '${id}')`);
  fs.writeFileSync(browserPath, browser);
}
const pkgPath = path.join(target, 'package.json'), pkg = JSON.parse(fs.readFileSync(pkgPath, 'utf8')); pkg.name = `${id}-playable-studio`; fs.writeFileSync(pkgPath, `${JSON.stringify(pkg, null, 2)}\n`);
const packPath = path.join(target, 'data', 'pack.json'), pack = JSON.parse(fs.readFileSync(packPath, 'utf8')); pack.game = { id, name }; fs.writeFileSync(packPath, `${JSON.stringify(pack, null, 2)}\n`);
console.log(`SCAFFOLD PASS: ${target}\nGame: ${id} (${name})\nFixtures: ${includeExamples ? 'mock + jam-sort' : 'mock'}`);

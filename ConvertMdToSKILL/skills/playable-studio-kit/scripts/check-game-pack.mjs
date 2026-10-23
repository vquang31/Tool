#!/usr/bin/env node
import path from 'node:path';
import { pathToFileURL } from 'node:url';
const file = path.resolve(process.argv[2] || 'games/mock/pack.js');
const { default: pack } = await import(pathToFileURL(file));
const required = ['compileLevel', 'createSim', 'createRenderer', 'assetManifest'];
const errors = required.filter((key) => typeof pack?.adapter?.[key] !== 'function').map((key) => `adapter.${key} missing`);
for (const key of ['id', 'displayName', 'globalName', 'plugin']) if (!pack?.[key]) errors.push(`${key} missing`);
if (pack?.id && !/^[a-z0-9][a-z0-9-]*$/.test(pack.id)) errors.push('id must be kebab-case');
console.log(errors.length ? errors.map((x) => `ERROR ${x}`).join('\n') : `GAMEPACK PASS: ${pack.id}`); process.exit(errors.length ? 1 : 0);

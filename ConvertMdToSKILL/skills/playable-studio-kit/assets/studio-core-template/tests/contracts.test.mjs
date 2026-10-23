import test from 'node:test';
import assert from 'node:assert/strict';
import mock from '../games/mock/pack.js';
import jam from '../games/jam-sort/pack.js';
import { validateGamePack } from '../kit/game-pack.js';
import { bridgeFor, exportPlayable, NETWORKS } from '../kit/exporter.js';
import { createStore } from '../studio/store.js';

for (const pack of [mock, jam]) test(`${pack.id} conforms to GamePack`, () => assert.deepEqual(validateGamePack(pack), []));

test('mock sim is deterministic', () => {
  const level = mock.adapter.compileLevel(mock.plugin.newProject().resources.level);
  const a = mock.adapter.createSim(level, { seed: 7 }), b = mock.adapter.createSim(level, { seed: 7 });
  for (let i = 0; i < 120; i++) { a.step(1 / 60); b.step(1 / 60); }
  assert.equal(a.digest(), b.digest());
});

test('Jam Sort is solvable through bot contract', () => {
  const level = jam.plugin.newProject().resources.level, report = jam.bot.run(level, { seed: 1 });
  assert.equal(report.ok, true); assert.equal(report.moves.length, 8);
});

test('store update, undo and redo preserve opaque level data', () => {
  const store = createStore(mock.plugin.newProject()), before = JSON.stringify(store.project.resources.level);
  store.update('Rename', (p) => { p.name = 'Changed'; p.resources.level.extra = { arbitrary: true }; });
  assert.equal(store.project.resources.level.extra.arbitrary, true); store.undo(); assert.equal(JSON.stringify(store.project.resources.level), before); store.redo(); assert.equal(store.project.name, 'Changed');
});

test('all network profiles produce offline ASCII output', () => {
  const project = mock.plugin.newProject();
  for (const network of NETWORKS) { const out = exportPlayable(mock, project, network); assert.ok(out.bytes > 500); assert.doesNotMatch(out.html, /[^\x00-\x7f]/); assert.match(out.html, /__PLAYABLE_GAME__/); }
});

test('each network profile selects an explicit CTA bridge', () => {
  for (const network of NETWORKS) { const bridge = bridgeFor(network); assert.match(bridge, /window\.openStore/); assert.doesNotMatch(bridge, /__SANDBUS__/); }
  assert.match(bridgeFor('google'), /ExitApi/); assert.match(bridgeFor('tiktok'), /openAppStore/); assert.match(bridgeFor('vungle'), /postMessage/); assert.match(bridgeFor('mintegral'), /install/);
});

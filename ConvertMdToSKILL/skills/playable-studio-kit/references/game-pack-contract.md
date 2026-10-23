# GamePack contract

The studio and host read only one object exported from `games/<id>/pack.js`.

```js
export default {
  id: 'game-id', displayName: 'Game Name', globalName: '__PLAYABLE_GAME__',
  adapter: {
    compileLevel(level, { project }),
    createSim(compiled, { seed, settings, mode }),
    createRenderer({ THREE, scene, camera, renderer, container }, sim, { mode }),
    assetManifest(compiled, settings),
  },
  plugin: { newProject(), components: [], views: {}, panels: [], validate(project), samples: [] },
  input: { onPointer(context, event) }, hudActions: {}, bot: { run(level, options) },
  export: { bundle(project), settings?, preflight?, assetTierFilter? },
  viewport: { componentTraits, quickActions? }, projectActions: {}, levelBrowser: {}, adDefaults: {},
};
```

Required invariants:

- `id` is kebab-case and matches `data/pack.json`.
- `globalName` defaults to `__PLAYABLE_GAME__`; the core does not contain a game-specific global.
- `compileLevel` is pure. `createSim` has no DOM/Three.js dependency and is deterministic for a fixed seed.
- `createRenderer` owns only objects it adds to the provided scene and exposes optional `update`, `resize`, and `dispose` hooks.
- `assetManifest` returns the exact used dependency set; every ID must exist in the data pack with `used:true`.
- `project.resources.level` is opaque to the core. Do not put grid, actor, victory, or coordinate assumptions into `kit/` or `studio/`.
- Optional hooks degrade to an empty feature, not a game-specific fallback.
- Nothing under `kit/` or `studio/` imports `games/*`; only `entries/*` composes them.

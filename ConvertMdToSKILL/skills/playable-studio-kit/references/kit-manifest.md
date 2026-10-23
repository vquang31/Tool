# Bundled template manifest

`assets/studio-core-template/` is an independently buildable project. Its dependency direction is:

```text
entries -> {kit, studio, games}
studio  -> kit
games   -> kit contract and Three.js host inputs
kit     -> no game
```

Core areas:

- `kit/game-pack.js`: validation and opaque level helpers.
- `kit/host.js`: shared editor/playable Three.js host and fixed-step loop.
- `kit/exporter.js`: GamePack-driven export surface and network IDs.
- `studio/store.js`: immutable updates and undo/redo.
- `studio/app.js`: generic editor panels and GamePack hooks.
- `entries/studio.js`, `entries/player.js`: composition roots.

Fixtures and examples:

- `games/mock`: minimum pack used by all core conformance tests.
- `games/jam-sort`: second real game proof; all logic and grid assumptions remain in this directory.
- `tests/contracts.test.mjs`: pack, determinism, undo, solver and export checks.
- `tests/studio.browser.mjs`: visible editor flows and screenshots for both packs.

Never copy a file from the Sand Bus runtime into this template without removing game assumptions and proving it through mock plus Jam Sort. Purity must report zero forbidden tokens/imports in both `kit/` and `studio/`.

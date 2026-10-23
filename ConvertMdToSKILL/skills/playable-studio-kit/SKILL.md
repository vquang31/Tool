---
name: playable-studio-kit
description: Scaffold and extend a self-contained Three.js Playable Studio for a new 2D or 3D game, with editor, playtest, desktop shell, analysis hooks, and playable-ad export. Use for a new game editor, reusable studio core, game pack integration, or "tạo studio cho game mới". Do not use for ordinary changes inside an existing game.
---

# Playable Studio Kit

Build a new studio from the bundled, game-agnostic template. The template is the source of truth; do not copy runtime or gameplay code from Sand Bus.

## Start here

1. Validate the input data pack with `scripts/check-data-pack.mjs <dataDir> --strict`.
2. Scaffold: `node scripts/scaffold-studio.mjs <target> --id <game-id> --name "Game Name"`. Add `--examples` only when the Jam Sort example is useful.
3. Read [references/game-pack-contract.md](references/game-pack-contract.md), then implement `games/<id>/pack.js` using the `playable-game-pack` skill when available.
4. Keep all game code in `games/<id>/`; only `entries/*` may import both the core and games.
5. Run the gates below and report actual results. Never claim network acceptance from mocks.

## Bundled core

`assets/studio-core-template/` contains:

- `kit/`: GamePack validation, playable host, fixed-step loop, exporter interface.
- `studio/`: hierarchy, Scene/Game views, inspector, assets, levels, undo/redo/history, analysis hook, ad settings, optimization and publish/export panels.
- `games/mock/`: minimum conformance fixture.
- `games/jam-sort/`: real second-game proof with its own solver, sim, renderer and bot.
- `entries/`: the only composition roots.
- `desktop/`, `tests/`, and a deterministic build verifier.

The core treats `project.resources.level` as opaque JSON. A game may be 2D or 3D, grid or non-grid, staged or endless; only its GamePack interprets the value.

## Required gates

```text
G0 data     check-data-pack.mjs <dataDir> --strict
G1 pack     check-game-pack.mjs <target>/games/<id>/pack.js
G2 purity   check-kit-purity.mjs --dirs <target>/kit,<target>/studio --token SandBus --token __SANDBUS__ --token sandbus: --forbid-import <target>/games
G3 logic    npm test
G4 visual   npm run test:browser; inspect the screenshots
G5 release  npm run verify
```

G2 must remain at zero. Adding a game must not modify `kit/` or `studio/`; hash those directories before and after integration when proving a new pack.

## Boundaries

- The normalized `data/` folder contains assets and constants only, never gameplay code or authored levels.
- Simulation is DOM-free and deterministic for a fixed seed.
- Editor playtest and exported playable use the same adapter/runtime behavior.
- UI and skill metadata are English. Game-facing strings come from the pack.
- The bundled exporter provides a stable interface and mock/static verification. Use `playable-ad-network-export` for current network profiles, adapters, size limits, and real release work.
- Use `playable-studio-test-suite` for tiered browser/export/release verification.

## Delivery

Run `scripts/install-local.mjs` only when the user wants the canonical repo skills copied to their personal Codex skills. It backs up existing destinations before replacement. Record changed files and exact verification in the workspace task log.

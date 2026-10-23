---
name: playable-game-pack
description: Convert a Three.js 2D or 3D game's assets, rules, runtime, and editor extensions into the portable DataPack + GamePack contract used by Playable Studio Kit. Use when adding a new game to a studio or adapting non-grid gameplay; do not use for editing the generic core.
---

# Playable Game Pack

Implement one game entirely under `games/<id>/` plus its normalized `data/`. Never change `kit/` or `studio/` to accommodate a game.

## Intake

Establish the game's authoritative rules, coordinate system, controllable inputs, win/loss states, assets, level representation, editor operations, HUD, and export needs. Source projects are evidence; do not invent unavailable licensed assets.

Normalize assets and constants according to [references/data-pack.md](references/data-pack.md). Validate them with the parent kit's `check-data-pack.mjs --strict` before writing gameplay.

## Implementation order

1. `pack.js`: metadata and required adapter/plugin surface.
2. Pure simulation: compiled level, seeded state, fixed-step `step`, actions, snapshot and digest. No DOM or Three.js.
3. Renderer and input: translate sim state into the provided host scene/camera. A 2D game may use an orthographic camera and planes/sprites; a 3D game may use perspective and models.
4. Editor plugin: components, schemas, views, panels, project creation/migration, validation, samples, viewport traits and quick actions.
5. Optional bot, analysis, HUD actions, level browser and export bundle.

Use the exact contract in the installed `playable-studio-kit/references/game-pack-contract.md`.

## Proof

- `check-game-pack.mjs` passes.
- Fixed-seed simulation digests match across two runs.
- Every level/sample validates; a bot or invariant proves the winning path where the game permits it.
- Editor create/edit/undo/playtest flows are clean in Chromium at portrait and landscape sizes.
- Export boots offline with no unexpected requests.
- Hash `kit/` and `studio/` before and after integration; both hashes remain unchanged.

Game-specific tests stay beside the game or in the game test tier. Generic conformance tests must run against both `games/mock` and the new pack.

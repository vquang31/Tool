---
name: unity-to-playable-studio
description: Extract a Unity game into a validated DataPack and game-specific GamePack, then integrate it with Playable Studio Kit for offline Three.js editing, playtest, and playable-ad export. Use for Unity ports, level editors, or playable studios; do not modify the Unity source project.
---

# Unity to Playable Studio

This skill is the Unity intake and parity layer. `playable-studio-kit` owns the reusable editor/runtime and `playable-game-pack` owns the game integration. Do not fork the generic core for a Unity game.

## Intake and safety

- Treat the Unity project as read-only. Never write under `Assets/` and never stage secrets, keystores, service files or `.env` files.
- Prefer Force Text serialization. State clearly when binary scenes or proprietary assets cannot be read.
- Establish the requested stages, target networks, store URLs, UI language, quality bar and delivery folder.
- Record the Unity coordinate system, units, serialized rules, entities, level schema, input, win/loss behavior and asset licenses.

## Extraction

Create a normalized `data/` pack: `pack.json`, `config.json`, `actors.json`, and manifests/files for audio, UI, sprites and models. Keep source GUID/provenance maps in pipeline documentation, not runtime data. Conversion scripts must be rerunnable and parameterized by source root.

Every conversion needs an oracle from Unity where possible: serialized values, baked colliders, mesh bounds, clip durations, screenshots, or byte-identical round trips. When evidence conflicts, document the chosen authority.

Run the installed kit's `check-data-pack.mjs --strict`. Do not proceed with missing, unlicensed or fabricated assets.

## GamePack handoff

Use `playable-game-pack` to implement `games/<id>/pack.js`:

- Pure deterministic sim with fixed-step time and seeded randomness.
- Renderer using the host scene/camera; preserve Unity coordinates in data and convert at the renderer seam.
- Input, HUD, bot/analysis, editor schemas/tools, validation and level browser.
- Exact asset manifest and export bundle.

Only `entries/*` composes the pack with the core. `kit/` and `studio/` must not import the game.

## Parity and performance

- Compare rules and geometry to Unity oracles before judging pixels.
- Inspect screenshots/contact sheets at portrait, landscape and desktop sizes.
- Use culling/instancing only after measuring; deterministic draw order matters for visual regression.
- Editor playtest and exported playable share the same sim and renderer.
- For procedural gait, IK, aim or ragdoll problems, use `threejs-procedural-character-anim`.

## Export and release

Use `playable-ad-network-export` for profiles, SDK bridges, CTA/lifecycle rules and size validation. Use `playable-studio-test-suite` for core/game tiers and release proof. Network mocks prove implemented behavior only; acceptance requires each network's own preview tool.

Minimum exit criteria:

1. Strict DataPack and GamePack gates pass.
2. Core purity is zero and core hashes do not change while adding the game.
3. Sim/oracle tests, editor flows, visual inspection and offline playable pass.
4. Production builds are deterministic and release artifacts rebuild from source.
5. Report exact commands, observed counts, remaining parity gaps and unverified network previews.

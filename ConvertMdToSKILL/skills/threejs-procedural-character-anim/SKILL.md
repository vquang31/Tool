---
name: "threejs-procedural-character-anim"
description: "Build or fix procedural character animation in Three.js for a ported game, covering two-leg gait with foot IK (including walking backwards), spider legs, aim turn blending and stable ragdolls. Use when anim sai, đi lùi sai, xác xoay mòng mòng, nhện không có anim, chân trượt hoặc lún."
---

# Procedural character animation for ported games (Three.js)

In a Playable Studio project, keep rigs, gait parameters and animation hooks inside `games/<id>/`; expose them through the GamePack renderer. Do not add character assumptions to `kit/` or `studio/`.

Use this when characters are rendered in Three.js from converted skeletons and clips, and the original engine produced leg motion, aiming or deaths with things that do not port: a Unity leg-animation plug-in, physics ragdolls, rigs whose controller only has an Idle clip. The recipes come from a shipped port of a 2.5D side-view shooter. Its first version replayed mocap legs and the user rejected it with five complaints: animation wrong, backwards walk wrong, spider has no animation, corpses spin when they die, the player can turn its back. All five were fixed with the rules below and are covered by a Node test (120 checks) plus contact-sheet probes.

Treat the constants as starting points tuned on that game (actor scale about 2.8 units, path nodes every 0.5 units, 45 degree ramps and stairs). Re-tune for another scale, and keep the structure.

## 1. Diagnose before coding

1. Find out what the original does. In Unity look for a leg-animation plug-in on the prefab (the reference game used a Legs Animator with a path gait driver and a tile-path adapter), the animator controller's clips (its spider owned only a breathing Idle clip: the 24 leg joints were never animated), ragdoll or physics components, and what the simulation exports to the view (there: position, yaw, facing, clip + time, aim, death event). What is not exported cannot be read; derive it on the view side.
2. Reproduce every complaint as a probe before touching code. A probe is a browser harness page that boots one actor on a known ground and writes a contact sheet (a grid of N frames) per scenario: feet on flat / stairs / ramp going forward and backwards, the turn flip, deaths from several shot directions, spider walk / hang / fall. Motion defects hide in single stills and in aggregate numbers; twelve frames in a grid show a folding torso or a floating foot at a glance. Open the sheets with the Read tool and look; do not just assert they were written.
3. Keep the simulation untouched and deterministic. Animation lives on the view side: it may read sim state and never writes it, so headless balance bots and the exported ad keep identical gameplay.

## 2. Frame order and conventions

Pose order for one frame (the order is what lets layers cooperate):

1. Pose the skeleton from the clip layers (idle base, upper-body aim / shoot / reload layers, walker blend tree). The clip's legs are only a starting pose.
2. Update the actor group's world matrices.
3. Run the leg module (two-legged or spider): plant feet, lower the pelvis. Record every bone it touched in a dirty set so that the next frame's pose starts from the clip again; without that the IK compounds frame after frame.
4. Player only: aim IK on spine / chest / head so the barrel follows the sim's aim vector, with the turn fade of section 4.
5. Hit reactions for enemies. A dead actor skips all of it: the ragdoll owns the skeleton.

Frames: keep the engine's world units and map `three.z = -unity.z`. Group `rotation.y = -yaw * pi/180`, so yaw 0 faces +x, 180 faces -x and 90 faces the camera. The ground is a `GroundProfile`: walkable height along x, sampled from the level's path polyline (flat pieces and 45 degree pieces, nodes every 0.5) and shifted so that it equals the actor's own y under the body. Corpses use the same polyline, with tile tops as a fallback.

## 3. Two-legged actors (BipedLegs)

Input is the root position (x, y) every frame. Measure velocity on the view side (signed dx/dt, low-pass tau 50 ms): the sim exports only a scalar speed, which cannot tell forward from backward. A weight 0..1 fades the whole IK in and out; it is 0 when the actor is not on the ground (rappelling, beam, shrinking, falling) and low-passed with tau about 70 ms.

Gait (a re-creation of Unity's path gait driver):

- Strict left / right alternation. Step interval = stepLength / speed, with stepLength 1.25 shortened below 1 u/s. Swing time 0.35 s (minimum 0.16, at most 95 % of the interval). The foot lands speed * stance / 2 ahead of the body.
- Per-actor variation seeded by actor id so that a crowd does not march in step: cadence +-12 %, swing +-20 %, raise +-35 %, start phase.
- Shorten a step when the leg would have to stretch more than crouchCap (0.15 of leg length) of pelvis drop.

Feet:

- A planted foot keeps its world position (no skating). A swinging foot arcs from lift-off to a foothold computed from where the body will be at landing. Height = interpolation between the two ground heights + raise * sin(pi u), and never below the terrain under the foot; without that clamp the arc cuts through stair corners.
- Keep the sole flat on flat ground and aligned to the slope, with toe pitch.

IK: analytic two-bone IK (hip, knee, ankle) in 3D. The pelvis sinks as far as needed to keep both feet within reach (0.985) of the leg length; that sink IS the walk bob. The drop follows the need at once when it grows and relaxes with tau 110 ms; cap it at crouchCap * 1.7. Calibrate once per rig: leg length, ankle height, flat-foot orientation.

### Walking backwards

The player faces the chasers but runs the other way. The first version replayed a forward mocap walk clip in reverse with no ground contact: feet slid and floated on stairs, and a forward gait played backwards does not look like a backwards step. Rules:

- Feet follow the direction of TRAVEL (the sign of the last real velocity), never the facing direction.
- The knee pole is the direction the character faces, measured once from the first pose (the knee protrudes that way), so the knees stay in front of the shins whichever way the body moves.
- Planting the feet on the real ground is what makes it look right. Do not rely on the clip's legs at all.

## 4. Aim IK and turning (the 'player turns its back' fix)

The sim turns the visual yaw at 540 deg/s with a scalar move-towards, so 0 <-> 180 always passes through 90 (the camera side) and never through the back. The aim vector, however, flips from +x to -x at that moment and the aim IK chased it: for a few frames the torso folded by up to 90 degrees and read as turning its back.

Fix: compute turnErr (degrees between the visual yaw and the yaw of the facing side) and apply the aim IK with weight * (1 - smoothstep(25, 85, turnErr)). The upper body then follows the barrel only when the body is nearly turned. Verify with probes of the flip on both sides.

## 5. Spiders and other many-legged rigs

When the controller has no leg clips, analyse the rig and drive the legs procedurally.

- Analysis (cache per model asset): find the leg chains (three bones each; `joint*_L` / `joint*_R` in the reference) and measure their reach on the skeleton posed with the idle clip at t = 0. The bind pose is not the standing pose: the idle clip turned the body 45 degrees about the vertical.
- Gait: alternating tetrapod in two groups (L0 R1 L2 R3 and R0 L1 R2 L3, front to back), duty 0.4 so all eight feet are down for a moment. Group 0 starts a swing when the phase passes an integer, group 1 half a cycle later. Frequency = clamp(speed / (stride * scale), 1.3, 4.2) cycles per second; swing time = clamp(duty / freq, 0.07, 0.3).
- Footholds: where the leg's rest hold will be at landing, offset along the body axis so that the stance is centred in the leg's measured fore / aft room, pulled back until the hip can reach it (test reachability with the hip where it will be at touchdown).
- Strain rule: a planted foot about to be pulled out of reach (turn, speed change, ramp, stairs) takes a forced short step at once (0.12 s), with at most five feet airborne together. When standing still, bring the feet back to their rest holds one group at a time.
- Body: bob and roll while walking; pitch follows the slope under it (measured over half a body length either side, clamped, tau 0.1 s). Feet sit on the ground profile so the spider climbs 45 degree ramps.
- Hang and fall: on a rope or while falling the feet scrabble in the air (a travelling wave per side, 2.1 Hz hanging, 3.4 Hz falling). The enemy view picks ground / hang / fall from the sim's rappel state and cross-fades with a ground weight.
- IK per leg: analytic two-bone to the foot joint. The knee stays on the arch of the rest pose (the rest pole direction made perpendicular to the hip-to-target line). The claw keeps its rest orientation so that its tip is the contact point.
- Dead pose: foot joints travel from where they were at death to a tuck spot near the hip (rest vector * 0.4 plus a little inward), with staggered delays and a 0.42 s ease. The ragdoll calls it every frame after it moved the group.

## 6. Corpses (Ragdoll2D)

On death hand the skeleton to a 2D ragdoll fed with the shot's direction and force, with the ground from the corpse-ground function. Never rotate the actor group itself; a skeleton driver aims every limb bone at its particles, so the corpse turns only because its particles do and no separate spin can run away.

- Humanoids: Verlet particles on hips, chest, head, elbows, hands, knees and feet, mass weighted (hips and chest 3, head 1.6, knee 1.2, foot 0.8, elbow 0.6, hand 0.5). Distance links, soft limits (minimum distance as a fraction of the chain length, measured on the links, not on the pose at death, so the body cannot fold like paper), one-sided hinges (a knee does not bend backwards: mirror the middle joint across the root-to-end line, keeping both link lengths exact) and ground contact with slope-aware Coulomb friction.
- Constants: gravity 28 (about 9.8 m/s^2 at scale 2.8), substep 1/120, 4 iterations, mu 0.3 (limbs 0.22), damping 0.9965.
- Rigid actors (no hips / chest / head, like the spider): one 2D rigid body. Contact points are the hull of the posed mesh shrunk to 55 % (the legs curl in), solved with sequential impulses and Coulomb friction. A damped PD torque lays it on its back (rest angle +-pi, tipping the way the shot came from) while the leg curl runs.

Rules that stop spinning, creeping and twitching (the first version had all three, which was the 'enemies spin when they die' complaint):

1. A correction that moves x alone adds momentum on every iteration. Each constraint either projects (the velocity follows) or moves x and the previous x together.
2. One-sided constraints never add energy. The hinge removes the normal part of its own velocity. The ground pushes out along the surface normal, not straight up (a straight-up push on a slope kept all the horizontal speed and gravity never acted along it, so a corpse climbed a staircase at 3 u/s), and it removes at most mu * depth of the sliding, with mu >= 1.05 * |slope| so that a corpse stays where it lies.
3. Skip a hinge flip that would drive the joint into the ground: hinge and ground would fight for ever, which is the twitching.
4. Everything sleeps. No particle moved more than 1.5 % of the actor scale in the last 0.25 s, or the fastest particle is below 0.12 u/s, for 0.35 s; in any case after MAX_LIFE (7 s). A corpse resting kneeling with the pelvis in the air on vertical thighs is an equilibrium Verlet never leaves: nudge it once or twice (10 % of the scale) so it topples.

## 7. Tests and probes

Write a Node test over the real converted models and clips with synthetic grounds (flat, hills, stairs, ramp). It needs no browser (about 2 s for 120 checks) and runs in the project's normal test script. Metrics that proved useful:

- Biped, yaw 180 (forward) and 0 (backwards), flat and hills: the sole never goes below the ground (at least -0.02 u), planted feet move less than 0.25 u/s, the knee stays on its own side, pelvis drop under 0.7 u, at least 10 touchdowns in the run.
- Frame-time independence: run with dt in 1/240, 1/30, 0.1 and 0.25 s (browsers hitch). A zombie at its real 4 u/s, the player at 1.25 u/s, on hills: values stay finite, the sole stays above -0.06, steps keep happening.
- Spider on flat / hills / ramp / stairs: alternating groups, no skating, constant bone lengths; hang and fall modes.
- Ragdolls, many launch directions and forces on every ground, in batches: asleep before MAX_LIFE, net spine rotation bounded (never rotating for ever), above the ground, knees and elbows on their own side, the spider ends on its back. Report the residual failure rate honestly instead of tuning until a batch reads 100 %.

Browser probes: one scenario per complaint writing contact sheets and JSON, with environment variables for the death scenarios (seconds, frame spacing, zoom, camera height). Re-run the sheets after every constant change and look at them.

## 8. Known limits to report (measured on the reference game)

- A corpse hit hard on stairs can still somersault once (about 1-3 % of random cases); about 1 % stay slightly propped on a step (over 1.3 u).
- The hinge side of a limb can be off by up to about 0.25 u when it is pinned under the body.
- Corpses on a 45 degree slope stay where they are (friction at least the slope) instead of sliding.
- Walking zombies overlap corpses: the sim has no collision between them, so the view has none.
- A spider descending a 45 degree slope at 3 u/s can drag a leg for a frame (up to six legs in the air for about 4 frames).
- Knee flexion on 45 degree stairs reaches 107-124 degrees.
- Only Chromium was tested, with software WebGL; real-device frame rates were not measured.

## 9. Process

- Order of work: biped gait with tests, then the aim fade, then rig-specific legs (spider), then ragdolls. Each step ships with its probe and test before the next starts.
- Do not mix unfinished content work (new enemies, maps) into an animation fix. Keep WIP in a scratch folder outside src and data, and diff the tree against the last delivery before zipping.
- Write the recipe, constants and limits into the project's docs (an ANIMATION.md); the next session starts from the doc, not from memory.
- Tell the user the limits of section 8. 'Fixed' means the reported complaints no longer reproduce in the probes, not that no edge case exists.

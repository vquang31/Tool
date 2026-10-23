---
name: "playable-studio-test-suite"
description: "Tiered test runner, FIFO lane for heavy jobs and release gate for a Three.js studio with playable-ad export on a 2-core box. Use for chạy test, test suite, giảm thời gian test, flaky e2e, release gate, or porting these tests to another game."
---

# Test suite for a Three.js studio + playable-ad exporter

This is the suite that kept Gold Grinder Studio (75 stages, 15 ad networks, one 7 MB html) green while 22 agents edited one tree. Reference source: `<UnityProject>/Tools/GoldGrinderStudio/source/GoldGrinderStudio_source.zip` (folders `tools/`, `tools/tests/`, `pipeline/export/`, `pipeline/networks/`); the claude.ai Project "Gold Grinder" mirrors `claude/studio-NOTES.md` and `claude/studio-RELEASE.md`. Unzip it and reuse the generic suites (section 4). The code in section 3 is a minimal re-creation for when the zip is not reachable.

For a new game, scaffold the installed `playable-studio-kit`. Its bundled core contains mock and Jam Sort conformance fixtures. Treat tests as either `core` (must pass unchanged for every game) or `game` (owned by one GamePack); never make a core test depend on a game implementation.

## 1. What the reference suite looks like (2026-10-05, every number comes from a command)

- 90 suites. `node tools/test_all.mjs` = ALL GREEN in 1,911 s on an idle 2-core box. `--fast` (skips the 14 suites marked slow) = 76 suites, 624 s.
- 67 node-only suites = 316 s: 64 of them (149 s) are not slow, and 58 of all suites take under 5 s (57 s together). 23 browser suites = 1,596 s (83 %). The 16 suites of 30 s or more make 87 % of the run: export-e2e 290 s, workspace_ui 211, hud_browser 190, ux-audit-quick 156, export-real-e2e 150, viewport-studio 142, export_size 88, networks-adapters 84, publish-ui 76.
- Depth: real-game exporter e2e 520 checks (24 flows under 15 network mocks, 312 s; `--quick` 273 checks), adapters against mocks 87 scenarios (581 checks), static profile rules 1,463 checks, GameAdapter conformance 1,151 checks over 75 stages, vi/en string parity 884 checks.
- The 22 build agents issued 919 Bash commands that ran a test suite, `test_all` or a build; the full suite ran at milestones only. The full run is a milestone tool, not an edit loop.

## 2. Tiers: what to run when

| tier | when | command | cost |
|---|---|---|---|
| T0 | after every edit | `node tools/test_all.mjs --tier node --fast --changed` | seconds to 2 min |
| T1 | before leaving a module | `tools/heavy.sh node tools/tests/<suite>_test.mjs` for the browser suites of the module you touched, plus `node build/build.mjs --fast --quiet --out scratch/check_<id>.html` | 1-3 min |
| T2 | once per feature, before its converge | `node tools/test_all.mjs --fast --jobs 2` | about 10 min on the reference, less with jobs |
| T3 | release, nobody editing | full `node tools/test_all.mjs --jobs 2` (never `--changed`), the shell test on the production file, `node tools/release.mjs all` | about 40 min on the reference |

Mark every long pure-node simulation `slow` (the reference has `export_size_quick`, 34 s, unmarked) or T0 stops being fast.

## 3. Runner and heavy lane (create these files if the zip is not reachable)

The reference `tools/test_all.mjs` lists a few non-discovered suites explicitly, runs a `build-fast` suite first (the browser suites open `dist/dev.html`) and has `--no-build`; add a build suite first if yours need one. This compact version discovers `tools/tests/*_test.mjs` and adds `--tier` and `--changed`; those two options were tested on a dummy tree only, not on the 90 real suites. `--jobs` (below) was added later to the Studio Core runner and measured there.

```js
#!/usr/bin/env node
// One command for every green suite:  node tools/test_all.mjs [--fast] [--tier node|browser] [--only a,b] [--skip a,b] [--changed] [--list]
// Suites are tools/tests/*_test.mjs, run one after another (the box has 2 cores). Optional header in the first 12 lines of a suite:
//   // test_all: timeout=240 browser slow deps=src/export,data/levels
//   browser = needs Chromium | slow = skipped by --fast | timeout = seconds (default 90)
//   deps = files or folders whose content decides whether --changed may reuse the last green result (no deps = always runs)
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const argv = process.argv.slice(2);
const opt = (k) => { const i = argv.indexOf('--' + k); return i >= 0 ? (argv[i + 1] || '').split(',') : null; };
const only = opt('only'), skip = opt('skip') || [], tier = (opt('tier') || [])[0];
const LOGS = path.join(ROOT, 'scratch', 'logs'), CACHE = path.join(LOGS, '.green_cache.json');
fs.mkdirSync(LOGS, { recursive: true });

const dir = path.join(ROOT, 'tools', 'tests');
const suites = fs.readdirSync(dir).filter((f) => f.endsWith('_test.mjs')).sort().map((f) => {
  const head = fs.readFileSync(path.join(dir, f), 'utf8').split('\n').slice(0, 12).join('\n');
  const s = { name: f.replace(/_test\.mjs$/, ''), file: 'tools/tests/' + f, timeout: 90, browser: false, slow: false, deps: [] };
  for (const w of (/^\/\/\s*test_all:\s*(.+)$/m.exec(head)?.[1] ?? '').trim().split(/\s+/)) {
    const m = /^(timeout|deps)=(.+)$/.exec(w);
    if (m && m[1] === 'timeout') s.timeout = +m[2]; else if (m) s.deps = m[2].split(','); else if (w === 'browser' || w === 'slow') s[w] = true;
  }
  return s;
});
if (argv.includes('--list')) {
  for (const s of suites) console.log(s.name.padEnd(24), [s.browser && 'browser', s.slow && 'slow', 'timeout=' + s.timeout, s.deps.length && 'deps=' + s.deps.join(',')].filter(Boolean).join(' '));
  process.exit(0);
}

const walk = (p) => (fs.statSync(p).isDirectory() ? fs.readdirSync(p).sort().flatMap((n) => walk(path.join(p, n))) : [p]);
const hashOf = (s) => {                       // content hash of the suite file + every dep; null = not cacheable
  if (!s.deps.length) return null;
  const h = crypto.createHash('sha1');
  for (const p of [s.file, ...s.deps]) for (const f of fs.existsSync(path.join(ROOT, p)) ? walk(path.join(ROOT, p)) : []) h.update(path.relative(ROOT, f) + '\0').update(fs.readFileSync(f));
  return h.digest('hex');
};
const cache = fs.existsSync(CACHE) ? JSON.parse(fs.readFileSync(CACHE, 'utf8')) : {};
const picked = suites.filter((s) => (!only || only.includes(s.name)) && !skip.includes(s.name)
  && !(argv.includes('--fast') && s.slow) && !(tier === 'node' && s.browser) && !(tier === 'browser' && !s.browser));

const run = (s) => new Promise((resolve) => {
  const t0 = Date.now(), out = fs.createWriteStream(path.join(LOGS, s.name + '.log'));
  const p = spawn(process.execPath, [s.file], { cwd: ROOT, detached: true });          // own process group, so a timeout also takes the Chromium it started
  let text = '';
  const feed = (d) => { text += d; out.write(d); };
  p.stdout.on('data', feed); p.stderr.on('data', feed);
  const timer = setTimeout(() => { feed(`\n[test_all] timeout after ${s.timeout} s\n`); try { process.kill(-p.pid, 'SIGKILL'); } catch { p.kill('SIGKILL'); } }, s.timeout * 1000);
  p.on('close', (code) => {
    clearTimeout(timer); out.end();
    const lines = text.split('\n').map((l) => l.trim()).filter(Boolean).reverse();
    resolve({ ok: code === 0, sec: (Date.now() - t0) / 1000, note: (lines.find((l) => /\d+\/\d+/.test(l)) || lines[0] || '').slice(0, 90) });
  });
});

let reused = 0, total = 0; const bad = [];
for (const s of picked) {
  const h = hashOf(s);
  if (argv.includes('--changed') && h && cache[s.name] === h) { reused++; console.log(`SKIP  ${s.name.padEnd(24)} unchanged since its last green run`); continue; }
  const r = await run(s); total += r.sec;
  console.log(`${r.ok ? 'PASS' : 'FAIL'}  ${s.name.padEnd(24)} ${r.sec.toFixed(1).padStart(6)} s  ${r.note}`);
  if (r.ok && h) cache[s.name] = h; else delete cache[s.name];
  if (!r.ok) bad.push(s.name);
}
fs.writeFileSync(CACHE, JSON.stringify(cache));
console.log(`\n${bad.length ? 'FAILED' : 'ALL GREEN'}: ${picked.length - reused - bad.length}/${picked.length - reused} suites passed, ${reused} reused, ${total.toFixed(0)} s; logs in scratch/logs/`);
for (const n of bad) console.log(`  see scratch/logs/${n}.log`);
process.exit(bad.length ? 1 : 0);
```

`--changed` reuses a green result only for a suite that declares `deps=`, and only while the sha1 of its file and of every dep is unchanged. A suite without `deps=` always runs. A wrong or incomplete `deps=` gives a false green, so T3 never uses it.

### Parallel jobs (`--jobs N`, measured on Studio Core)

The browser suites mostly wait for the page: during `networks-adapters` the 2-core box was about 80 % idle (load average about 0.9). So a small worker pool helps without more cores. In the Core runner: build suite first and alone, then N workers pull from the queue, sorted longest first (slow suites, then by timeout) so the slow suite overlaps the many short ones; print wall time and the sum of suite time. Replace the serial `for (const s of picked)` loop with a pool like this (cache handling stays as above):

```js
const jobs = Math.max(1, +((opt('jobs') || ['1'])[0]) || 1);
const queue = [...picked].sort((a, b) => (b.slow ? 1 : 0) - (a.slow ? 1 : 0) || b.timeout - a.timeout);
let next = 0;
await Promise.all(Array.from({ length: jobs }, async () => {
  while (next < queue.length) { const s = queue[next++]; /* run(s), print, update cache, collect failures */ }
}));
```

Requirements: every suite writes only its own `scratch/logs/<name>*` files, servers listen on port 0, and nothing shares a fixed temp directory. Result on the Core, 18 suites (release excluded): 466 s serial, 409 s with `--jobs 2` in file order, 286 s with `--jobs 2` longest first, all green. The floor is the longest suite (`export-e2e`, about 280 s). Use 2 jobs on 2 cores; a third was not measured.

```bash
#!/usr/bin/env bash
# tools/heavy.sh - FIFO lane for CPU-heavy jobs: at most $HEAVY_SLOTS (default 2) run at once, in the order they asked.
# usage: tools/heavy.sh <command...>    exit code = the command's; 99 when it waited longer than $HEAVY_MAXWAIT s (default 3600)
Q=${HEAVY_DIR:-/tmp/heavy-queue}; N=${HEAVY_SLOTS:-2}; MAXW=${HEAVY_MAXWAIT:-3600}
mkdir -p "$Q"
T="$Q/$(date +%s%N)-$$"; : > "$T"
trap 'rm -f "$T"' EXIT
start=$SECONDS
while :; do
  for f in "$Q"/*; do [ -e "$f" ] && ! kill -0 "${f##*-}" 2>/dev/null && rm -f "$f"; done   # tickets of dead jobs
  pos=1; for f in "$Q"/*; do [ "$f" = "$T" ] && break; pos=$((pos+1)); done
  [ "$pos" -le "$N" ] && break
  [ $((SECONDS-start)) -gt "$MAXW" ] && { echo "heavy.sh: waited more than ${MAXW}s" >&2; exit 99; }
  sleep 1
done
"$@"
```

Rules of the lane. Only jobs that need real CPU enter it: Chromium suites, bulk exports, production builds, `release.mjs`. Anything that takes seconds on an idle box runs outside it. In the reference build the first lane polled for a free slot every 3 s, so waiters got slots in random order, and everything queued in it: `build --fast` costs 1.5 s idle, yet its 44 calls through the lane took 21.2 min in total (median 4 s, but three calls waited 403, 302 and 249 s), and three `export-cli` calls took 8.5 min (305 s, 198 s and a few seconds; the median export call through the lane took 3.3 s). When one job needs several steps, chain them in one `tools/heavy.sh bash steps.sh` so the queue is entered once. Never `pkill -f` with a pattern that matches your own shell. A hand-off takes up to 1 s (the poll interval), which is why seconds-long jobs stay outside. The FIFO script was tested with 6 jobs on 2 slots: they started in submission order, never more than 2 ran at once, the command's exit code passed through, and the ticket of a killed waiter was dropped.

## 4. What the suites cover (generic = reuse, per game = rewrite with the same shape)

| family | reference suites | reuse | guards |
|---|---|---|---|
| oracle and data | `level_io`, `level_geometry` (wall colliders against Unity's baked data, 830/830), `models`, `assets` | per game | the conversion equals what Unity stored |
| pure logic | `sim_*`, `machines_*`, `balance_*`, `gen_*`, `level_ops`, `inspector_validate`, `viewport_*` | per game | rules, determinism (digest), edits and undo |
| contracts | `adapter` (GameAdapter conformance, mock and real game), `strings` (vi/en parity, dead keys), `build` (production build twice identical) | generic | seams, i18n, reproducible bytes |
| exporter | `export-unit`, `networks-static`, `networks-adapters`, `networks-entry`, `export-e2e`, `export-real-e2e`, `export_size`, `publish` | generic, real-game flows per game | network rules, CTA, lifecycle, size on each network's own basis, only allowed requests |
| editor UI | `viewport-studio`, `inspector_ui`, `workspace_ui`, `publish-ui`, `balance_ui`, `gen_ui`, `shell-dev`, `ux-audit-quick` (one size; the full `tools/ux_audit.mjs` runs 4 desktop sizes plus the exported playable at 390x844 touch) | generic through `openStudio` | real mouse and keyboard flows, layouts, console clean, translation, contrast, focus |
| render | `regress-editor`, `regress-game` (pixel hashes), `perf-game`, `studio-renderer`, `webgl-smoke` | generic | a renderer change shows up as a hash change |
| release | `release` (77 checks), `tools/release.mjs` | generic | shipping tree, deterministic bytes, rebuild proof |

Studio Core keeps these generic suites: adapter, build, publish, release, rng, strings, shell-dev, studio-renderer, webgl-smoke, publish-ui, networks-static, networks-adapters, networks-entry, export-unit, export-e2e, perf-game, regress-editor, regress-game. When a Core suite has a reference-sized threshold (zip limit, "files > 500", stage count, row count), derive it from `data/` instead.

## 5. Browser tests that survive software GL and load

- Flags: `--use-gl=angle --use-angle=swiftshader --enable-unsafe-swiftshader --ignore-gpu-blocklist --autoplay-policy=no-user-gesture-required` through one helper (`tools/browser.mjs`: `launch`, `newPage`); `openStudio({file, w, h, level})` returns `{ev, shot, settle, errors, close}` and waits for `window.__studio.ready`; an exported ad exposes `window.__playable`.
- Software GL is slow: the stage-1 playable ran 5.3 to 6.3 fps at 1280x720, 7.8 to 9.6 at 960x540, 13.6 to 16.0 at 640x360 and 17.1 to 18.9 at 480x270 on an idle box (two runs of a micro-benchmark that counts animation frames for 6 s, so expect about 15 % noise). Never drive the game in real time: step the sim by hand and wait on frame counters.
- Pause the ad before scripted presses. The `redirects` flow of `export_real_e2e` failed under load because the forced economy won the stage about one sim-second after the first tap, before the flow paused the ad, and the stage-complete popup then held the end card back. The fix was in the test: pause first, then assert that the attempt still runs (190/190 under load 5 afterwards).
- When a browser test fails only under load, dump the page state first (phase, timers, the recent events) before suspecting the code, and reproduce under three busy loops (`node -e "for(;;);"` x3 in the background, load about 5).
- Record `console.error` and page errors per page and assert zero; record every request and fail on anything except the profile's own SDK tags; serve adapter tests from a fake https origin.
- Start from a fresh, reproducible sim state; seed `Math.random` in two streams (three.js draws UUIDs from it).
- A test that writes screenshots is not finished until someone opened them (Read the PNG). A pass proves the property you wrote, not that it looks right.
- Mocks are written from the networks' documents (mraid2 and 3, applovin, liftoff, ironsource, mintegral, vungle, meta, google, tiktok, none) plus hostile containers (nothing may throw). Every report says "mocks only".

## 6. Speed rules (measured unless marked)

1. Run the tier that matches the change; the full run once per release.
2. Keep the lane FIFO and heavy-only (section 3).
3. Do not poll with `sleep` while independent work exists: 519 Bash calls of the 22 agents contained a `sleep` and took 7.2 h (50 s on average) of the 37.3 active agent-hours. Start the job in the background, write the docs or the converge, poll once.
4. Keep one variant per tier: `export_size_quick` (34 s) is a subset of `export_size` (88 s) and both ran in the full run.
5. Smaller viewports were tried on two real suites: `timecap_browser` 14.5 s to 12.9 s, `adpacing_browser` 29.3 s to 21.8 s (2 fewer checks). Only 11 to 26 %, so it is not a lever worth the layout risk.
6. Load multiplies run time: regenerating the ad table takes 25 to 30 min on an idle box and took 1.5 to 2 h at the load of round 3 (`docs/RELEASE.md`), and one `build --fast` queued 403 s. Fewer agents with browser or export work at once helps more than any test tweak.
7. Run suites in parallel when they wait more than they compute: `--jobs 2` took the Studio Core run from 466 s to 286 s on 2 cores (section 3). Check the idle share first (`top` during a browser suite); do not assume 2 cores means serial. More cores cannot be requested from inside a cloud session or the desktop VM (both had 2), so software parallelism is the available lever. CPU is a small part of a long build: most of it is agent time, so this saves minutes, not hours (estimate).

## 7. Release gate (`tools/release.mjs`)

- `check [--strict]`: allow-list of the shipping tree (`build data docs pipeline specs src tools` plus `package.json`, lock file, README, NOTES; the Core adds `studio.config.json`); forbidden anywhere: `*.jks`, `*.keystore`, `google-services.json`, `GoogleService-Info.plist`, `.env*`, key material, logs, temp files, OS metadata, symlinks, non-portable names, files over 20 MB. Warnings: features missing spec/plan/tasks/converge (each at least 200 bytes), board rows out of sync, and generated data older than the sim (`generated-data`); `--strict` makes warnings fail and is the delivery setting.
- `build`: two production builds, equal sha256, at most 8 MB. `samples`: real exports (generic playables, stage 1 on every profile, a size table). `source`: deterministic zip, built twice and compared. `proof`: unzip, `npm ci`, build, same sha256 (with `--reuse-node-modules` it is not a clean install: say so). `manifest`: sha256 of every file plus the verification results. A fingerprint of the tree says "NOT PROVEN" when someone edited during the build: release when nobody edits.
- After editing `package.json` regenerate the lock file (`npm install --package-lock-only`) and check `npm ci --dry-run`; a stale lock breaks `proof`.
- Delivery through the device bridge: batches of at most 50 files (the 78 files of the reference went in three calls), each file at most 20 MB, `expectedMtimeMs` set; compare sha256 on the device with `MANIFEST.json`. The bridge adds a C2PA chunk (+5,770 B) to every PNG it writes, so PNGs differ from the manifest: rewrite them on the device from the source zip.

## 8. Porting to another game

1. Start from `playable-studio-kit`; run the `core` tier against `games/mock` before adding the real game.
2. Point GamePack conformance at the new pack. Core/export/editor suites must pass without edits under `kit/` or `studio/`.
3. Put source oracles, simulation rules and game UI flows in the `game` tier, using `<game>_<feature>_test.mjs`. Mark long suites `slow` and Chromium suites `browser`.
4. Hash `kit/` and `studio/` before and after integration. A changed hash is a boundary failure, not a test update opportunity.
5. Declare `deps=` only when the dependency list is complete. T3 never uses cached `--changed` results.

## 9. Limits

Chromium only, software GL, nothing run on Windows; the network mocks are not real containers; the timing numbers come from an idle 2-core box; `--tier` and `--changed` are new and untested on the full suite; `--jobs` was measured only on the 18-suite Studio Core, not on the 90-suite reference.

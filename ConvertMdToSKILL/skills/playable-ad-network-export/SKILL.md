---
name: "playable-ad-network-export"
description: "Design, build and verify HTML5 playable-ad export for ad networks (AppLovin, Unity Ads, ironSource, Mintegral, Vungle/Liftoff, Meta, Google, TikTok/Pangle, Moloco, InMobi, MRAID). Use for xuất playable ad, đóng gói playable, CTA/SDK adapter, giới hạn dung lượng, validator."
---

# Playable-ad export for many ad networks

Turn a web game (Three.js or any canvas / WebGL runtime) into store-ready playable ads for many networks from ONE runtime. This is the exporter half of the `unity-to-playable-ad-tool` workflow, and it works for any web game.

When used with `playable-studio-kit`, receive the runtime, settings, assets and injected global from the active GamePack. Use `pack.globalName` (normally `__PLAYABLE_GAME__`) and `pack.export`; never add a game name, component type or direct `games/*` import to exporter/core code. Only `entries/*` may compose a game with the exporter.

The network facts below are a snapshot dated 2026-10-02 from a shipped project. Networks change their specs, so before promising anything re-check the networks that matter with WebSearch / WebFetch, and never claim that a network accepts the file unless it ran in that network's own preview tool (section 8).

## 1. Design: one runtime, profile = data, adapter = code

- The same runtime serves every network and the editor's playtest. A network is (a) a **profile**: pure data telling the exporter what goes in the file (html or zip, file names, size limit and how the network measures it, head / pre-script / body markup, extra files, allowed external URLs, forbidden and required strings, confidence, sources), and (b) an **adapter**: runtime code that talks to the network's SDK (handshake, lifecycle calls, CTA, viewability, audio).
- Why: per-network forks of a game drift apart, and the networks differ in packaging and a handful of API calls, not in gameplay.
- Standalone must always work. When no host SDK shows up within a short wait, the gate opens and the CTA falls back to `window.open(url)`. Every wait is bounded (host object 1.5 s, a host that never answers 6 s, viewability 4 s) so a preview tool that never calls back cannot hang the ad.
- Make the exporter isomorphic: no Node APIs in the export, playable-entry and asset-bank code, so the same code runs in the editor's Export dialog (browser) and in a CLI or CI job (Node). Keep the Node-only bank loader in its own file, out of the browser bundle.
- An adapter never throws, never touches the network, uses no storage and no eval; every host call is wrapped and recorded in a ring buffer that the tests read.
- Adapter API worth copying: `sdkReady` (promise), `ready()`, `gate()` (bounded wait for SDK ready and viewable), `start()`, `end()`, `cta(source)` returning whether a call was made, `isViewable()` / `onViewable()`, `onAudio()`, `destroy()`, and a live `info` object (sdk state, calls, counts, policy).
- CTA rules: pick the store URL from the `ad` config by platform (config option, else user agent; iPadOS = Mac UA + touch points). A CTA requested before the SDK answered is queued and sent when it does. If the SDK call is missing or throws, fall back to `window.open`. Double-tap throttling (about 400 ms) belongs to the entry, not the adapter. Sources that are not a tap (`auto`, `timer`, `interactions`, `end`, `forced`, `redirect`) are 'automatic' and are refused on networks that forbid redirects.

## 2. Anatomy of an export

```
DOCTYPE, html lang, head: charset, viewport, title,
  network head markup (mraid.js tag, exitapi.js, orientation meta, DAPI bootstrap, globalThis shim)
  style: page reset + CSS-only loading spinner (painted before anything else parses)
body: #app with the loading shell
  network pre-script (code that must exist BEFORE the runtime: Mintegral gameStart/gameClose, Vungle postMessage literals, TikTok SDK tag)
  config script: window.__PLAYABLE__ = { settings, ad, build info }
  asset pack: deflate zip as base64 (or base85) in a script tag of type application/octet-stream
  runtime: one minified IIFE (entry + adapters + game)
  network body-end markup
```

The exporter returns the files plus a report: ok flag (false means do not ship), measured size against the limit on the network's own basis, errors / warnings / info with STABLE codes (the editor translates by code), a per-part size breakdown (shell, config, asset pack, runtime) and the biggest assets. Fatal input problems (unknown network, missing data, a level without spawn or finish) throw before a file exists; problems found in the finished file never throw, they set `ok: false`.

Zip networks get the same html as `index.html` (or the profile's main path) plus the profile's extra files (for example TikTok's `config.json`) in a zip named by the profile; `{name}` is the sanitised export name (Mintegral zip accepts only letters, digits and underscore).

Hygiene rules for the produced file:

- Pure ASCII (non-ASCII as `&#x..;` entities in markup and unicode escapes in script text) so the page reads right even if a webview ignores the charset, and byte-identical output for identical input (fixed zip mtimes, stable ordering). Determinism makes size tables and regressions trustworthy.
- No `http(s)://` string except the network's mandatory SDK tags (the profile's allow-list). Scan the produced file, and make the browser test record every request and fail on any other.
- Scan for forbidden APIs: `localStorage`, `eval`, `XMLHttpRequest`, assignments to `location`, `window.open` outside the CTA, plus each profile's own forbidden strings. Defuse library text that scanners misread: strip the scheme from documentation URLs in comments, rewrite GLSL `layout(location = 0)` as `layout(location/**/= 0)` (TikTok rejects `location =`). Inert URL strings inside three.js may still be flagged by Google's validator; report them as warnings.
- Snippets that live in the page head or pre-script are ES5 and ASCII. Put a `globalThis` shim in every head (legacy runtimes, for example Vungle's, lack it).
- The asset pack is exactly the dependency set of the level (section 6), stored in a non-JavaScript script tag so the engine need not scan a giant string literal. It is unpacked at run time and served through `blob:` URLs; offer a `data:` URL mode for webviews that block blob.

## 3. The `ad` config

Standard keys: `storeUrls {ios, android, default}`, `orientation` (auto / portrait / landscape), `autoCtaAfterSeconds`, `ctaOnFirstEnd`, `ctaOnEndDelay`, `maxInteractionsBeforeCta`, `ctaThrottleMs`, `poster` (data URL behind the spinner; shrink to 960 px and about 150 KB), `title`, `lang`, plus per-network overrides looked up as `ad[networkId]`, then `ad.extra[networkId]`, then the strategy id, then `ad` itself. Provide escape hatches per network (`headHtml`, `preScriptJs`, `bodyEndHtml`) for whatever only the network's own test tool can tell you. A `forceAutoCta` override exists for experiments only.

## 4. Network cheat-sheet (spec date 2026-10-02, re-verify)

Sizes are decimal MB (5 MB = 5,000,000 bytes), the stricter reading. `limit basis` says what the network measures.

| id | output | CTA call | limit (basis) | confidence | gotchas |
|---|---|---|---|---|---|
| generic | html | `window.open` | 5 MB (file) | high | the only profile where automatic redirects are allowed |
| mraid | html | `mraid.open(url)` | 5 MB (file) | high | IAB reference host; methods unusable while state is `loading`; `mraid.js` tag |
| applovin | html (`index.html`) | `mraid.open` plus ALPlayableAnalytics events | 5 MB (file) | high | NO DOM access before the MRAID ready event; events LOADING, LOADED, DISPLAYED, CHALLENGE_STARTED, CHALLENGE_PASS_25/50/75, SOLVED or FAILED, ENDCARD_SHOWN, CTA_CLICKED |
| unity | html (`index.html`) | `mraid.open` | 5 MB (file) | high | wait for `viewableChange` before running |
| ironsource | html | `dapi.openStoreUrl` or `mraid.open` | 5 MB, advisory 4 MB | LOW | DAPI names only from open-source code; the Exchange page wants autoplay |
| mintegral | html | `window.install()` | 5 MB (file) | medium | page must define `gameStart()` and `gameClose()`; SDK provides `gameReady`, `gameEnd`, `install`; send `gameEnd` once, and before `install` if the user taps early |
| mintegral_zip | zip `{name}/{name}.html` | `window.install()` | 5 MB (zip) | LOW | three conflicting layout conventions, none official |
| vungle | zip, flat `index.html` | `parent.postMessage('download','*')` | 5 MB (sum of unzipped files) | medium | the literal text must exist in the page (the verifier greps); send `complete` once; no `location.reload`; `vw` / `vh` warned |
| liftoff | html | `Liftoff.open()` or `mraid.open` | 5 MB, advisory 700 KB to 1 MB | medium | our exports exceed the advisory; no audio on load; 50 x 50 px top corners may be covered |
| facebook | zip `index.html` | `FbPlayableAd.onCTAClick()` | 5 MB (sum of files) | LOW | Meta's page unreadable (robots.txt) |
| facebook_html | html | `FbPlayableAd.onCTAClick()` | 2 MB (file) | LOW | a 1.56 MB export is 78 % of the limit |
| google | zip `index.html`, at most 512 files | `ExitApi.exit()` | 5 MB (zip) | high | literal exitapi.js tag in head (not injected), `ad.orientation` meta, DOCTYPE, no iframes |
| tiktok | zip `index.html` plus `config.json` | `window.openAppStore()` | 5 MB (zip) | medium | SDK script tag at the bottom of body and before your JS; `config.json` with `playable_orientation` |
| moloco | html (not zipped) | `FbPlayableAd.onCTAClick()` | 5 MB (file) | high | forbids the strings `XMLHttpRequest` and `mraid.js` anywhere |
| inmobi | html (`index.html`) | `mraid.open` | 5 MB (file) | medium | its page contradicts itself about `mraid.js`; forbids `XMLHttpRequest` |

Networks without a profile in the reference project: Snapchat, Pinterest, Chartboost, Smadex, Kayzen, Tapjoy, myTarget, Tencent, Kwai and others had no official readable page or contradictory sources. Use `mraid` for an MRAID host and `generic` for a host that only wants a file, and say so.

## 5. Findings that change the design

1. Some networks require literal tags or strings in the page (Google exitapi.js, TikTok SDK tag and `config.json`, Vungle's postMessage text, Mintegral's globals). Emit them from the profile and verify them in the produced file.
2. AppLovin forbids touching the DOM before the MRAID ready event. Make the entry await the adapter's `sdkReady` before it touches `document`, and prove it with a DOM spy on a real export (section 7).
3. Automatic store redirects are forbidden almost everywhere (AppLovin, Unity, Vungle, TikTok, Moloco, Liftoff, InMobi, ironSource Exchange). Refuse automatic CTA sources there and report a finding; keep auto-CTA options for `generic` only.
4. The size limit is measured differently per network (the file, the zip, the sum of unzipped files). Store the basis in the profile and measure that.
5. Keep the HUD out of the two top corners (about 50 x 50 px): AppLovin, ironSource, Vungle and Liftoff draw their own close button or timer there.
6. Audio: unlock on the first gesture and pause the audio context when the ad is hidden or closed (AppLovin and Liftoff require it).
7. Runtime baselines: the runtime needs WebGL2 and ES2019. Some networks print much older device baselines, and third parties claim ES5 only for Mintegral, Vungle and Pangle. Unverifiable without their tools: keep an error boundary that shows an overlay with a working install button.
8. Mintegral lifecycle (from open-source code, not an official page): the playable is paused until the SDK calls `gameStart()` after `gameReady()`. Bound the wait (4 s) so a preview that never calls it cannot hang the ad.

## 6. Size, assets and the runtime bundle

- Collect assets by exact dependency: sprites the world draws, models of the actors on this level, only the animation clips they play, the sounds the level can raise, HUD sprites and font, and the JSON documents pruned to the used ids (ids intact so the sim still resolves them). Prove it by instrumentation: run a recording asset bank over a bot playthrough against the COMPLETE data folder and assert recorded is a subset of collected (complete) and collected a subset of recorded (minimal).
- Slim the engine: tree-shake three.js by identifier through a generated barrel (the reference runtime used 52 of 444 exports; 830 KB minified, ES2019), strip disabled parallax layers, minify JSON.
- Levers if a limit binds, in order of cost: prune more, base85 instead of base64 (about -3 %), deflate the runtime behind a tiny inflate stub (about -32 % on html networks, nothing in zips; no network confirmed it accepts a script created at run time, so default off and report a warning), then texture downscaling, audio re-encoding, model compression (not needed on the reference; hard limits were never close).
- Reference numbers: about 1.5-1.7 MB html and 0.78 MB zip per level against 5 MB limits; Meta's single html at 2 MB leaves 17-25 %; Liftoff's advisory is exceeded.

## 7. Verification tiers (state which tier was reached)

1. Static: profile shape, aliases, head and pre-script snippets are ES5 and ASCII, no forbidden strings in the bundle, adapter literals present, `checkAdConfig` and `validateOutput` findings. Seconds.
2. Adapter vs mocks: Playwright serves the page exactly as the exporter builds it (profile head, pre-script, bundled adapter) from a fake https origin, framed in a host page where the network's container is the parent window (Vungle, ironSource DAPI), against container mocks written from the documentation (mraid2, mraid3, applovin, liftoff, ironsource variants, mintegral, vungle, meta, google, tiktok, none). Cover: each documented CTA exactly once with the right arguments per platform UA, the MRAID state machine, late hosts, hostile containers (nothing may throw), event order, queueing of early CTAs, automatic-redirect refusal, page visibility, `destroy()`, no outgoing request except the profile's own SDK scripts. The reference ran 87 scenarios (581 checks) in about 4 minutes.
3. Export end to end: real exporter plus built runtime in Chromium for every profile and several levels; boot, lifecycle, CTA, pause, redirect rules, size variants, request recording; plus a DOM spy for the AppLovin rule. Software WebGL runs at about 1 fps, so step the sim by hand and wait on frame counters.
4. The network's own preview tool. Only this tier proves acceptance. It is manual and belongs to the user.

## 8. Reporting honestly

- Say what was verified (tiers 1-3 against mocks written from documents) and what was not (any real network container). List the low-confidence profiles by name and the preview tool to use for each: AppLovin Playable Preview, Unity Ad Testing app, Vungle Creative Verifier, Mindworks / Mintegral preview, the Google Ads upload dialog, TikTok Ads Manager preview, Meta Ads Manager Playable Preview.
- Items the user must ask the networks' account managers: Liftoff size allowance and `START_MUTED`, InMobi `mraid.js` in a playable, ironSource DAPI vs MRAID and autoplay, Mintegral zip layout, TikTok SDK URL per region.
- State open advisories (Liftoff 1 MB exceeded, Meta HTML at 78 % of 2 MB, `compressRuntime` unconfirmed) and the spec date, so the reader knows how old the facts are.

## 9. Research method (how the profiles were built)

- Use WebSearch and WebFetch. WebFetch returns a summary written by a smaller model, not the raw page: ask for verbatim text, re-ask with different prompts for the lines that matter, and check quotations before they go into a profile.
- If a page cannot be fetched (robots.txt, script-rendered shell), do not work around the block. Mark the profile `confidence: low`, the source `official-unreadable`, and start the note with LOW CONFIDENCE. Fill the gap only from open-source production code or third-party documentation, flagged as such.
- Record `sources[]` for every number: url, kind (official, official-unreadable, secondary, code), date checked, what it supports, a quote. Secondary sources disagree with official pages often enough that none is used alone for a number; when sources conflict follow the official page and note what the others claim.
- The npm registry is a good source of verbatim protocol code: the MIT-licensed `@smoud/playable-sdk` and `@smoud/playable-scripts` implement most of these protocols in production (ironSource DAPI bootstrap, Mintegral, Vungle, Google, TikTok, Meta, MRAID). Copy nothing without the licence notice; the reference copied only the DAPI bootstrap string and credited it.

## 10. Adding a network

1. Profile: id, name, group, output, file naming or zip layout, `maxBytes` and `limitBasis`, adapter strategy id, CTA description, `specChecked`, rules (autoRedirect, forbid, require), head / pre-script / extra files, options, notes, sources with kinds and quotes, preview tools. Add aliases.
2. Adapter: a strategy with `init`, `ready`, `gate`, `start`, `end`, `cta` (return false to let the shared `window.open` fallback run). If the network bans DOM access before ready, set the flag in BOTH the profile rules and the adapter, and extend the DOM-spy test. Keep the bundle free of the forbidden strings.
3. Mock: a host that follows the documentation and records calls; add scenarios for the CTA row and each documented lifecycle call; give the exporter's end-to-end test the same host.
4. Docs: a section with the quotes, the implemented behaviour, open questions, and a row in the checklist table (spec found, limit, file type, CTA, lifecycle, how verified, what needs a manual check).

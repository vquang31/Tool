# Data pack spec (Stage 0 input)

Reference implementation: this repo's `data/` (produced by `npm run data:export`, documented in `docs/DATA.md`). The pack is the ONLY game-specific input the studio kit needs besides the gameplay code.

```
data/
  pack.json          { schema:"game-data-pack-1", game:{id,name}, units:{length:"m",time:"s",up:"y"} }
  config.json        { schema, units, source?, ...constants/rules }   (numbers the sim/renderer read)
  actors.json        actor/entity definitions (id -> size, speed, colours, model ref, ...)
  audio.json         { sounds:{ id:{file,bytes,used,orig?} } }  files in audio/
  ui.json            { sprites:{ id:{file,bytes,used,orig?} } } files in ui/
  sprites.json       { sprites:{ ... } }                        files in sprites/
  models/models.json { models:{ id:{file,bytes,used,...} } }    files in models/ (SBM1 binary)
  report.json        optional extraction report
```

Rules (enforced by `scripts/check-data-pack.mjs`):
1. `file` is relative to its folder, never absolute, never `..`.
2. `bytes` equals the real size.
3. `used:boolean` on every entry; unused assets are not shipped by the exporter.
4. No code files, no level data in the pack.
5. `orig`/`source` fields are provenance only and must not be absolute machine paths (warning).
6. Ids unique per manifest, kebab/snake case.
7. Every asset in a folder is claimed by a manifest (orphans warn).

Legacy: this repo's `data/` has no `pack.json` and `config.json.source` is an absolute path; the validator passes with 2 warnings. Add `pack.json` before using it as a template.

Units are stated once in `pack.json`; the kit never converts units.

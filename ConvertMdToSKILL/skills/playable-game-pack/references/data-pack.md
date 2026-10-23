# DataPack

Required header and constants:

```text
data/
  pack.json          schema, game id/name, units and axes
  config.json        rules and constants consumed by sim/renderer
  actors.json        entity definitions
  audio.json         sound manifest; files under audio/
  ui.json            UI manifest; files under ui/
  sprites.json       sprite manifest; files under sprites/
  models/models.json model manifest; files under models/
```

Every asset record has a unique ID, a relative non-escaping `file`, exact `bytes`, and `used:boolean`. `source` and `orig` are provenance only and may not expose absolute machine paths. The pack contains no JavaScript/TypeScript and no authored levels. Declare units once; the core does not guess or convert them.

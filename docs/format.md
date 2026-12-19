# Character format

Every character is one folder, `characters/<id>/`, holding:

- its files (art, scripts, models, voice samples), byte for byte as they ship;
- `manifest.json`, which names every file with its size and SHA-256;
- its notice (`NOTICE.md`), which credits the source and states the terms.

Nothing else may be in the folder: `scripts/characters.py check` refuses an
unlisted file. The top-level `characters.json` indexes every manifest.

Art (`*.png`, `*.vrm`) is in Git LFS. Manifests, scripts, notices and voice
samples are plain Git, so CI checks every hash without LFS: an LFS file's size
and SHA-256 are in its pointer (`oid sha256:…`, `size …`).

## manifest.json (schema 1)

This generalises portos-desktop's character pack definition (`character.json`
format 1, kind `script`) to every kind of character Port OS shows.

```json
{
  "schema": 1,
  "id": "claudia",
  "name": "Claudia",
  "about": "Sharp and a little mischievous. Watches your work so you don't have to.",
  "kind": "script",
  "entry": "character.js",
  "files": [
    { "path": "character.json", "bytes": 1486, "sha256": "8702c1…", "role": "definition" },
    { "path": "character.js", "bytes": 230452, "sha256": "73295e…", "role": "script" },
    { "path": "portrait.png", "bytes": 2006615, "sha256": "e6aa71…", "role": "art" },
    { "path": "line-1.webm", "bytes": 16881, "sha256": "90cb71…", "role": "voice-line", "license": "Apache-2.0" }
  ],
  "framing": { "width": 1122, "height": 1402, "crop": { "x": 180, "y": 20, "width": 760, "height": 1013 }, "framing": { "chin": 0.48, "bottom": 1 } },
  "states": { "idle": "Idling", "speaking": "Speaking" },
  "gestures": { "wave": "Wave" },
  "voice": { "id": "vale", "lines": [ { "text": "Hi, I'm Claudia.", "file": "line-1.webm" } ] },
  "license": {
    "id": "LicenseRef-Claudia-Art",
    "redistribution": "port-os-only",
    "notice": "NOTICE.md",
    "summary": "…"
  },
  "source": {
    "url": "https://claudia.gallery",
    "credit": "anabology",
    "imported_from": { "repository": "portpowered/wifedive", "commit": "a2f519e8…", "path": "assets/agents/claudia" }
  }
}
```

| Field | Required | Meaning |
|---|---|---|
| `schema` | yes | `1`. |
| `id` | yes | The folder name: `[a-z][a-z0-9-]*`, at most 40 characters. Stable across releases. |
| `name` | yes | The display name. The notice has a `## <name>` section. |
| `about` | no | One line for a character picker. |
| `kind` | yes | `script`, `vrm`, `portrait` or `pack` (below). |
| `entry` | yes | The file a product loads first; its role is fixed by the kind. |
| `files` | yes | Every file: `path` (relative, `/`-separated), `bytes`, `sha256` (lowercase hex), `role`, optional `license` (SPDX) when the file's terms differ from `license.id`. |
| `framing` | no | How to frame the character on a stage. For `script`, the pack's `frame` (portrait size, crop, chin and bottom lines). |
| `states` | no | The product's state names (idle, asleep, waking, listening, thinking, speaking, error, setup) mapped to the character's animation names. |
| `gestures` | no | The product's gesture names (happy, wave, nod, …) mapped to animation names. |
| `vrm` | `vrm` only | `spec` (VRM version), `title` (the model's own title) and `expressions` (its blend-shape presets, for lip sync and faces). |
| `voice` | no | `id`: the realtime voice the character speaks with. `lines`: sample lines, each with its recording (`file`, role `voice-line`) when there is one. |
| `license` | yes | `id`: SPDX expression for the folder (a `LicenseRef-…` for custom terms). `redistribution`: `open` (the licence allows any use) or `port-os-only` (only inside Port OS products, never on its own). `notice`: the notice file in the folder. `summary`: one line in plain words. |
| `source` | no | Where the character comes from: `url`, `credit`, `license_url`, and `imported_from` (repository, commit and path it was copied from, unchanged). |

### Kinds and roles

| Kind | Entry role | What a product does with it |
|---|---|---|
| `script` | `script` | A canvas character: `character.js` plus its `character.json` definition (role `definition`, portos-desktop format 1), which must agree with the manifest on every asset, the entry, `states`, `gestures` and the voice. |
| `vrm` | `model` | A VRM model played by the product's VRM runtime, using `vrm.expressions`. |
| `portrait` | `art` | A still image with `framing`. |
| `pack` | `pack` | A built pack archive for one product (for example an Echo screen pack, `*.screenpack.tar.gz`) with its `preview` still. |

Roles: `definition`, `script`, `art`, `poster`, `model`, `preview`, `pack`,
`voice-line`. Files with role `art`, `poster`, `model`, `preview` or `pack`
must be in Git LFS, and the notice must name every file except voice samples.

## characters.json (the index)

Generated: `python3 scripts/characters.py index --write`. CI refuses a stale
one.

```json
{
  "schema": 1,
  "characters": [
    {
      "id": "claudia", "name": "Claudia", "kind": "script", "path": "characters/claudia",
      "license": "LicenseRef-Claudia-Art", "redistribution": "port-os-only",
      "manifest": { "bytes": 3205, "sha256": "…" }
    }
  ]
}
```

A release's own `characters.json` (a release asset, see
[consuming.md](consuming.md)) adds `repository`, `version` and `commit`, and to
each character its `archive` (`name`, `bytes`, `sha256`) and its `files`.

## Adding a character

1. Make sure it is redistributable: a licence that allows it (CC0, CC-BY, …)
   or the rights holder's written permission. No model whose terms forbid
   redistribution (for example Hatsune Miku models) ever goes in.
2. Create `characters/<id>/` with the files, unchanged, and a `NOTICE.md` with a
   `## <Name>` section: source, author, terms and every file's name.
3. Write `manifest.json`, run `python3 scripts/characters.py index --write`,
   then `python3 scripts/characters.py check`.
4. Open a pull request; a tag release publishes it.

# Consuming characters

A product never copies a character's files by hand. It pins one release of
this repository (a version and a hash), fetches what it needs at build time,
checks every byte against the pin, and builds the characters into its own
bundle.

## What a release holds

Tag `vX.Y.Z` publishes, on the GitHub release of that tag:

| Asset | What it is |
|---|---|
| `<id>-X.Y.Z.tar.gz` | One archive per character: `<id>/manifest.json`, `<id>/NOTICE.md`, `<id>/LICENSE` (Apache-2.0, for the Port OS parts) and every file the manifest names. Deterministic: sorted, mtime 0, owner 0. |
| `characters.json` | The release index: `repository`, `version`, `commit`, and per character its index entry, its `archive` (`name`, `bytes`, `sha256`) and its `files` (path, bytes, SHA-256, role). |
| `SHA256SUMS` | The SHA-256 of every archive and of `characters.json` (`sha256sum -c` format). |

Download URL: `https://github.com/portpowered/portos-characters/releases/download/vX.Y.Z/<asset>`.

v0.1.0: commit `09ce3b12361007042bfa5987a6fe55e9f8868c1e`, `characters.json`
SHA-256 `bfa024565d202e6c53157405519d845f6b4092cb5ac557df465466014f1c4c88`.

## Pin a release

Keep one pin file in the product's repository, reviewed like code:

```json
{
  "repository": "portpowered/portos-characters",
  "version": "0.1.0",
  "index_sha256": "<SHA-256 of characters.json, from SHA256SUMS>",
  "characters": ["claudia", "vita"]
}
```

The build then:

1. downloads `characters.json` and refuses it unless its SHA-256 is
   `index_sha256`;
2. for each pinned id, downloads the archive the index names and refuses it
   unless its size and SHA-256 match the index;
3. unpacks it and checks every file against `manifest.json` (and the manifest
   against the index), so a bad unpack cannot slip through;
4. builds the files into the product's own bundle (below).

The index is the only hash the product has to keep: it covers every archive,
and every archive's manifest covers every file.

### Pinning single files at a commit

A product that needs only a few files may instead pin a commit and each file's
SHA-256 (portos-echo's `release/claudia.json` does this). Fetch
`https://raw.githubusercontent.com/portpowered/portos-characters/<commit>/characters/<id>/<file>`;
when the response is a Git LFS pointer, fetch
`https://media.githubusercontent.com/media/portpowered/portos-characters/<commit>/characters/<id>/<file>`.
Take the commit from a release's `characters.json` (`commit`) and the hashes
from its `files`, so the pin still names a released state.

## Build characters into a bundle

Use the manifest, not file names, to decide what to ship:

| Kind | Ship | Play with |
|---|---|---|
| `script` | `character.json`, the `entry` script, its art (`art`, `poster`) | The product's character pack runtime (portos-desktop `docs/reference/character-pack.md`, interface 1): `states` and `gestures` map the product's names to the character's animations; `framing` places it. |
| `vrm` | The `entry` model | The product's VRM runtime; `vrm.expressions` lists the blend-shape presets for lip sync and faces. |
| `portrait` | The `entry` image | A still with `framing`. |
| `pack` | The pack archive and its `preview` | The product the pack was built for (an Echo screen pack installs as is). |

Voice samples (`voice-line`) are optional: ship them where the product plays
the sample lines (a character picker), and use `voice.id` as the realtime
voice.

## Licences

- Ship each character's `NOTICE.md` in the bundle beside its files, and list
  the character in the product's third-party notices.
- `license.redistribution` `port-os-only` (Claudia): the files may ship only
  inside Port OS products, never on their own, never modified, and never under
  the product's own code licence. Do not describe them as Apache-2.0.
- `open` (the VRoid samples, CC0 1.0): any use; keep the credit anyway.

## Upgrade

Change `version` and `index_sha256` in the pin, read the release's changes to
the manifests you use (`git diff vOLD vNEW -- characters/<id>`), rebuild.

## Proposed follow-ups in the products

These are proposals; nothing in the products changes until their own pull
requests land.

### portos-echo

- `release/claudia.json` (the Claudia screen pack's pin, in progress): point it
  here. A one-file change; every other hash stays, since her files are
  unchanged:

  | Field | v0.1.0 value |
  |---|---|
  | `repository` | `portpowered/portos-characters` |
  | `commit` | `09ce3b12361007042bfa5987a6fe55e9f8868c1e` (v0.1.0) |
  | `directory` | `characters/claudia` |
  | `notice` | `characters/claudia/NOTICE.md` |
  | `files."NOTICE.md"` | `acba0ce6ccd7ccfe71b42dc021c484c0064e1e37fbb1a09012f58a3b73d58b20` |
 Her notice
  keeps a `## Claudia` section (ending at the next `## ` heading) that names
  anabology, which `scripts/package_packs.py` extracts.
- Later: one pin file in the shape above for every character Echo ships, and
  VRM characters (Vita, Shibu, Shino) as Echo screen packs built from it.
- The carried screen packs (dots, grok-bot, meta-muse, portrait-redhair,
  voice-orb) stay in portos-echo for now (see the README).

### portos-desktop (`portpowered/wifedive`)

- Replace `assets/agents/<id>/` (Claudia, Vita, Shibu, Shino: art, models,
  voice samples) and `assets/agents/NOTICE.md` with a pin file and a fetch step
  in `scripts/package.py` that unpacks the pinned archives into
  `agents/<id>/`; keep `assets/agents/agents.json` for product data (and the
  droid, which has no files of its own beyond its voice samples) or generate it
  from the manifests.
- Drop the agents' LFS objects from `.gitattributes` once nothing reads them.
- `scripts/voice_samples.mjs` writes new voice samples here instead.

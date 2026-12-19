# Port OS characters

Every character Port OS shows, in one versioned place: portos-desktop,
portos-echo and later products pin a release of this repository instead of
each copying the art.

| Character | Kind | Files | Licence |
|---|---|---|---|
| [Claudia](characters/claudia/) | `script` (canvas) | `character.json`, `character.js`, `portrait.png`, `poster.png`, voice samples | Art by anabology, with the rights holder's permission, **for Port OS only** ([notice](characters/claudia/NOTICE.md)) |
| [Vita](characters/vita/) | `vrm` | `model.vrm`, voice samples | pixiv VRoid sample, CC0 1.0 ([notice](characters/vita/NOTICE.md)) |
| [Shibu](characters/shibu/) | `vrm` | `model.vrm`, voice samples | pixiv VRoid sample, CC0 1.0 ([notice](characters/shibu/NOTICE.md)) |
| [Shino](characters/shino/) | `vrm` | `model.vrm`, voice samples | pixiv VRoid sample, CC0 1.0 ([notice](characters/shino/NOTICE.md)) |

Each folder holds the character's files unchanged, a `manifest.json` with
every file's size and SHA-256, and its own `NOTICE.md`. `characters.json`
indexes them. Art is in Git LFS (`git lfs pull` for the real files).

- [docs/format.md](docs/format.md): the manifest, the index, adding a character.
- [docs/consuming.md](docs/consuming.md): pinning a release and building
  characters into a product.

## Check and release

```sh
python3 scripts/characters.py check          # manifests, hashes, licences, index (no LFS needed)
python3 -m unittest discover -s tests        # the checker's own tests
python3 scripts/characters.py index --write  # after changing a manifest
```

Python 3.10+, standard library only. Pushing a tag `vX.Y.Z` publishes one
archive per character, `characters.json` and `SHA256SUMS` on the GitHub
release (`.github/workflows/release.yml`).

## What is not here

- **The droid**, the classic Port OS face, is not a character pack: products
  draw it themselves (portos-desktop's fallback eyes), and it has no art.
- **portos-echo's screen packs** (dots, grok-bot, meta-muse, portrait-redhair,
  voice-orb) stay portos-echo-built packs for now. They are Echo screen-pack
  archives (`*.screenpack.tar.gz`) frozen per edition and re-hosted on each
  portos-echo release by its gallery tooling (`release/carried-screenpacks.json`);
  four are rendered by portos-echo's own `scripts/packs/voice/build.py`, and
  portrait-redhair has no source in either repository. Moving them would split
  each from its build. Three are also drawn after other companies' product
  mascots, which needs the owner's decision before they are offered to every
  product. The format has a `pack` kind for when they move.
- **No model that is not redistributable** (for example Hatsune Miku models)
  is ever added.

## Licences

The repository's code, documentation and Port OS's own voice samples are under
the Apache License 2.0 ([LICENSE](LICENSE)). Each character's art is under the
terms in its own `NOTICE.md`; see [NOTICE](NOTICE).

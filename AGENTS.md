# AGENTS.md

- Read docs/format.md before touching a character; every change must pass
  `python3 -B scripts/characters.py check` and
  `python3 -B -m unittest discover -s tests`.
- Never modify a character's art, model or drawing data: files are carried
  byte for byte, and their hashes are in the manifests and notices.
- Never add a model or artwork that is not redistributable, or whose licence
  you cannot settle from its source; ask the owner instead.
- This repository is public: no secrets, serial numbers, account ids or
  personal details.
- Standard library Python only; a new dependency needs the owner's approval.

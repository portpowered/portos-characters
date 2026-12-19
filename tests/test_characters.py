"""Unit tests for scripts/characters.py: small fixtures in temporary folders.

    python3 -B -m unittest discover -s tests
"""

import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("characters", Path(__file__).resolve().parent.parent / "scripts/characters.py")
characters = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(characters)

ART = b"\x89PNG fake art"
SCRIPT = b"// fake script\n"


def entry(path, data, role, **extra):
    return {"path": path, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "role": role, **extra}


class Fixture:
    """A one-character repository (not a Git checkout) in a temporary folder."""

    def __init__(self, root: Path):
        self.root = root
        self.folder = root / "characters/ada"
        self.folder.mkdir(parents=True)
        (root / "LICENSE").write_text("licence text\n")
        (self.folder / "character.js").write_bytes(SCRIPT)
        (self.folder / "portrait.png").write_bytes(ART)
        (self.folder / "NOTICE.md").write_text("# Ada\n\n## Ada\n\n`character.js` and `portrait.png` are CC0.\n")
        self.manifest = {
            "schema": 1, "id": "ada", "name": "Ada", "kind": "script", "entry": "character.js",
            "files": [entry("character.js", SCRIPT, "script"), entry("portrait.png", ART, "art")],
            "states": {"idle": "Idling"},
            "license": {"id": "CC0-1.0", "redistribution": "open", "notice": "NOTICE.md"},
        }
        self.write()

    def write(self):
        (self.folder / "manifest.json").write_text(json.dumps(self.manifest))
        index, problems = characters.build_index(self.root)
        if not problems:
            (self.root / "characters.json").write_text(characters.dump(index))


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fx = Fixture(Path(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def problems(self):
        return "\n".join(characters.check(self.fx.root))

    def test_valid_character_passes(self):
        self.assertEqual(self.problems(), "")

    def test_changed_file_is_refused(self):
        (self.fx.folder / "character.js").write_bytes(b"// changed\n")
        self.assertIn("character.js: size or SHA-256 differ", self.problems())

    def test_lfs_pointer_is_checked_without_lfs(self):
        digest = hashlib.sha256(ART).hexdigest()
        pointer = f"version https://git-lfs.github.com/spec/v1\noid sha256:{digest}\nsize {len(ART)}\n"
        (self.fx.folder / "portrait.png").write_bytes(pointer.encode())
        self.assertEqual(self.problems(), "")
        (self.fx.folder / "portrait.png").write_bytes(pointer.replace(f"size {len(ART)}", "size 1").encode())
        self.assertIn("portrait.png: size or SHA-256 differ", self.problems())

    def test_release_refuses_a_pointer(self):
        digest = hashlib.sha256(ART).hexdigest()
        (self.fx.folder / "portrait.png").write_bytes(f"version https://git-lfs.github.com/spec/v1\noid sha256:{digest}\nsize {len(ART)}\n".encode())
        with self.assertRaisesRegex(characters.Problem, "git lfs pull"):
            characters.release(self.fx.root, "0.1.0", self.fx.root / "dist", "owner/repo", "c0ffee")

    def test_unlisted_file_is_refused(self):
        (self.fx.folder / "extra.png").write_bytes(b"x")
        self.assertIn("files not in the manifest: extra.png", self.problems())

    def test_licence_and_notice_are_required(self):
        self.fx.manifest["license"] = {"id": "CC0-1.0", "redistribution": "open", "notice": "MISSING.md"}
        self.fx.write()
        self.assertIn("license.notice must name a notice file", self.problems())
        self.fx.manifest["license"] = {"id": "not a licence!", "redistribution": "open", "notice": "NOTICE.md"}
        self.fx.write()
        self.assertIn("license.id must be an SPDX expression", self.problems())

    def test_notice_must_name_every_art_file(self):
        (self.fx.folder / "NOTICE.md").write_text("# Ada\n\n## Ada\n\n`character.js` only.\n")
        self.assertIn("NOTICE.md does not name portrait.png", self.problems())

    def test_definition_must_agree_with_manifest(self):
        definition = {"format": 1, "entry": "character.js", "states": {"idle": "Idling"},
                      "assets": [{"path": "portrait.png", "bytes": 1, "sha256": "0" * 64}]}
        data = json.dumps(definition).encode()
        (self.fx.folder / "character.json").write_bytes(data)
        (self.fx.folder / "NOTICE.md").write_text("## Ada\n`character.js` `portrait.png` `character.json`\n")
        self.fx.manifest["files"].append(entry("character.json", data, "definition"))
        self.fx.write()
        self.assertIn("character.json and the manifest disagree on portrait.png", self.problems())

    def test_stale_index_is_refused(self):
        (self.fx.root / "characters.json").write_text("{}\n")
        self.assertIn("characters.json is out of date", self.problems())

    def test_release_is_reproducible_and_verifies(self):
        first, second = self.fx.root / "a", self.fx.root / "b"
        names = characters.release(self.fx.root, "0.1.0", first, "owner/repo", "c0ffee")
        characters.release(self.fx.root, "0.1.0", second, "owner/repo", "c0ffee")
        self.assertEqual(names, ["ada-0.1.0.tar.gz", "characters.json"])
        self.assertEqual((first / "SHA256SUMS").read_text(), (second / "SHA256SUMS").read_text())
        self.assertEqual(characters.verify(first), [])
        (first / "ada-0.1.0.tar.gz").write_bytes(b"tampered")
        self.assertIn("ada-0.1.0.tar.gz: missing or SHA-256 differs", "\n".join(characters.verify(first)))


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""Check, index and release the Port OS characters.

    python3 scripts/characters.py check
        Every character's manifest, files, hashes, licence and notice, and the
        top-level index. Works without Git LFS: an LFS file's size and SHA-256
        are read from its pointer. Exit 1 on any problem.

    python3 scripts/characters.py index --write
        Rewrite the top-level index (characters.json) from the manifests.

    python3 scripts/characters.py release --version 0.1.0 --out dist
        One archive per character, the release index (characters.json) and
        SHA256SUMS. Needs the real files (git lfs pull); refuses a pointer or
        any hash that differs from the manifest.

    python3 scripts/characters.py verify dist
        Every file SHA256SUMS names, and every archive the release index names.

Python 3.10+, standard library only. See docs/format.md.
"""

import argparse
import gzip
import hashlib
import io
import json
import re
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = 1
KINDS = {"script", "vrm", "portrait", "pack"}
ROLES = {"definition", "script", "art", "poster", "model", "preview", "pack", "voice-line"}
# Roles whose bytes are art: these must be in Git LFS.
LFS_ROLES = {"art", "poster", "model", "preview", "pack"}
# The entry's role for each kind.
ENTRY_ROLE = {"script": "script", "vrm": "model", "portrait": "art", "pack": "pack"}
REDISTRIBUTION = {"open", "port-os-only"}
ID = re.compile(r"[a-z][a-z0-9-]{0,39}")
SHA256 = re.compile(r"[0-9a-f]{64}")
# An SPDX expression of ids and LicenseRef-s joined by AND/OR.
LICENSE = re.compile(r"(LicenseRef-[A-Za-z0-9.-]+|[A-Za-z0-9.+-]+)( (AND|OR) (LicenseRef-[A-Za-z0-9.-]+|[A-Za-z0-9.+-]+))*")
LFS_POINTER = b"version https://git-lfs.github.com/spec/v1\n"
OWN_FILES = {"manifest.json"}  # in every character folder besides its files and notice


class Problem(Exception):
    pass


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def lfs_pointer(data: bytes):
    """(size, sha256) from a Git LFS pointer, or None if `data` is not one."""
    if not data.startswith(LFS_POINTER) or len(data) > 1024:
        return None
    fields = dict(line.split(" ", 1) for line in data.decode().splitlines()[1:] if " " in line)
    oid, size = fields.get("oid", ""), fields.get("size", "")
    if not oid.startswith("sha256:") or not SHA256.fullmatch(oid[7:]) or not size.isdigit():
        raise Problem("malformed Git LFS pointer")
    return int(size), oid[7:]


def git(root: Path, *args, binary=False):
    result = subprocess.run(["git", "-C", str(root), *args], capture_output=True)
    if result.returncode != 0:
        return None
    return result.stdout if binary else result.stdout.decode()


def in_git(root: Path) -> bool:
    return (git(root, "rev-parse", "--show-toplevel") or "").strip() != ""


def lfs_tracked(root: Path, relative: str) -> bool:
    out = git(root, "check-attr", "filter", "--", relative) or ""
    return out.strip().endswith(": filter: lfs")


def file_identity(root: Path, relative: str, real: bool, tracked: bool):
    """(size, sha256) of a character file: hashed when the working file is
    real, from its LFS pointer when it is not. `real` refuses pointers. With
    `tracked`, the file must be an LFS pointer in the Git index."""
    path = root / relative
    data = path.read_bytes()
    if tracked:
        blob = git(root, "show", f":{relative}", binary=True)
        if blob is not None and lfs_pointer(blob) is None:
            raise Problem(f"{relative} is committed as a Git blob, not a Git LFS pointer")
    pointer = lfs_pointer(data)
    if pointer is None:
        return len(data), sha256(data)
    if real:
        raise Problem(f"{relative} is a Git LFS pointer; run `git lfs pull` first")
    return pointer


def load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise Problem(f"{path.name}: {error}") from error


def check_manifest(root: Path, folder: Path, real=False) -> dict:
    """The character in `folder`, checked: its manifest, every file's size and
    SHA-256, its licence and notice. Raises Problem with every finding."""
    problems = []
    rel = folder.relative_to(root).as_posix()
    m = load_json(folder / "manifest.json")

    def need(ok, message):
        if not ok:
            problems.append(f"{rel}: {message}")
        return ok

    need(m.get("schema") == SCHEMA, f"schema must be {SCHEMA}")
    need(m.get("id") == folder.name and bool(ID.fullmatch(str(m.get("id")))), "id must be the folder name ([a-z][a-z0-9-]*)")
    need(isinstance(m.get("name"), str) and m.get("name"), "name missing")
    kind = m.get("kind")
    need(kind in KINDS, f"kind must be one of {sorted(KINDS)}")

    files = m.get("files")
    if not need(isinstance(files, list) and files, "files missing"):
        raise Problem("\n".join(problems))
    by_path = {}
    git_repo = in_git(root)
    for entry in files:
        path = entry.get("path", "")
        if not need(isinstance(path, str) and re.fullmatch(r"[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*", path)
                    and ".." not in path.split("/") and path not in OWN_FILES, f"bad file path {path!r}"):
            continue
        need(path not in by_path, f"{path} listed twice")
        by_path[path] = entry
        role = entry.get("role")
        need(role in ROLES, f"{path}: role must be one of {sorted(ROLES)}")
        need(isinstance(entry.get("bytes"), int) and SHA256.fullmatch(str(entry.get("sha256"))), f"{path}: bytes and sha256 required")
        if "license" in entry:
            need(isinstance(entry["license"], str) and LICENSE.fullmatch(entry["license"]), f"{path}: licence is not an SPDX expression")
        if not need((folder / path).is_file(), f"{path} missing"):
            continue
        relative = f"{rel}/{path}"
        tracked = git_repo and lfs_tracked(root, relative)
        if git_repo and role in LFS_ROLES:
            need(tracked, f"{path}: {role} files must be in Git LFS (.gitattributes)")
        try:
            size, digest = file_identity(root, relative, real, tracked)
        except Problem as error:
            need(False, str(error))
            continue
        need(size == entry.get("bytes") and digest == entry.get("sha256"), f"{path}: size or SHA-256 differ from the manifest")

    entry_path = m.get("entry")
    if need(entry_path in by_path, "entry must be one of the files") and kind in ENTRY_ROLE:
        need(by_path[entry_path].get("role") == ENTRY_ROLE[kind], f"a {kind} character's entry has role {ENTRY_ROLE[kind]}")

    licence = m.get("license") or {}
    need(isinstance(licence.get("id"), str) and LICENSE.fullmatch(licence.get("id", "")), "license.id must be an SPDX expression (LicenseRef-… for custom terms)")
    need(licence.get("redistribution") in REDISTRIBUTION, f"license.redistribution must be one of {sorted(REDISTRIBUTION)}")
    notice = licence.get("notice")
    notice_ok = isinstance(notice, str) and "/" not in notice and (folder / notice).is_file()
    if need(notice_ok, "license.notice must name a notice file in the folder"):
        text = (folder / notice).read_text(encoding="utf-8")
        need(f"## {m.get('name')}\n" in text, f"{notice} needs a '## {m.get('name')}' section")
        for path, entry in by_path.items():
            if entry.get("role") != "voice-line":
                need(f"`{path}`" in text or f"/{path}`" in text, f"{notice} does not name {path}")

    unlisted = sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()
                      and p.relative_to(folder).as_posix() not in set(by_path) | OWN_FILES | {notice})
    need(not unlisted, f"files not in the manifest: {', '.join(unlisted)}")

    voice = m.get("voice")
    if voice is not None:
        need(isinstance(voice.get("id"), str), "voice.id missing")
        for line in voice.get("lines", []):
            need(isinstance(line.get("text"), str) and line.get("text"), "voice line text missing")
            if "file" in line:
                need(by_path.get(line["file"], {}).get("role") == "voice-line", f"voice line {line['file']} is not a voice-line file")
    for key in ("states", "gestures"):
        if key in m:
            need(isinstance(m[key], dict) and all(isinstance(k, str) and isinstance(v, str) for k, v in m[key].items()),
                 f"{key} must map names to names")
    if kind == "vrm":
        vrm = m.get("vrm") or {}
        need(isinstance(vrm.get("expressions"), list), "a vrm character lists vrm.expressions")

    # A script pack's own definition (portos-desktop character.json, format 1)
    # must agree with the manifest it is carried in.
    for path, entry in by_path.items():
        if entry.get("role") == "definition" and (folder / path).is_file():
            definition = load_json(folder / path)
            for asset in definition.get("assets", []):
                mine = by_path.get(asset.get("path"), {})
                need(mine.get("bytes") == asset.get("bytes") and mine.get("sha256") == asset.get("sha256"),
                     f"{path} and the manifest disagree on {asset.get('path')}")
            need(definition.get("entry") == entry_path, f"{path} and the manifest disagree on the entry")
            for key in ("states", "gestures"):
                need(definition.get(key) == m.get(key), f"{path} and the manifest disagree on {key}")
            need(definition.get("voice") == (m.get("voice") or {}).get("id"), f"{path} and the manifest disagree on the voice")

    if problems:
        raise Problem("\n".join(problems))
    return m


def character_folders(root: Path):
    base = root / "characters"
    return sorted(p for p in base.iterdir() if p.is_dir()) if base.is_dir() else []


def manifest_entry(folder: Path, m: dict) -> dict:
    data = (folder / "manifest.json").read_bytes()
    return {
        "id": m["id"],
        "name": m["name"],
        "kind": m["kind"],
        "path": f"characters/{m['id']}",
        "license": m["license"]["id"],
        "redistribution": m["license"]["redistribution"],
        "manifest": {"bytes": len(data), "sha256": sha256(data)},
    }


def build_index(root: Path, real=False):
    problems, characters = [], []
    for folder in character_folders(root):
        try:
            characters.append(manifest_entry(folder, check_manifest(root, folder, real)))
        except Problem as error:
            problems.append(str(error))
    if not characters and not problems:
        problems.append("no characters")
    return {"schema": SCHEMA, "characters": characters}, problems


def dump(value) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False) + "\n"


def check(root: Path) -> list:
    index, problems = build_index(root)
    path = root / "characters.json"
    if not problems:
        if not path.is_file() or path.read_text(encoding="utf-8") != dump(index):
            problems.append("characters.json is out of date: run `python3 scripts/characters.py index --write`")
    return problems


def deterministic_tar_gz(members) -> bytes:
    """A .tar.gz of (name, bytes) with fixed order, times, owners and modes."""
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.PAX_FORMAT) as tar:
        for name, data in sorted(members):
            info = tarfile.TarInfo(name)
            info.size, info.mtime, info.mode = len(data), 0, 0o644
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            tar.addfile(info, io.BytesIO(data))
    out = io.BytesIO()
    with gzip.GzipFile(fileobj=out, mode="wb", mtime=0, compresslevel=9, filename="") as gz:
        gz.write(raw.getvalue())
    return out.getvalue()


def release(root: Path, version: str, out: Path, repository: str, commit: str) -> list:
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise Problem("version must be MAJOR.MINOR.PATCH")
    _, problems = build_index(root, real=True)
    problems += [p for p in check(root) if p.startswith("characters.json")]
    if problems:
        raise Problem("\n".join(problems))
    out.mkdir(parents=True, exist_ok=True)
    licence = (root / "LICENSE").read_bytes()
    characters, sums = [], []
    for folder in character_folders(root):
        m = check_manifest(root, folder, real=True)
        names = [f["path"] for f in m["files"]] + ["manifest.json", m["license"]["notice"]]
        members = [(f"{m['id']}/{n}", (folder / n).read_bytes()) for n in names]
        members.append((f"{m['id']}/LICENSE", licence))
        archive = deterministic_tar_gz(members)
        name = f"{m['id']}-{version}.tar.gz"
        (out / name).write_bytes(archive)
        sums.append((sha256(archive), name))
        entry = manifest_entry(folder, m)
        entry["archive"] = {"name": name, "bytes": len(archive), "sha256": sha256(archive)}
        entry["files"] = m["files"]
        characters.append(entry)
    index = {"schema": SCHEMA, "repository": repository, "version": version, "commit": commit, "characters": characters}
    data = dump(index).encode()
    (out / "characters.json").write_bytes(data)
    sums.append((sha256(data), "characters.json"))
    (out / "SHA256SUMS").write_text("".join(f"{d}  {n}\n" for d, n in sorted(sums, key=lambda s: s[1])), encoding="utf-8")
    return [n for _, n in sorted(sums, key=lambda s: s[1])]


def verify(dist: Path) -> list:
    problems, listed = [], {}
    for line in (dist / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        listed[name] = digest
        path = dist / name
        if not path.is_file() or sha256(path.read_bytes()) != digest:
            problems.append(f"{name}: missing or SHA-256 differs from SHA256SUMS")
    if "characters.json" not in listed:
        return problems + ["SHA256SUMS does not list characters.json"]
    index = load_json(dist / "characters.json")
    for c in index.get("characters", []):
        archive = c["archive"]
        if listed.get(archive["name"]) != archive["sha256"]:
            problems.append(f"{archive['name']}: characters.json and SHA256SUMS disagree")
    for path in dist.glob("*.tar.gz"):
        if path.name not in listed:
            problems.append(f"{path.name} is not in SHA256SUMS")
    return problems


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=ROOT)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check")
    index = sub.add_parser("index")
    index.add_argument("--write", action="store_true")
    rel = sub.add_parser("release")
    rel.add_argument("--version", required=True)
    rel.add_argument("--out", type=Path, required=True)
    rel.add_argument("--repository", default="portpowered/portos-characters")
    rel.add_argument("--commit", default=None)
    ver = sub.add_parser("verify")
    ver.add_argument("dist", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "check":
            problems = check(args.root)
        elif args.command == "index":
            value, problems = build_index(args.root)
            if not problems:
                text = dump(value)
                if args.write:
                    (args.root / "characters.json").write_text(text, encoding="utf-8", newline="\n")
                else:
                    sys.stdout.write(text)
        elif args.command == "release":
            commit = args.commit or (git(args.root, "rev-parse", "HEAD") or "").strip()
            for name in release(args.root, args.version, args.out, args.repository, commit):
                print(name)
            problems = verify(args.out)
        else:
            problems = verify(args.dist)
    except Problem as error:
        problems = [str(error)]
    for problem in problems:
        print(problem, file=sys.stderr)
    if not problems and args.command in ("check", "verify"):
        print("ok")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

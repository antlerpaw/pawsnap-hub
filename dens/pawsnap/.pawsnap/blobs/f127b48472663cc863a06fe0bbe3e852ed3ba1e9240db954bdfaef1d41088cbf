#!/usr/bin/env python3
"""PawSnap - an original, snapshot-based version control system.

Design (deliberately not a git clone):
  * History is a chain of *snapshots*. Each snapshot is one JSON document
    holding the full file manifest (path -> blob hash), its parent
    snapshot ids, message, author and timestamp.
  * File contents live once in a content-addressed blob store
    (SHA-256 of the raw bytes). Identical files share one blob.
  * A branch is a tiny text file naming the snapshot it points at.
  * The staging area ("the basket") is one JSON map of path -> blob hash.
  * There are no trees, no packfiles, no index binary format and no
    plumbing/porcelain split. Everything on disk is readable with cat.

Layout of a repository:
    .pawsnap/
      den.json            format marker and creation info
      HEAD                name of the current branch (plain text)
      basket.json         staged manifest (path -> blob hash)
      branches/<name>     snapshot id the branch points at (may be empty)
      snapshots/<id>.json one snapshot document per commit
      blobs/<sha256>      raw file contents, stored once
"""
from __future__ import annotations

import argparse
import difflib
import fnmatch
import hashlib
import json
import os
import sys
import time
from pathlib import Path

DEN = ".pawsnap"
FORMAT = 1
DEFAULT_BRANCH = "main"
ALWAYS_SKIP = {DEN, ".git", "__pycache__"}


class PawError(Exception):
    pass


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------

def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def read_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)


# --------------------------------------------------------------------------
# repository
# --------------------------------------------------------------------------

class Repo:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.den = self.root / DEN

    # -- discovery ------------------------------------------------------
    @classmethod
    def find(cls, start: Path | None = None) -> "Repo":
        here = (start or Path.cwd()).resolve()
        for candidate in [here, *here.parents]:
            if (candidate / DEN / "den.json").exists():
                return cls(candidate)
        raise PawError("not a PawSnap den (run 'paw init' first)")

    @classmethod
    def init(cls, target: Path) -> "Repo":
        root = target.resolve()
        root.mkdir(parents=True, exist_ok=True)
        repo = cls(root)
        if (repo.den / "den.json").exists():
            raise PawError(f"already a PawSnap den: {root}")
        for sub in ("branches", "snapshots", "blobs"):
            (repo.den / sub).mkdir(parents=True, exist_ok=True)
        write_json(repo.den / "den.json",
                   {"format": FORMAT, "tool": "pawsnap", "created": now_iso()})
        (repo.den / "HEAD").write_text(DEFAULT_BRANCH + "\n", encoding="utf-8")
        (repo.den / "branches" / DEFAULT_BRANCH).write_text("", encoding="utf-8")
        write_json(repo.den / "basket.json", {})
        return repo

    # -- branches / head --------------------------------------------------
    def current_branch(self) -> str:
        return (self.den / "HEAD").read_text(encoding="utf-8").strip()

    def set_head(self, branch: str) -> None:
        (self.den / "HEAD").write_text(branch + "\n", encoding="utf-8")

    def branches(self) -> list[str]:
        d = self.den / "branches"
        return sorted(p.name for p in d.iterdir() if p.is_file()) if d.exists() else []

    def branch_tip(self, branch: str) -> str | None:
        p = self.den / "branches" / branch
        if not p.exists():
            raise PawError(f"no such branch: {branch}")
        tip = p.read_text(encoding="utf-8").strip()
        return tip or None

    def set_branch_tip(self, branch: str, snapshot_id: str) -> None:
        (self.den / "branches" / branch).write_text(snapshot_id + "\n", encoding="utf-8")

    def head_snapshot_id(self) -> str | None:
        return self.branch_tip(self.current_branch())

    # -- snapshots and blobs ---------------------------------------------
    def load_snapshot(self, snapshot_id: str) -> dict:
        # allow unambiguous prefixes, like a short pawprint
        matches = [p.stem for p in (self.den / "snapshots").glob("*.json")
                   if p.stem.startswith(snapshot_id)]
        if not matches:
            raise PawError(f"no such snapshot: {snapshot_id}")
        if len(matches) > 1:
            raise PawError(f"ambiguous snapshot prefix: {snapshot_id}")
        return read_json(self.den / "snapshots" / f"{matches[0]}.json", {})

    def resolve(self, ref: str) -> str | None:
        """A ref is a branch name, HEAD, or a snapshot id/prefix."""
        if ref == "HEAD":
            return self.head_snapshot_id()
        if ref in self.branches():
            return self.branch_tip(ref)
        return self.load_snapshot(ref)["id"]

    def manifest_of(self, snapshot_id: str | None) -> dict[str, str]:
        if snapshot_id is None:
            return {}
        return dict(self.load_snapshot(snapshot_id)["files"])

    def store_blob(self, data: bytes) -> str:
        h = sha256_hex(data)
        p = self.den / "blobs" / h
        if not p.exists():
            tmp = p.with_suffix(".tmp")
            tmp.write_bytes(data)
            tmp.replace(p)
        return h

    def read_blob(self, h: str) -> bytes:
        p = self.den / "blobs" / h
        if not p.exists():
            raise PawError(f"missing blob: {h}")
        return p.read_bytes()

    # -- basket (staging area) -------------------------------------------
    def basket(self) -> dict[str, str]:
        return read_json(self.den / "basket.json", {})

    def set_basket(self, manifest: dict[str, str]) -> None:
        write_json(self.den / "basket.json", manifest)

    # -- worktree ---------------------------------------------------------
    def ignore_patterns(self) -> list[str]:
        p = self.root / ".pawignore"
        if not p.exists():
            return []
        return [line.strip() for line in p.read_text(encoding="utf-8").splitlines()
                if line.strip() and not line.strip().startswith("#")]

    def is_ignored(self, rel: str, patterns: list[str]) -> bool:
        parts = rel.split("/")
        if any(part in ALWAYS_SKIP for part in parts):
            return True
        for pat in patterns:
            if fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(parts[-1], pat):
                return True
            if pat.endswith("/") and rel.startswith(pat):
                return True
        return False

    def worktree_files(self) -> list[str]:
        patterns = self.ignore_patterns()
        found = []
        for dirpath, dirnames, filenames in os.walk(self.root):
            dirnames[:] = [d for d in dirnames if d not in ALWAYS_SKIP]
            for name in filenames:
                rel = (Path(dirpath) / name).relative_to(self.root).as_posix()
                if not self.is_ignored(rel, patterns):
                    found.append(rel)
        return sorted(found)

    def worktree_manifest(self) -> dict[str, str]:
        return {rel: sha256_hex((self.root / rel).read_bytes())
                for rel in self.worktree_files()}


# --------------------------------------------------------------------------
# operations
# --------------------------------------------------------------------------

def op_add(repo: Repo, paths: list[str]) -> list[str]:
    basket = repo.basket()
    patterns = repo.ignore_patterns()
    added = []
    targets: list[str] = []
    for raw in paths:
        if raw in (".", "./"):
            targets.extend(repo.worktree_files())
            # deletions of tracked files are staged too
            targets.extend(p for p in basket if not (repo.root / p).exists())
            continue
        p = (Path.cwd() / raw).resolve()
        try:
            rel = p.relative_to(repo.root).as_posix()
        except ValueError:
            raise PawError(f"path is outside the den: {raw}")
        if p.is_dir():
            targets.extend(f for f in repo.worktree_files()
                           if f == rel or f.startswith(rel + "/"))
        elif p.is_file():
            if repo.is_ignored(rel, patterns):
                raise PawError(f"ignored by .pawignore: {rel}")
            targets.append(rel)
        elif rel in basket:
            targets.append(rel)  # staging a deletion
        else:
            raise PawError(f"no such file: {raw}")
    for rel in sorted(set(targets)):
        full = repo.root / rel
        if full.exists():
            h = repo.store_blob(full.read_bytes())
            if basket.get(rel) != h:
                basket[rel] = h
                added.append(rel)
        elif rel in basket:
            del basket[rel]
            added.append(rel + " (removed)")
    repo.set_basket(basket)
    return added


def status(repo: Repo) -> dict[str, list[str]]:
    head = repo.manifest_of(repo.head_snapshot_id())
    basket = repo.basket()
    work = repo.worktree_manifest()
    staged, unstaged, untracked = [], [], []
    for rel in sorted(set(head) | set(basket)):
        if head.get(rel) != basket.get(rel):
            staged.append(rel)
    for rel in sorted(set(basket) | set(work)):
        if rel in basket and basket.get(rel) != work.get(rel):
            unstaged.append(rel)
        elif rel not in basket and rel not in head:
            untracked.append(rel)
    return {"staged": staged, "unstaged": unstaged, "untracked": untracked}


def op_commit(repo: Repo, message: str, author: str) -> dict:
    basket = repo.basket()
    parent = repo.head_snapshot_id()
    if parent is not None and repo.manifest_of(parent) == basket:
        raise PawError("nothing to commit, basket matches the last snapshot")
    if parent is None and not basket:
        raise PawError("nothing to commit, basket is empty (run 'paw add' first)")
    doc = {
        "parents": [parent] if parent else [],
        "branch": repo.current_branch(),
        "message": message,
        "author": author,
        "time": now_iso(),
        "files": basket,
    }
    doc["id"] = sha256_hex(canonical(doc))
    write_json(repo.den / "snapshots" / f"{doc['id']}.json", doc)
    repo.set_branch_tip(repo.current_branch(), doc["id"])
    return doc


def history(repo: Repo, start: str | None) -> list[dict]:
    """Walk first-parents from start, newest first."""
    out, seen, cur = [], set(), start
    while cur and cur not in seen:
        seen.add(cur)
        snap = repo.load_snapshot(cur)
        out.append(snap)
        cur = snap["parents"][0] if snap["parents"] else None
    return out


def diff_manifests(repo: Repo, old: dict, new: dict,
                   old_label: str, new_label: str,
                   read_new=None) -> str:
    chunks = []
    for rel in sorted(set(old) | set(new)):
        if old.get(rel) == new.get(rel):
            continue
        old_bytes = repo.read_blob(old[rel]) if rel in old else b""
        if rel in new:
            new_bytes = read_new(rel) if read_new else repo.read_blob(new[rel])
        else:
            new_bytes = b""
        try:
            old_lines = old_bytes.decode().splitlines(keepends=True)
            new_lines = new_bytes.decode().splitlines(keepends=True)
        except UnicodeDecodeError:
            chunks.append(f"binary file differs: {rel}\n")
            continue
        chunks.extend(difflib.unified_diff(
            old_lines, new_lines,
            fromfile=f"{old_label}/{rel}", tofile=f"{new_label}/{rel}"))
    return "".join(chunks)


def op_checkout(repo: Repo, ref: str, force: bool = False) -> str:
    is_branch = ref in repo.branches()
    target_id = repo.resolve(ref)
    target = repo.manifest_of(target_id)
    st = status(repo)
    if not force and (st["staged"] or st["unstaged"]):
        raise PawError("worktree is dirty, commit or use --force: "
                       + ", ".join(st["staged"] + st["unstaged"]))
    current_tracked = set(repo.basket()) | set(repo.manifest_of(repo.head_snapshot_id()))
    # remove tracked files that the target snapshot does not have
    for rel in sorted(current_tracked - set(target)):
        p = repo.root / rel
        if p.exists():
            p.unlink()
    for rel, h in sorted(target.items()):
        p = repo.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(repo.read_blob(h))
    repo.set_basket(dict(target))
    if is_branch:
        repo.set_head(ref)
        return f"on branch {ref} at {(target_id or 'empty')[:12]}"
    return f"detached at snapshot {(target_id or 'empty')[:12]} (HEAD still {repo.current_branch()})"


def op_verify(repo: Repo) -> list[str]:
    problems = []
    for snap_path in sorted((repo.den / "snapshots").glob("*.json")):
        snap = read_json(snap_path, {})
        body = {k: v for k, v in snap.items() if k != "id"}
        if sha256_hex(canonical(body)) != snap.get("id"):
            problems.append(f"snapshot id mismatch: {snap_path.name}")
        for rel, h in snap.get("files", {}).items():
            blob = repo.den / "blobs" / h
            if not blob.exists():
                problems.append(f"missing blob {h[:12]} for {rel} in {snap['id'][:12]}")
            elif sha256_hex(blob.read_bytes()) != h:
                problems.append(f"corrupt blob {h[:12]} for {rel}")
    return problems


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def author_default() -> str:
    return os.environ.get("PAW_AUTHOR") or os.environ.get("USER") or "puppy"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="paw", description="PawSnap version control")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init", help="create a new den")
    p.add_argument("path", nargs="?", default=".")
    p = sub.add_parser("add", help="stage files into the basket")
    p.add_argument("paths", nargs="+")
    p = sub.add_parser("status", help="show staged, unstaged and untracked files")
    p = sub.add_parser("commit", help="take a snapshot of the basket")
    p.add_argument("-m", "--message", required=True)
    p.add_argument("--author", default=author_default())
    p = sub.add_parser("log", help="show snapshot history")
    p.add_argument("--oneline", action="store_true")
    p.add_argument("ref", nargs="?", default="HEAD")
    p = sub.add_parser("diff", help="diff worktree against HEAD, or two snapshots")
    p.add_argument("--staged", action="store_true", help="basket against HEAD")
    p.add_argument("refs", nargs="*")
    p = sub.add_parser("branch", help="list branches or create one")
    p.add_argument("name", nargs="?")
    p = sub.add_parser("checkout", help="switch branch or restore a snapshot")
    p.add_argument("ref")
    p.add_argument("--force", action="store_true")
    p = sub.add_parser("show", help="show one snapshot")
    p.add_argument("ref", nargs="?", default="HEAD")
    sub.add_parser("verify", help="check every snapshot and blob hash")

    args = parser.parse_args(argv)
    try:
        if args.cmd == "init":
            repo = Repo.init(Path(args.path))
            print(f"initialized PawSnap den in {repo.root} (branch {DEFAULT_BRANCH})")
            return 0

        repo = Repo.find()

        if args.cmd == "add":
            added = op_add(repo, args.paths)
            print("\n".join(f"staged {a}" for a in added) or "nothing new to stage")
        elif args.cmd == "status":
            st = status(repo)
            print(f"on branch {repo.current_branch()}")
            for label in ("staged", "unstaged", "untracked"):
                print(f"{label}:")
                for rel in st[label]:
                    print(f"  {rel}")
                if not st[label]:
                    print("  (none)")
        elif args.cmd == "commit":
            snap = op_commit(repo, args.message, args.author)
            print(f"[{repo.current_branch()} {snap['id'][:12]}] {snap['message']}")
            print(f"{len(snap['files'])} file(s) in snapshot")
        elif args.cmd == "log":
            for snap in history(repo, repo.resolve(args.ref)):
                if args.oneline:
                    print(f"{snap['id'][:12]} {snap['message']}")
                else:
                    print(f"snapshot {snap['id']}")
                    print(f"author   {snap['author']}")
                    print(f"time     {snap['time']}")
                    print(f"branch   {snap['branch']}")
                    print(f"\n    {snap['message']}\n")
        elif args.cmd == "diff":
            if len(args.refs) == 2:
                a, b = (repo.manifest_of(repo.resolve(r)) for r in args.refs)
                out = diff_manifests(repo, a, b, args.refs[0], args.refs[1])
            elif len(args.refs) == 1:
                a = repo.manifest_of(repo.resolve(args.refs[0]))
                out = diff_manifests(repo, a, repo.worktree_manifest(),
                                     args.refs[0], "worktree",
                                     read_new=lambda rel: (repo.root / rel).read_bytes())
            elif args.staged:
                out = diff_manifests(repo, repo.manifest_of(repo.head_snapshot_id()),
                                     repo.basket(), "HEAD", "basket")
            else:
                out = diff_manifests(repo, repo.manifest_of(repo.head_snapshot_id()),
                                     repo.worktree_manifest(), "HEAD", "worktree",
                                     read_new=lambda rel: (repo.root / rel).read_bytes())
            sys.stdout.write(out or "no differences\n")
        elif args.cmd == "branch":
            if args.name:
                if args.name in repo.branches():
                    raise PawError(f"branch already exists: {args.name}")
                tip = repo.head_snapshot_id()
                (repo.den / "branches" / args.name).write_text(
                    (tip + "\n") if tip else "", encoding="utf-8")
                print(f"created branch {args.name} at {(tip or 'empty')[:12]}")
            else:
                for name in repo.branches():
                    mark = "* " if name == repo.current_branch() else "  "
                    tip = repo.branch_tip(name)
                    print(f"{mark}{name} {(tip or 'empty')[:12]}")
        elif args.cmd == "checkout":
            print(op_checkout(repo, args.ref, force=args.force))
        elif args.cmd == "show":
            snap = repo.load_snapshot(repo.resolve(args.ref))
            print(json.dumps(snap, indent=2, sort_keys=True))
        elif args.cmd == "verify":
            problems = op_verify(repo)
            if problems:
                print("\n".join(problems))
                return 1
            print("all snapshots and blobs verify clean")
    except PawError as exc:
        print(f"paw: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

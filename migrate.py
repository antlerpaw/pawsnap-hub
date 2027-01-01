#!/usr/bin/env python3
"""Migrate a git repository history into a PawSnap den.

Original Antler & Paw Labs code, standard library only. Reads the source
history with git plumbing (the source is git, that is the point of a
migration), writes a plain .pawsnap/ store that the paw CLI and PawSnap
Hub both understand. Author names and messages and timestamps are kept,
author emails are dropped on purpose (orgia anonymisation rule), and
every snapshot records its origin git commit id.

Known format v1 limits, stated honestly: executable bits and symlinks
are stored as plain file contents, submodules are skipped and reported,
and only the chosen ref history is migrated (default HEAD).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from hub import DEN, Den, HubError, sha256_hex, snapshot_id

SEP = "\x1f"  # unit separator inside git log records


def git(repo: Path, *args: str) -> bytes:
    result = subprocess.run(["git", "-C", str(repo), *args],
                            capture_output=True)
    if result.returncode != 0:
        raise HubError(
            f"git {' '.join(args)} failed: "
            f"{result.stderr.decode(errors='replace').strip()}")
    return result.stdout


def commit_list(repo: Path, ref: str) -> list[dict]:
    fmt = SEP.join(["%H", "%P", "%an", "%at", "%B"]) + "\x1e"
    raw = git(repo, "log", "--reverse", "--topo-order",
              f"--format={fmt}", ref).decode("utf-8", errors="strict")
    commits = []
    for record in raw.split("\x1e"):
        record = record.strip("\n")
        if not record.strip():
            continue
        sha, parents, author, date, message = record.split(SEP, 4)
        commits.append({
            "sha": sha.strip(),
            "parents": parents.split() if parents.strip() else [],
            "author": author.strip(),
            "time": date.strip(),
            "message": message.strip(),
        })
    return commits


def tree_manifest(repo: Path, den: Den, sha: str,
                  skipped: list[str]) -> dict[str, str]:
    raw = git(repo, "ls-tree", "-r", "-z", sha)
    manifest = {}
    for entry in raw.split(b"\0"):
        if not entry:
            continue
        meta, path = entry.split(b"\t", 1)
        mode, kind, blob_sha = meta.decode().split()
        rel = path.decode("utf-8", errors="strict")
        from hub import safe_relative_path
        if not safe_relative_path(rel):
            raise HubError(f"unsafe repository path: {rel!r}")
        if kind != "blob":
            skipped.append(f"{rel} ({kind}, submodule or tree entry)")
            continue
        data = git(repo, "cat-file", "-p", blob_sha)
        h = sha256_hex(data)
        target = den.store / "blobs" / h
        if not target.exists():
            tmp = target.with_suffix(".tmp")
            tmp.write_bytes(data)
            tmp.replace(target)
        manifest[rel] = h
    return manifest


def migrate(source: Path, dest: Path, ref: str = "HEAD",
            branch: str = "main") -> dict:
    if not (source / ".git").exists():
        raise HubError(f"not a git repository: {source}")
    if not branch or branch in (".", "..") or "/" in branch or "\\" in branch or ".." in branch:
        raise HubError(f"bad branch name: {branch}")
    den = Den.create(dest)
    commits = commit_list(source, ref)
    if not commits:
        raise HubError(f"no commits reachable from {ref} in {source}")
    id_map: dict[str, str] = {}
    skipped: list[str] = []
    for commit in commits:
        manifest = tree_manifest(source, den, commit["sha"], skipped)
        doc = {"m": commit["message"], "a": commit["author"],
               "t": int(commit["time"]), "f": manifest,
               "o": [commit["sha"], source.name]}
        par = [id_map[p] for p in commit["parents"] if p in id_map]
        if par: doc["p"] = par
        if branch != "main": doc["b"] = branch
        sid = snapshot_id(doc)
        Den._write_json(den.store / "snapshots" / f"{sid}.json", doc)
        id_map[commit["sha"]] = sid
    tip = id_map[commits[-1]["sha"]]
    (den.store / "branches" / branch).write_text(tip + "\n", encoding="utf-8")
    (den.store / "HEAD").write_text(branch + "\n", encoding="utf-8")
    head_files = den.load_snapshot(tip).get("files", {})
    Den._write_json(den.store / "basket.json", head_files)
    problems = den.verify()
    if problems:
        raise HubError("migrated den does not verify: " + "; ".join(problems))
    return {
        "den": dest.name,
        "source": str(source),
        "ref": ref,
        "commits_migrated": len(commits),
        "snapshots": len(id_map),
        "blobs": len(list((den.store / "blobs").iterdir())),
        "head_snapshot": tip,
        "head_files": len(head_files),
        "skipped": sorted(set(skipped)),
        "verify_problems": problems,
        "id_map": {key: id_map[key] for key in sorted(id_map)},
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="paw-migrate",
        description="Migrate a git history into a PawSnap den")
    parser.add_argument("source", help="git repository to migrate from")
    parser.add_argument("dest", help="new den directory to create")
    parser.add_argument("--ref", default="HEAD")
    parser.add_argument("--branch", default="main")
    args = parser.parse_args(argv)
    try:
        report = migrate(Path(args.source), Path(args.dest),
                         args.ref, args.branch)
    except HubError as exc:
        print(f"paw-migrate: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

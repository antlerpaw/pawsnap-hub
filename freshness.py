#!/usr/bin/env python3
"""Check pilot dens against their source git HEADs.

A den is fresh when its head snapshot origin commit equals the source
repo HEAD. Stale dens report how many commits behind they are, so the
static mirror never silently serves an old history. Read-only: this
never migrates, pushes or touches tokens.

Usage: python3 freshness.py [--dens dens] [--src-root ..] [--json]
Exit 0 when every den is fresh, 1 when any is stale or unverifiable.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from hub import Den, HubError, list_dens


def git_out(repo: Path, *args: str) -> str | None:
    try:
        r = subprocess.run(["git", "-C", str(repo), *args],
                           capture_output=True, text=True, check=False)
    except (OSError, UnicodeError):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def check_den(den: Den, src_root: Path) -> dict:
    try:
        snapshot_count = len(den.snapshot_ids())
    except OSError:
        snapshot_count = 0
    row = {"den": den.name, "snapshots": snapshot_count,
           "state": "unknown", "behind": None,
           "den_origin": None, "source_head": None}
    try:
        head = den.load_snapshot("HEAD")
    except HubError as exc:
        row["state"] = f"no-head: {exc}"
        return row
    origin = head.get("origin") or {}
    if not isinstance(origin, dict):
        row["state"] = "invalid-origin"
        return row
    row["den_origin"] = origin.get("commit")
    if not isinstance(row["den_origin"], str) or not row["den_origin"]:
        row["state"] = "no-origin"
        return row
    source_repo = origin.get("source_repo")
    if source_repo is not None and (not isinstance(source_repo, str)
                                    or Path(source_repo).name != source_repo
                                    or source_repo in (".", "..")):
        row["state"] = "invalid-origin"
        return row
    src = src_root / (source_repo or den.name)
    try:
        git_marker = src / ".git"
        if not git_marker.exists():
            row["state"] = "source-missing"
            return row
    except OSError:
        row["state"] = "source-missing"
        return row
    row["source_head"] = git_out(src, "rev-parse", "HEAD")
    if not row["source_head"]:
        row["state"] = "source-unreadable"
        return row
    if row["source_head"] == row["den_origin"]:
        row.update(state="fresh", behind=0)
        return row
    behind = git_out(src, "rev-list", "--count",
                     f"{row['den_origin']}..HEAD")
    row["behind"] = int(behind) if behind and behind.isdigit() else None
    row["state"] = "stale" if row["behind"] else "diverged"
    return row


def check_all(dens_dir: Path, src_root: Path) -> list[dict]:
    return [check_den(d, src_root) for d in sorted(list_dens(dens_dir),
                                                    key=lambda den: den.name)]


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="paw-freshness",
                                description=__doc__.splitlines()[0])
    p.add_argument("--dens", default="dens")
    p.add_argument("--src-root", default="..",
                   help="dir holding source clones (default: parent)")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    rows = check_all(Path(args.dens), Path(args.src_root))
    ok = bool(rows) and all(r["state"] == "fresh" for r in rows)
    if args.json:
        print(json.dumps({"ok": ok, "dens": rows}, indent=2, sort_keys=True))
    else:
        for r in rows:
            extra = f" behind={r['behind']}" if r["behind"] else ""
            print(f"{r['den']}: {r['state']} snaps={r['snapshots']}{extra}")
        print("ok" if ok else "!stale-or-unknown")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

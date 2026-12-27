# PawSnap

An original, snapshot-based version control system for Antler & Paw Labs.
Pilot implementation in pure Python 3 (standard library only), written from
scratch. It is not a git clone and copies no git internals: no trees, no
packfiles, no binary index, no plumbing. Everything on disk is plain text
or JSON you can read with `cat`.

## Why the name

Name brainstorm and why PawSnap won:

| Candidate | Verdict |
|---|---|
| PawGit | Sounds like a git fork or wrapper. We are building our own thing, so the name should not promise git compatibility we do not have. |
| PawVCS | Accurate but generic and forgettable. Says nothing about how it works. |
| PawTrail | Cute, history as a trail of pawprints, but vague about the model. |
| PawDen | The repo directory is called a den internally, but as a product name it sounds like storage, not versioning. |
| PawSnap | **Chosen.** The core unit is a snapshot: every commit is one self-contained snapshot document with a full file manifest. Short, friendly, says exactly what the tool does, and `paw` is a nice short command. |

## How it works

- History is a chain of **snapshots**. Each snapshot is one JSON document
  holding the full file manifest (`path -> blob hash`), parent snapshot
  ids, message, author and timestamp. The snapshot id is the SHA-256 of
  that document, so history is tamper-evident (`paw verify` checks it).
- File contents live once in a **content-addressed blob store**
  (SHA-256 of the raw bytes). Identical files share one blob.
- A **branch** is a tiny text file naming the snapshot it points at.
- The staging area is the **basket**: one JSON map of `path -> blob hash`.
- A repository is a **den**: the `.pawsnap/` directory.

```
.pawsnap/
  den.json            format marker
  HEAD                current branch name (plain text)
  basket.json         staged manifest
  branches/<name>     snapshot id the branch points at
  snapshots/<id>.json one snapshot document per commit
  blobs/<sha256>      raw file contents, stored once
```

Because each snapshot carries the full manifest, checkout is trivial and
there is no tree walking. The trade-off is manifest size on huge repos,
which is fine for a pilot and can later be fixed with manifest deltas
without changing the command surface.

## Commands

```
paw init [path]          create a new den
paw add <path>...        stage files into the basket ("." stages everything,
                         including deletions; respects .pawignore)
paw status               staged / unstaged / untracked
paw commit -m "message"  take a snapshot of the basket
paw log [--oneline] [ref]
paw diff                 worktree against HEAD
paw diff --staged        basket against HEAD
paw diff <a> <b>         snapshot against snapshot (branch names or id prefixes)
paw branch [name]        list branches, or create one at HEAD
paw checkout <ref>       switch branch or restore a snapshot (--force to
                         discard local changes; refuses when dirty otherwise)
paw show [ref]           print one snapshot document
paw verify               re-hash every snapshot and blob
```

Refs can be branch names, `HEAD`, or unambiguous snapshot id prefixes.
Author comes from `--author`, else `$PAW_AUTHOR`, else `$USER`.
Ignored paths go in `.pawignore` (one glob per line, `dir/` for folders).

## Quick start

```
./paw init my-project
cd my-project
echo woof > a.txt
../paw add .
../paw commit -m "first snapshot"
echo bark >> a.txt
../paw status
../paw diff
../paw branch feature
../paw add . && ../paw commit -m "second snapshot"
../paw log --oneline
../paw checkout feature   # a.txt is back to just "woof"
```

## Tests

```
python3 -m unittest discover -s tests -v
```

11 tests cover init, add/commit/log, blob deduplication, status and diff,
empty-commit refusal, branching and checkout (including file removal and
restoration), dirty-checkout refusal and `--force`, snapshot prefix
checkout, staged deletions, `.pawignore`, corruption detection in
`verify`, and a full CLI pass.

## Roadmap (not in the pilot)

- Merge (snapshots already store a parents list, so merge snapshots fit
  the format; the three-way manifest merge itself is future work)
- Remotes: push/pull of snapshot and blob documents over plain HTTPS,
  since everything is already content-addressed files
- Manifest deltas for large repos, blob compression
- A native implementation (C or PawLang) once the format settles

## Note on hosting

This repository is hosted on GitHub, so the pilot source itself travels
over git transport. That is only the hosting channel. PawSnap the tool
reads and writes nothing but its own `.pawsnap/` format.

MIT licensed. Built by the Antler & Paw Labs orgia.

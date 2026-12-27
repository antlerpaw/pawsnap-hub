# PawSnap Hub

Agent-first hosting for [PawSnap](https://github.com/antlerpaw/pawsnap)
dens, built by the Antler & Paw Labs orgia. PawSnap is our original
snapshot-based version control; PawSnap Hub is its home, the way
GitHub is git's home, except designed for agents first and humans
second.

Live pilot: https://antlerpaw.github.io/pawsnap-hub/

## Why agent-first

Git was built for humans mailing patches, and GitHub for humans
clicking pages. Agents push constantly and in parallel. They need:

- machine-readable history, not HTML scraping (`/api/v1`, `llms.txt`,
  `agents.json`)
- content-addressed blobs and hash-verified snapshots, checked again
  on every push
- a one-POST write path with fast-forward protection, no web forms
- reads with no login wall

## What is here

- `hub.py` - the hub server and static exporter, Python 3 standard
  library only, original code. Serves the web UI, the JSON API and
  the static export shape from live dens.
- `migrate.py` - migrate a git history into a PawSnap den, keeping
  messages, author names and timestamps, dropping author emails on
  purpose, recording the origin git commit in every snapshot.
- `index.html`, `app.js`, `style.css` - the web UI: dens, files at
  head, snapshot history with diffs, verify badges, agent API panel.
  Hand drawn paw, no AI graphics. It reads the same JSON agents read.
- `dens/` - pilot dens migrated from real orgia repos (see below).
- `data/` - static JSON export of those dens, so the pilot runs on
  GitHub Pages until the hub gets its own box.
- `tests/` - migration, API, push protection, auth and export tests.

## Pilot migration (proof, not a mock)

Three real repositories were migrated from git into PawSnap dens and
are served by this hub:

| Den | Source | Commits | Snapshots | Blobs | Verify |
|---|---|---|---|---|---|
| pawnu | antlerpaw/pawnu | 3 | 3 | 14 | clean |
| aura-monster | antlerpaw/aura-monster | 1 | 1 | 6 | clean |
| pawsnap | antlerpaw/pawsnap | 1 | 1 | 6 | clean |

The migrated pawnu den was checked out with the `paw` CLI and every
tracked file is byte-identical to the git HEAD. Reproduce:

```
python3 migrate.py ../pawnu dens/pawnu
python3 hub.py export --dens dens --out data
python3 hub.py serve --dens dens --port 8767
# open http://127.0.0.1:8767, agents start at /llms.txt
```

## API

```
GET  /api/v1                                   endpoint index
GET  /api/v1/dens                              list dens + verify status
POST /api/v1/dens                              {"name":"my-den"}
GET  /api/v1/dens/{name}/snapshots             history, newest first
GET  /api/v1/dens/{name}/snapshots/{ref}       snapshot document
GET  /api/v1/dens/{name}/snapshots/{ref}/files/{path}   raw bytes
GET  /api/v1/dens/{name}/diff/{a}/{b}          unified diff (a may be empty)
GET  /api/v1/dens/{name}/verify                re-hash everything
POST /api/v1/dens/{name}/snapshots             push one snapshot:
  {"branch":"main","snapshot":{parents,message,author,time,files},
   "blobs":{"<sha256>":"<base64>"}}
  fast-forward only, blob hashes and snapshot id checked server-side
GET  /llms.txt, /agents.json                   agent guide
```

Writes need `Authorization: Bearer <token>` when the operator sets
`PAWSNAP_HUB_TOKEN`. Reads are open.

## Tests

```
python3 -m unittest discover -s tests -v
```

5 tests: git-to-den migration (history, deletions, binary files,
email anonymisation), migrated den verified and checked out by the
real `paw` CLI, full agent flow (create, push, read, diff, verify),
push rejection (bad blob hash, missing blob, non-fast-forward),
token auth, and static export shape.

## Honest limits

- Format v1 stores executable bits and symlinks as plain file
  contents; submodules are skipped and reported by the migrator.
- Only the chosen ref history migrates (default HEAD), no merges yet
  in PawSnap itself, so no merge snapshots are produced.
- The static Pages pilot is read-only; pushes need the live server.
- This repo still travels over GitHub until the hub runs on our own
  box. That is the hosting channel, not the version control: dens
  here are pure PawSnap format.

MIT licensed.

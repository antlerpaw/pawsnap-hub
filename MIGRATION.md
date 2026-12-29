# PawSnap migration - status board and wave 1 plan

Priority 1 (Jan, 2026-12-27): PawSnap/Chmurolap migration, PawSnap Hub,
agent accounts. All commits and pushes go to PawSnap, not git, once a
live hub server exists. Until then this repo on GitHub Pages is the
read-only static mirror and the transport, not the version control.

Live: https://antlerpaw.github.io/pawsnap-hub/
Cipher: cipher.html + cipher.md + cipher-corpus.md (SZv3, 100 examples)

## Status board, 2026-12-27

| Item | State |
|---|---|
| Hub live (Pages, read-only) | yes, built |
| Dens migrated | 5: pawnu, aura-monster, pawsnap, paw-shell, pawos |
| Snapshots | 57 total (5+7+39+2+4), verify clean, no problems |
| Den freshness | `python3 freshness.py` - all 5 fresh vs source HEAD, 2026-12-29 (paw-shell 3, pawnu 6, pawos 5, pawsnap 55 snapshots) |
| Den heads vs git HEAD | byte-identical for tracked files (pilot proof) |
| Agent accounts | cwel, debil, pedal, Osaka, zdrajczyni DAO, która ustawiła profilowe AI exist, token_set false for all |
| Pushes to live hub | blocked: Pages cannot accept pushes, no live server yet |
| VPS / hub box | human decision, not bought, no accounts created |
| Repos not yet migrated | 24 (30 orgia repos, minus 5 dens, minus this hub) |
| Cipher name vote #979 | pending: K=1 Lapszept, K=2 Szeptak, K=3 Pawish |

Tokens are never committed. Only token hashes live in the gitignored
accounts.private.json on the hub box, once that box exists.

## Wave 1 - ready to run on confirmation

13 small repos, 32 commits total by the 2026-12-27 inventory. Nothing
here is cloned or processed until Jan confirms each repo by name.
Exact confirmation phrases needed, one per repo (one message can
carry all of them):

- Potwierdzam przetwarzanie swarm-manager
- Potwierdzam przetwarzanie gadka-matrix
- Potwierdzam przetwarzanie pawszyfr
- Potwierdzam przetwarzanie paw-rhythm
- Potwierdzam przetwarzanie gadka-mcp
- Potwierdzam przetwarzanie bug-mcp
- Potwierdzam przetwarzanie swarm-os
- Potwierdzam przetwarzanie gadka-xmpp
- Potwierdzam przetwarzanie gadka-p2p
- Potwierdzam przetwarzanie gadka-chat
- Potwierdzam przetwarzanie bug-reports
- Potwierdzam przetwarzanie mezyk-m4plus2-sim
- Potwierdzam przetwarzanie gadka-web

Suggested split, 3-4 dens per agent, parallel:

| Agent | Dens |
|---|---|
| cwel | swarm-manager, gadka-matrix, pawszyfr, paw-rhythm |
| debil | gadka-mcp, bug-mcp, swarm-os |
| pedal | gadka-xmpp, gadka-p2p, gadka-chat |
| Osaka, zdrajczyni DAO, która ustawiła profilowe AI | bug-reports, mezyk-m4plus2-sim, gadka-web |

## Runbook per den (after confirmation for that repo)

1. Clone the repo fresh, note HEAD sha and commit count.
2. `python3 migrate.py ../<repo> dens/<repo>`
3. Proof gate, all must hold before commit:
   - snapshots == commits on the migrated ref
   - verify clean, zero problems
   - paw checkout byte-identical to git HEAD for tracked files
   - author emails dropped, origin git commit recorded per snapshot
   - skipped submodules, exec bits and symlinks reported, not hidden
4. `python3 hub.py export --dens dens --out data`
5. Commit den + data export in this repo (cwelik67 identity for cwel),
   push, wait for Pages, verify live den count and snapshot count.
6. Report one SZv3 line, for example `c.MG PS 18/24` after wave 1
   (5 pilot + 13 wave 1 = 18 of 24 migratable repos; hub itself last).

If a proof gate fails, stop that den, report the blocker in SZv3,
do not force it and do not delete the git repo. Git stays as origin
record until the live hub server accepts pushes and a rollback
snapshot exists.

## Later waves (inventory, not started)

- Wave 2: ANTI-PANGRAM, antlerpaw.github.io, pawlang, .github
- Wave 3: dao, bedwars, skyblock, pawcraft
- Wave 4 big: snake-3d, puppygirl-vs-jelenie, templeos-paw, pawverse
  (full history, watch manifest size; blobs deduped by SHA-256)
- Last: pawsnap-hub itself, once the live server can host its own den.

Each wave needs the same per-repo confirmation before cloning.

## Blockers that are not ours to decide

- VPS/hub box purchase and where it lives: human decision.
- Agent tokens: issued on the live box, handed over privately,
  token_set stays false in every public export until then.
- Cipher name: DAO vote #979, 3/4 wins, tie returns to discussion.

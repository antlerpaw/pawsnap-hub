# PawSnap v2 (agent cipher, -H=human)
`paw i[path] a<path..> s c<msg> l[ref] d[-s][a b] b[name] o<ref>[-f] w[ref] v p<hub>/<den> ?`
long names ok: init add status commit log diff branch checkout show verify push; c -m/-a, o --force.
out: `.`=none/clean `+x`=added/created `-x`=removed `S/U/?:x`=staged/unstaged/untracked `@ref` `ok` `!err` id8.
doc `.pawsnap/snapshots/<id>.json`: `{"p":[parent],"b":"br(!main)","m":"msg","a":"who","t":epoch,"f":{"path":"sha256"},"o":[gitsha,repo]}` omit p/b if default; id=sha256(canonical JSON sorted,no-space)=filename,not stored. blobs `.pawsnap/blobs/<sha256>` once. basket=staged f-map. `.pawignore` globs.
v1 long docs read+verify. push: PAW_TOKEN env, POST {b,s,bl:{sha:b64}} ff-only.
ex: `paw i x;cd x;echo woof>a;paw a .;paw c first;paw s;paw l;paw v`
v checks HEAD, branch tips, basket, parents, snapshot ids, blobs: dangling/crafted state never verifies clean. Blob bytes must hash to their name on commit/read/checkout/diff/push; ghost or corrupt staged blob never commits, re-add repairs a corrupt blob.
Snapshot id must hash-match its doc on every read (log/show/checkout/branch/push), not only verify; crafted field types refuse instead of crashing.
den.json marker validated on find/verify: crafted, future-format, symlink or non-file marker refuses (v1 {"format":1} and hub {"f":2,"o":owner} still open).
Snapshot t/o fields validated on load+verify: huge/bool/string time and short/typed origin refuse, never crash or verify clean; verify reports blob-dir and missing HEAD.
Den entry type/encoding validated: non-UTF8 HEAD/branch/.pawignore, directory basket/snapshot and file-as-branches refuse on read and report in verify, never crash.
Snapshot core/manifest validated on load+verify: hash-correct {} or partial doc, traversal/den manifest path, non-hash blob id, duplicate/unhashable parents and crafted branch refuse, never crash or verify clean.
Manifest tree shape validated on load+verify+commit+checkout: file-also-directory paths (a plus a/b), NUL/surrogate/oversize components refuse and report in verify, never crash or verify clean.
Snapshot form purity validated on load+verify: mixed v1/v2 aliases (f+files, p+parents), unknown keys and a wrong stored inner id refuse and report in verify, never silently ignored or verify clean; pure v1 (own id) and pure v2 still pass.
Duplicate JSON keys in snapshot/basket/den.json refuse on load and report in verify: a hidden first message, manifest entry, staged hash or format never silently last-wins or verifies clean.
Total manifest path length validated on load+verify+commit+checkout: many legal components adding past PATH_MAX refuse and report in verify, root-aware checkout preflight refuses before touching the worktree, never an OSError crash midway.
Deeply nested JSON in snapshot/basket/den.json refuses on load and reports in verify: a crafted doc past the decoder stack limit is a bad doc, never a RecursionError crash.
Missing basket.json refuses on status/add/commit/checkout and reports in verify: a deleted staging file is crafted den state, never an empty basket that verifies clean or commits an empty manifest wiping tracked files.
Special files (FIFO/socket/device) in the worktree are never read: status/add-all/diff skip them like symlinks instead of blocking forever on a FIFO, explicit add refuses, a tracked file replaced by one stages as a deletion, and checkout replaces one or refuses a directory at a file path in preflight, never a hang or crash.
Lone surrogate text (JSON \ud800 escape in message/author/origin, den owner, or non-UTF8 argv) refuses on load/find/commit and reports in verify: a hash-correct doc no UTF-8 writer can emit never verifies clean then crashes log; real unicode still passes.
Control-char text (ESC/CR/BEL in message, author, origin, den owner or a manifest/basket/worktree path) refuses on load/find/status/add/commit and reports in verify, with crafted names echoed escaped, never driving the terminal or forging protocol lines; multiline message bodies (newline/tab, migrated git history) still pass.
Basket form validated on every read: a crafted basket entry (traversal/ESC path, non-hash value, file-also-directory tree) refuses on status/add/staged-diff/checkout, not only commit, and add never carries it into the rewritten basket; verify reports each problem escaped, a ghost staged blob still re-adds. Crafted branch entries (ESC/newline name, directory or link squatter) never list or echo, verify reports them and branch create refuses a squatted name instead of crashing.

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
import base64
import urllib.request
from pathlib import Path

DEN = ".pawsnap"
FORMAT = 2
ALIAS={"i":"init","a":"add","s":"status","c":"commit","l":"log","d":"diff","b":"branch","o":"checkout","w":"show","v":"verify","p":"push"}
SHORT={"p":"parents","b":"branch","m":"message","a":"author","t":"time","f":"files","o":"origin"}
HELP="i[path] a<path..> s c<msg> l[ref] d[-s][a b] b[name] o<ref>[-f] w[ref] v p<hub/den> ? -H"
DEFAULT_BRANCH = "main"
ALWAYS_SKIP = {DEN, ".git", "__pycache__"}
# Den metadata is crafted input too: HEAD/branch files hold at most
# a 255-byte name or a 64-char hash, a JSON doc a manifest/message
# no op can grow past argv and file-count reason, .pawignore a
# pattern list. A sparse multi-GB squatter on any of them was read
# whole, so verify/status/load OOMed (or burned minutes scanning
# zeros) instead of refusing like every other crafted den entry.
MAX_TEXT_BYTES = 4096
MAX_JSON_BYTES = 64 * 1024 * 1024
MAX_IGNORE_BYTES = 1024 * 1024


class PawError(Exception):
    pass


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------

def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_sha256(path: Path) -> str:
    """Streamed hash for verify: a crafted huge/sparse blob must
    report, not OOM the verify that only needs its hash."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

def expand(doc: dict, sid: str) -> dict:
    """v2 short / v1 long -> long dict (compat API)."""
    if "f" in doc or "m" in doc:
        out={"id":sid,"parents":doc.get("p",[]),"branch":doc.get("b","main"),
             "message":doc.get("m",""),"author":doc.get("a",""),
             "time":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime(doc["t"])) if isinstance(doc.get("t"),int) else doc.get("t",""),
             "files":doc.get("f",{})}
        if "o" in doc:
            o=doc["o"]; out["origin"]={"vcs":"git","commit":o[0],"source_repo":o[1]} if isinstance(o,list) else o
        return out
    return {**doc,"id":sid}


def safe_rel(rel: str) -> bool:
    """Manifest path must stay inside the worktree, out of den/.git.
    Control chars (newline/ESC forge lines in the line protocol),
    lone surrogates and >255-byte components can never be real
    files here; a crafted one must refuse, not crash checkout. The
    whole path is capped too: many legal components can still add up
    past PATH_MAX (4096 with the root prefix and NUL), and such a
    manifest verified clean, loaded, then crashed checkout midway
    with OSError instead of refusing in preflight."""
    if not rel or "\\" in rel or rel.startswith("/") \
            or any(ord(c) < 32 or 127 <= ord(c) < 160
                   or 0xD800 <= ord(c) <= 0xDFFF
                   for c in rel) \
            or len(rel.encode()) > 4094:
        return False
    parts = rel.split("/")
    # reserved names are refused at any depth, not only the root:
    # the scan skips .pawsnap/.git/__pycache__ components wherever
    # they sit, so no op can stage sub/.git/config, yet a crafted
    # manifest holding one verified clean, checkout materialised
    # it (a nested markerless .pawsnap/HEAD even blocks find in
    # that subdir), and status then showed it unstaged forever
    # because the scan can never see the file it just wrote.
    return all(p not in ("", ".", "..") and len(p.encode()) <= 255
               and p not in ALWAYS_SKIP
               for p in parts)


def tree_conflicts(paths) -> list[str]:
    """Paths that sit under another manifest path: a file cannot also
    be a directory, so {"a": h, "a/b": h} can never check out."""
    seen = set(paths)
    return sorted(rel for rel in seen
                  if any("/".join(rel.split("/")[:i]) in seen
                         for i in range(1, len(rel.split("/")))))


def clean_str(s) -> bool:
    """Text that can actually be encoded: a lone surrogate (JSON
    \\ud800 escape, or non-UTF8 argv bytes via surrogateescape) is a
    str no UTF-8 writer can emit, so a hash-correct snapshot carrying
    one in message/author/origin verified clean, then crashed log
    with UnicodeEncodeError instead of refusing on load."""
    return isinstance(s, str) \
        and not any(0xD800 <= ord(c) <= 0xDFFF for c in s)


def no_ctrl(s, allow: str = "") -> bool:
    """clean_str plus no terminal controls: ESC/CR/BEL in a message,
    author, origin or den owner would drive the reader's terminal
    or forge log lines, so a hash-correct doc carrying one must
    refuse like a surrogate. Message bodies may keep newline/tab
    (migrated git history has them); names may not."""
    return clean_str(s) and not any(
        (ord(c) < 32 and c not in allow) or 127 <= ord(c) < 160
        for c in s)


def disp(s) -> str:
    """Echo a crafted name in an error/problem without emitting the
    control or surrogate bytes that made it crafted."""
    s = str(s)
    return s if no_ctrl(s) else ascii(s)


def safe_hash(h) -> bool:
    """Blob ids are bare sha256 hex; anything else is a path in disguise."""
    return isinstance(h, str) and len(h) == 64 \
        and all(c in "0123456789abcdef" for c in h)


def snap_doc_ok(doc, sid: str | None = None) -> bool:
    """Snapshot field types, shared by load and verify so a crafted
    hash-correct doc cannot crash expand (huge t, short o) or verify
    clean while load refuses it. v1 long and v2 short both pass, but
    never mixed: a doc carrying both forms (f plus files, p plus
    parents, ...) or an unknown key has fields every reader silently
    ignores, so a second manifest/parent/message could hide in it
    while verify stays clean. A stored inner id (v1) must name this
    doc, not some other snapshot."""
    if not isinstance(doc, dict):
        return False
    keys = set(doc)
    v2 = {"p", "b", "m", "a", "t", "f", "o", "id"}
    v1 = {"parents", "branch", "message", "author", "time", "files",
          "origin", "id"}
    if not (keys <= v2 or keys <= v1):
        return False
    if "id" in doc and doc["id"] != sid:
        return False
    files = doc.get("f", doc.get("files", {}))
    parents = doc.get("p", doc.get("parents", []))
    t = doc.get("t")
    origin_ok = all(
        (isinstance(v, list) and len(v) == 2
         and all(no_ctrl(x) for x in v))
        or (isinstance(v, dict)
            and all(no_ctrl(k) and no_ctrl(x)
                    for k, x in v.items()))
        for k in ("o", "origin") if k in doc for v in (doc[k],))
    # core fields must be present (v2 m/a/t/f or v1 long form): a
    # hash-correct {} or partial doc is crafted, not a snapshot.
    # Manifest entries must be safe paths to bare blob hashes and
    # parents unique, so load refuses what verify would only report.
    core = all(k in doc for k in ("m", "a", "t", "f")) \
        or all(k in doc for k in ("message", "author", "time", "files"))
    branch = doc.get("b", doc.get("branch"))
    return core \
        and isinstance(files, dict) \
        and all(safe_rel(rel) and safe_hash(h)
                for rel, h in files.items()) \
        and not tree_conflicts(files) \
        and isinstance(parents, list) \
        and all(safe_hash(p) for p in parents) \
        and len(set(parents)) == len(parents) \
        and (branch is None
             or (isinstance(branch, str) and safe_branch(branch))) \
        and all(no_ctrl(doc.get(k, ""), "\n\t")
                for k in ("m", "message")) \
        and all(no_ctrl(doc.get(k, ""))
                for k in ("a", "author", "b", "branch", "time")) \
        and ("t" not in doc or (isinstance(t, int)
                                and not isinstance(t, bool)
                                and 0 <= t <= 253402300799)) \
        and origin_ok


def safe_branch(name: str) -> bool:
    # a branch name is one filename component under branches/, so
    # past 255 bytes it can never exist: branch create crashed with
    # ENAMETOOLONG, a hash-correct snapshot carrying b=<300 chars>
    # loaded and verified clean, and HEAD naming one was accepted
    # as a branch. Byte length, not chars: unicode names hit the
    # component cap sooner. Checked last, after the alnum test has
    # excluded surrogates encode() would choke on.
    return bool(name) and name != "HEAD" and ".." not in name \
        and all(c.isalnum() or c in "._-" for c in name) \
        and name[0].isalnum() and len(name.encode()) <= 255


def _no_dup_keys(pairs):
    """json object_pairs_hook: duplicate keys are last-wins in plain
    json.loads, so a crafted doc could hide a first message, manifest
    entry, basket entry or den format that no reader ever sees while
    the parsed doc still hash-matches and verifies clean."""
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"dup:{k}")
        out[k] = v
    return out


def read_json(path: Path, default):
    if path.is_symlink():
        raise PawError(f"!symlink:{disp(path.name)}")
    if not path.exists():
        return default
    if not path.is_file():
        raise PawError(f"!json:{disp(path.name)}")
    try:
        if path.stat().st_size > MAX_JSON_BYTES:
            raise PawError(f"!json:{disp(path.name)}")
        with path.open("rb") as f:
            raw = f.read(MAX_JSON_BYTES + 1)
        if len(raw) > MAX_JSON_BYTES:
            raise PawError(f"!json:{disp(path.name)}")
        return json.loads(raw.decode("utf-8"),
                          object_pairs_hook=_no_dup_keys)
    except (ValueError, UnicodeDecodeError, OSError, RecursionError):
        # RecursionError: a crafted deeply nested doc (den, basket or
        # snapshot) blows the JSON decoder stack; that is a bad doc
        # to refuse/report, not a crash escaping every read path.
        raise PawError(f"!json:{disp(path.name)}")


def refuse_squat(path: Path, kind: str = "tmp") -> None:
    """A crafted non-file squatting on a den write target or its
    atomic-write temp: writing to a FIFO blocks forever, a directory
    crashes with IsADirectoryError, a link escapes. Only a regular
    file (or nothing) may sit there; refuse before any write."""
    if path.is_symlink():
        raise PawError(f"!symlink:{disp(path.name)}")
    if path.exists() and not path.is_file():
        raise PawError(f"!{kind}:{disp(path.name)}")


def write_text(path: Path, text: str) -> None:
    """Den metadata write: never write through a planted symlink,
    and never block/crash on a FIFO/directory squatting on HEAD
    or a branch file in a crafted half-made den."""
    if path.parent.is_symlink():
        raise PawError(f"!symlink:{disp(path.name)}")
    if not path.parent.is_dir():
        # a deleted branches/ (or den) is crafted state like a
        # missing basket: refuse, never FileNotFound-crash the
        # branch-tip/HEAD write or silently recreate the store
        raise PawError(f"!den-dir:{disp(path.parent.name)}")
    refuse_squat(path, "text")
    path.write_text(text, encoding="utf-8")


def read_text(path: Path, limit: int = MAX_TEXT_BYTES) -> str:
    if path.is_symlink() or path.parent.is_symlink():
        raise PawError(f"!symlink:{disp(path.name)}")
    if not path.is_file():
        raise PawError(f"!no-file:{disp(path.name)}")
    try:
        if path.stat().st_size > limit:
            raise PawError(f"!text:{disp(path.name)}")
        with path.open("rb") as f:
            raw = f.read(limit + 1)
        if len(raw) > limit:
            raise PawError(f"!text:{disp(path.name)}")
        return raw.decode("utf-8")
    except (UnicodeDecodeError, OSError):
        raise PawError(f"!text:{disp(path.name)}")


def write_json(path: Path, obj) -> None:
    if path.parent.is_symlink():
        raise PawError(f"!symlink:{path.parent.name}")
    if not path.parent.is_dir():
        # no silent heal: init creates the skeleton first, so a
        # missing snapshots/ or den here is crafted state that
        # verify reports as !den-dir; recreating an empty store
        # under a live branch tip would orphan the history
        raise PawError(f"!den-dir:{disp(path.parent.name)}")
    tmp = path.with_suffix(path.suffix + ".tmp")
    # a FIFO/directory squatting on the temp (basket.json.tmp in a
    # crafted den) blocked add/checkout forever or crashed it, and
    # a directory squatting on the destination crashed the replace;
    # verify called such a den clean. Refuse before touching either.
    refuse_squat(tmp)
    if path.is_dir() and not path.is_symlink():
        raise PawError(f"!json:{disp(path.name)}")
    tmp.write_text(json.dumps(obj,sort_keys=True,separators=(",",":"))+"\n",encoding="utf-8")
    tmp.replace(path)


# --------------------------------------------------------------------------
# repository
# --------------------------------------------------------------------------

class Repo:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.den = self.root / DEN
        # a symlinked den (or den subdir) would read/write outside root
        for p in (self.den, self.den / "branches",
                  self.den / "snapshots", self.den / "blobs"):
            if p.is_symlink():
                raise PawError(f"!symlink:{p.name}")

    # -- discovery ------------------------------------------------------
    def check_den(self) -> None:
        """den.json is the format marker: a crafted, future-format or
        non-file marker must refuse, never verify clean or silently
        fall through to an ancestor den and write to the wrong repo.
        Form purity like snapshots: v2 is {"f":2} (hub adds
        "o":owner), v1 {"format":1,"tool":..,"created":..} (owner
        alias seen in the wild), never mixed. A marker carrying both
        f and format, both o and owner, an unknown key, or a format
        value from the other era ({"f":1}, {"format":2}) has fields
        every reader silently ignores, so a second format/owner
        could hide in it while find opens it and verify stays clean."""
        p = self.den / "den.json"
        if p.is_symlink():
            raise PawError("!symlink:den.json")
        if not p.is_file():
            raise PawError("!den")
        meta = read_json(p, None)
        if not isinstance(meta, dict):
            raise PawError("!den")
        keys = set(meta)
        if keys <= {"f", "o"}:
            ok = type(meta.get("f")) is int and meta["f"] == 2 \
                and no_ctrl(meta.get("o", ""))
        elif keys <= {"format", "tool", "created", "owner"}:
            created = meta.get("created", "")
            try:
                stamp_ok = not created or time.strftime(
                    "%Y-%m-%dT%H:%M:%SZ",
                    time.strptime(created, "%Y-%m-%dT%H:%M:%SZ")) == created
            except (ValueError, TypeError):
                stamp_ok = False
            ok = type(meta.get("format")) is int and meta["format"] == 1 \
                and all(no_ctrl(meta.get(k, ""))
                        for k in ("tool", "owner")) \
                and stamp_ok
        else:
            ok = False
        if not ok:
            raise PawError("!den")

    @classmethod
    def find(cls, start: Path | None = None) -> "Repo":
        here = (start or Path.cwd()).resolve()
        for candidate in [here, *here.parents]:
            # any .pawsnap entry stops the climb, not only a marker:
            # an empty/half-made den dir, or a file/FIFO/link squatting
            # on the den name with no den.json behind it, fell through
            # to an ancestor den, so status/add inside it silently
            # read and staged into the parent repo. Refuse here like
            # a crafted marker; a plain subdir still finds its parent,
            # and init can still complete an empty den dir in place.
            if (candidate / DEN).exists() \
                    or (candidate / DEN).is_symlink():
                repo = cls(candidate)
                repo.check_den()
                return repo
        raise PawError("!no-den")

    @classmethod
    def init(cls, target: Path) -> "Repo":
        root = target.resolve()
        # the directory skeleton is crafted input too: a file/FIFO
        # squatting on the target, the den itself or a den subdir
        # crashed init with FileExistsError/NotADirectoryError
        # instead of refusing, unlike every other squatter. Refuse
        # in preflight, before a partial den blocks the retry.
        if root.exists() and not root.is_dir():
            raise PawError(f"!init:{disp(root.name)}")
        try:
            root.mkdir(parents=True, exist_ok=True)
        except OSError:
            raise PawError(f"!init:{disp(root.name)}")
        repo = cls(root)
        if (repo.den / "den.json").exists():
            raise PawError("!exists")
        if repo.den.exists() and not repo.den.is_dir():
            raise PawError(f"!den-dir:{DEN}")
        for sub in ("branches", "snapshots", "blobs"):
            p = repo.den / sub
            if p.exists() and not p.is_dir():
                raise PawError(f"!den-dir:{sub}")
        # preflight: a planted link or FIFO/directory squatter
        # anywhere in a half-made den must refuse before anything
        # is written through it or blocks on it, and before a
        # partial den makes every retry answer !exists
        for p in (repo.den / "den.json", repo.den / "HEAD",
                  repo.den / "branches" / DEFAULT_BRANCH,
                  repo.den / "basket.json",
                  repo.den / "den.json.tmp", repo.den / "basket.json.tmp"):
            refuse_squat(p)
        for sub in ("branches", "snapshots", "blobs"):
            (repo.den / sub).mkdir(parents=True, exist_ok=True)
        write_json(repo.den / "den.json", {"f": FORMAT})
        write_text(repo.den / "HEAD", DEFAULT_BRANCH + "\n")
        write_text(repo.den / "branches" / DEFAULT_BRANCH, "")
        write_json(repo.den / "basket.json", {})
        return repo

    # -- branches / head --------------------------------------------------
    def current_branch(self) -> str:
        branch = read_text(self.den / "HEAD").strip()
        if not safe_branch(branch):
            raise PawError(f"!branch:{disp(branch)}")
        return branch

    def set_head(self, branch: str) -> None:
        if not safe_branch(branch):
            raise PawError(f"!branch:{disp(branch)}")
        write_text(self.den / "HEAD", branch + "\n")

    def branches(self) -> list[str]:
        d = self.den / "branches"
        if d.exists() and not d.is_dir():
            raise PawError("!den-dir:branches")
        # only real branch files list: a crafted entry name (ESC,
        # newline) must never echo into the line protocol from a
        # plain branch listing; verify still reports the entry
        return sorted(p.name for p in d.iterdir()
                      if p.is_file() and not p.is_symlink()
                      and safe_branch(p.name)) if d.exists() else []

    def branch_tip(self, branch: str) -> str | None:
        if not safe_branch(branch):
            raise PawError(f"!branch:{disp(branch)}")
        p = self.den / "branches" / branch
        if p.is_symlink():
            raise PawError(f"!symlink:{disp(branch)}")
        if not p.exists():
            raise PawError(f"!no-branch:{disp(branch)}")
        tip = read_text(p).strip()
        # a crafted tip is a path in disguise (push reads snapshots/<tip>.json)
        if tip and not safe_hash(tip):
            raise PawError(f"!snap:{disp(branch)}")
        return tip or None

    def set_branch_tip(self, branch: str, snapshot_id: str) -> None:
        if not safe_branch(branch):
            raise PawError(f"!branch:{disp(branch)}")
        write_text(self.den / "branches" / branch, snapshot_id + "\n")

    def head_snapshot_id(self) -> str | None:
        return self.branch_tip(self.current_branch())

    # -- snapshots and blobs ---------------------------------------------
    def load_snapshot(self, snapshot_id: str) -> dict:
        # allow unambiguous prefixes, like a short pawprint; ids are hex
        if not snapshot_id or len(snapshot_id) > 64 \
                or any(c not in "0123456789abcdef" for c in snapshot_id):
            raise PawError(f"!no-snap:{disp(snapshot_id)}")
        matches = [p.stem for p in (self.den / "snapshots").glob("*.json")
                   if p.stem.startswith(snapshot_id)]
        if not matches:
            raise PawError(f"!no-snap:{disp(snapshot_id)}")
        if len(matches) > 1:
            raise PawError(f"!ambig:{disp(snapshot_id)}")
        doc = read_json(self.den / "snapshots" / f"{matches[0]}.json", {})
        # the filename is the id, and the id is the hash of the doc:
        # a renamed or edited snapshot must refuse on every read path
        # (log/show/checkout/commit-parent/push), not only in verify.
        # Field types are checked too (snap_doc_ok), so a crafted doc
        # cannot crash history or smuggle a bad parent/blob/time/origin
        # past the readers. The filename itself is crafted input too:
        # a stem carrying ESC/newline or non-UTF8 bytes (surrogateescape)
        # must echo escaped in load/verify errors, never raw into the
        # line protocol or crash the verify print.
        if not snap_doc_ok(doc, matches[0]) or not safe_hash(matches[0]) \
                or sha256_hex(canonical(
                    {k: v for k, v in doc.items() if k != "id"})) != matches[0]:
            raise PawError(f"!snap:{disp(matches[0][:8])}")
        return expand(doc, matches[0])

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
        if p.is_symlink():
            raise PawError(f"!symlink:{h[:8]}")
        if p.exists() and not p.is_file():
            raise PawError(f"!blob:{h[:8]}")
        # an existing blob whose bytes no longer hash to its name is
        # corrupt, not a cache hit: repair it from the data in hand
        if not p.exists() or file_sha256(p) != h:
            if not p.parent.is_dir():
                # a deleted blobs/ crashed add with FileNotFound
                # on the temp write instead of refusing
                raise PawError(f"!den-dir:{disp(p.parent.name)}")
            tmp = p.with_suffix(".tmp")
            refuse_squat(tmp)  # FIFO blob temp blocks, dir crashes
            tmp.write_bytes(data)
            tmp.replace(p)
        return h

    def read_blob(self, h: str) -> bytes:
        if not safe_hash(h):
            raise PawError(f"!blob-hash:{disp(str(h)[:8])}")
        p = self.den / "blobs" / h
        if p.is_symlink() or not p.is_file():
            raise PawError(f"!no-blob:{h[:8]}")
        data = p.read_bytes()
        if sha256_hex(data) != h:
            raise PawError(f"!blob:{h[:8]}")
        return data

    def link_parent(self, rel: str) -> bool:
        """True if an existing parent component of rel is a symlink,
        so writing/removing root/rel would escape the worktree."""
        cur = self.root
        for part in rel.split("/")[:-1]:
            cur = cur / part
            if cur.is_symlink():
                return True
            if not cur.exists():
                return False
        return False

    def read_worktree(self, rel: str) -> bytes:
        p = self.root / rel
        if p.is_symlink() or self.link_parent(rel) or not p.is_file():
            return b""
        return p.read_bytes()

    # -- basket (staging area) -------------------------------------------
    def _basket_raw(self) -> dict[str, str]:
        # init/hub/migrate always create basket.json, so a missing
        # one is crafted den state, not an empty staging area: the
        # old {} default verified clean and let commit silently wipe
        # the whole manifest into an empty snapshot.
        p = self.den / "basket.json"
        if not p.is_symlink() and not p.is_file():
            raise PawError("!basket")
        basket = read_json(p, {})
        if not isinstance(basket, dict):
            raise PawError("!basket")
        return basket

    def basket(self) -> dict[str, str]:
        # form, not just presence: a crafted entry (traversal or
        # ESC path, non-hash value, file-also-directory tree) was
        # only refused by commit/verify, while status echoed the
        # raw path into the line protocol, add silently carried
        # the entry into the rewritten basket and staged diff
        # printed it in headers. Refuse on every read like a
        # crafted snapshot manifest; verify reads raw to report
        # each problem. Blob existence stays commit/verify's job,
        # so a ghost/corrupt staged blob can still be re-added.
        basket = self._basket_raw()
        for rel, h in sorted(basket.items()):
            if not safe_rel(rel):
                raise PawError(f"!basket-path:{disp(rel)}")
            if not safe_hash(h):
                raise PawError(f"!basket-hash:{disp(rel)}")
        conflicts = tree_conflicts(basket)
        if conflicts:
            raise PawError(f"!basket-tree:{disp(conflicts[0])}")
        return basket

    def set_basket(self, manifest: dict[str, str]) -> None:
        write_json(self.den / "basket.json", manifest)

    # -- worktree ---------------------------------------------------------
    def ignore_patterns(self) -> list[str]:
        p = self.root / ".pawignore"
        if p.is_symlink() or not p.exists():
            return []
        if not p.is_file():
            raise PawError("!ignore")
        try:
            lines = read_text(p, MAX_IGNORE_BYTES).splitlines()
        except PawError:
            raise PawError("!ignore")
        return [line.strip() for line in lines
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
            kept = []
            for d in dirnames:
                if d in ALWAYS_SKIP:
                    continue
                dpath = Path(dirpath) / d
                if len(dpath.as_posix().encode()) >= 4096:
                    # past PATH_MAX even lstat crashes ENAMETOOLONG,
                    # and walk would silently omit everything under
                    # it; refuse unless ignored
                    if not self.is_ignored(
                            dpath.relative_to(self.root).as_posix(),
                            patterns):
                        raise PawError("!path:unsafe")
                    continue
                if not dpath.is_symlink():
                    kept.append(d)
            dirnames[:] = kept
            for name in filenames:
                full = Path(dirpath) / name
                rel = full.relative_to(self.root).as_posix()
                if self.is_ignored(rel, patterns):
                    continue
                if len(full.as_posix().encode()) < 4096 and (
                        full.is_symlink() or not full.is_file()):
                    # links and special files (FIFO/socket/device) are
                    # not stored; reading a FIFO would block forever.
                    # Past PATH_MAX this lstat itself crashes, so the
                    # length is judged before touching the entry.
                    continue
                if not no_ctrl(rel):
                    # a name the line protocol cannot print without
                    # forging lines or driving the terminal (ESC,
                    # newline, non-UTF8 bytes) refuses, never lists
                    raise PawError("!path:control")
                if not safe_rel(rel) \
                        or len(full.as_posix().encode()) >= 4096:
                    # a name no manifest may hold (backslash, or a
                    # path past PATH_MAX once this root is prefixed)
                    # listed as plain untracked, then add-all failed
                    # on it after storing earlier blobs, and stat or
                    # hashing the root-overflow path crashed status
                    # with ENAMETOOLONG. Refuse in the scan like a
                    # control name; an ignored one is skipped above,
                    # so .pawignore stays the escape hatch.
                    raise PawError("!path:unsafe")
                found.append(rel)
        return sorted(found)

    def worktree_manifest(self) -> dict[str, str]:
        return {rel: file_sha256(self.root / rel)
                for rel in self.worktree_files()}


# --------------------------------------------------------------------------
# operations
# --------------------------------------------------------------------------

def op_add(repo: Repo, paths: list[str]) -> list[str]:
    refuse_squat(repo.den / "basket.json.tmp")  # before storing blobs
    basket = repo.basket()
    patterns = repo.ignore_patterns()
    added = []
    targets: list[str] = []
    for raw in paths:
        if raw in (".", "./"):
            targets.extend(repo.worktree_files())
            # deletions of tracked files are staged too, and a tracked
            # file replaced by a symlink or special file (FIFO etc.)
            # counts as deleted, never read (a FIFO read blocks)
            targets.extend(p for p in basket
                           if not (repo.root / p).is_file()
                           or (repo.root / p).is_symlink())
            continue
        if (Path.cwd() / raw).is_symlink():
            raise PawError(f"!symlink:{disp(raw)}")
        if (Path.cwd() / raw).exists() \
                and not (Path.cwd() / raw).is_file() \
                and not (Path.cwd() / raw).is_dir():
            raise PawError(f"!special:{disp(raw)}")
        p = (Path.cwd() / raw).resolve()
        try:
            rel = p.relative_to(repo.root).as_posix()
        except ValueError:
            raise PawError(f"!outside:{disp(raw)}")
        if p.is_dir():
            targets.extend(f for f in repo.worktree_files()
                           if f == rel or f.startswith(rel + "/"))
        elif p.is_file():
            if repo.is_ignored(rel, patterns):
                raise PawError(f"!ignored:{disp(rel)}")
            targets.append(rel)
        elif rel in basket:
            targets.append(rel)  # staging a deletion
        else:
            raise PawError(f"!no-file:{disp(raw)}")
    for rel in sorted(set(targets)):
        if not safe_rel(rel) or repo.link_parent(rel):
            raise PawError(f"!path:{disp(rel)}")
        full = repo.root / rel
        if full.is_file() and not full.is_symlink():
            h = repo.store_blob(full.read_bytes())
            if basket.get(rel) != h:
                basket[rel] = h
                added.append(rel)
        elif rel in basket:
            del basket[rel]
            added.append("-" + rel)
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
    # never mint a snapshot load would refuse: non-UTF8 argv bytes
    # arrive as surrogates and would crash every later log print,
    # and ESC/CR would drive the reader's terminal from log
    if not no_ctrl(message, "\n\t") or not no_ctrl(author):
        raise PawError("!text")
    # the whole skeleton must stand before anything is written:
    # a deleted subdir is crafted den state (verify: !den-dir),
    # so commit refuses in preflight instead of crashing on the
    # branch-tip write after the snapshot landed, silently
    # recreating an empty snapshots/ under an empty tip, or
    # committing a deletion-only basket with no blob store left
    for sub in ("branches", "snapshots", "blobs"):
        if (repo.den / sub).is_symlink():
            raise PawError(f"!symlink:{sub}")
        if not (repo.den / sub).is_dir():
            raise PawError(f"!den-dir:{sub}")
    basket = repo.basket()
    if not isinstance(basket, dict):
        raise PawError("!basket")
    conflicts = tree_conflicts(basket)
    if conflicts:
        raise PawError(f"!path:{disp(conflicts[0])}")
    for rel, h in sorted(basket.items()):
        if not safe_rel(rel):
            raise PawError(f"!path:{disp(rel)}")
        if not safe_hash(h):
            raise PawError(f"!blob-hash:{disp(str(h)[:8])}")
        # a crafted basket must not commit a ghost or corrupt blob
        # into history: every staged blob must exist and hash true
        repo.read_blob(h)
    parent = repo.head_snapshot_id()
    if parent is not None and repo.manifest_of(parent) == basket:
        raise PawError("!same")
    if parent is None and not basket:
        raise PawError("!empty")
    doc = {"m": message, "a": author, "t": int(time.time()), "f": basket}
    if parent: doc["p"] = [parent]
    if repo.current_branch() != DEFAULT_BRANCH: doc["b"] = repo.current_branch()
    sid = sha256_hex(canonical(doc))
    write_json(repo.den / "snapshots" / f"{sid}.json", doc)
    repo.set_branch_tip(repo.current_branch(), sid)
    return expand(doc, sid)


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
            chunks.append(f"!bin:{rel}\n")
            continue
        chunks.extend(difflib.unified_diff(
            old_lines, new_lines,
            fromfile=f"{old_label}/{rel}", tofile=f"{new_label}/{rel}"))
    return "".join(chunks)


def op_checkout(repo: Repo, ref: str, force: bool = False) -> str:
    # the basket rewrite lands after the worktree is touched, so a
    # squatted basket temp must refuse here, not half-check-out
    refuse_squat(repo.den / "basket.json.tmp")
    is_branch = ref in repo.branches()
    target_id = repo.resolve(ref)
    target = repo.manifest_of(target_id)
    current_tracked = set(repo.basket()) | set(repo.manifest_of(repo.head_snapshot_id()))
    # preflight before touching the worktree: a crafted snapshot must
    # not write outside the root (../, absolute, .pawsnap/, .git/),
    # and a missing blob must not leave a half-checked-out tree
    for rel in sorted(set(target) | current_tracked):
        # root-aware PATH_MAX: a rel under the cap can still overflow
        # once this root is prefixed; refuse before touching anything
        if not safe_rel(rel) \
                or len((repo.root / rel).as_posix().encode()) >= 4096 \
                or repo.link_parent(rel):
            raise PawError(f"!path:{disp(rel)}")
        # a directory sitting at a tracked/target file path (or a
        # non-directory blocking a parent component) must refuse in
        # preflight, not crash unlink/mkdir midway through checkout
        p = repo.root / rel
        if p.is_dir() and not p.is_symlink():
            raise PawError(f"!path:{disp(rel)}")
        cur = repo.root
        for part in rel.split("/")[:-1]:
            cur = cur / part
            if cur.exists() and not cur.is_dir():
                raise PawError(f"!path:{disp(rel)}")
    # a crafted basket holding both a file and a path under it must
    # refuse here, before removal unlinks a directory and crashes
    conflicts = tree_conflicts(current_tracked)
    if conflicts:
        raise PawError(f"!path:{disp(conflicts[0])}")
    for h in sorted(set(target.values()), key=str):
        # existence is not enough: a corrupt blob must refuse here,
        # before any worktree file is removed or overwritten
        repo.read_blob(h)
    st = status(repo)
    if not force and (st["staged"] or st["unstaged"]):
        raise PawError("!dirty:" + ",".join(disp(x) for x in st["staged"] + st["unstaged"]))
    if not force:
        work = repo.worktree_manifest()
        clash = [rel for rel in st["untracked"]
                 if rel in target and work.get(rel) != target[rel]]
        if clash:
            raise PawError("!dirty:" + ",".join(disp(x) for x in clash))
    # remove tracked files that the target snapshot does not have
    for rel in sorted(current_tracked - set(target)):
        p = repo.root / rel
        if p.exists() or p.is_symlink():
            p.unlink()
    for rel, h in sorted(target.items()):
        p = repo.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if p.is_symlink() or (p.exists() and not p.is_file()):
            # replace the link/special file itself: writing through a
            # symlink escapes, writing to a FIFO blocks forever
            p.unlink()
        p.write_bytes(repo.read_blob(h))
    repo.set_basket(dict(target))
    if is_branch:
        repo.set_head(ref)
        return f"@{ref}"
    return f"@{(target_id or '0')[:8]}"


def op_verify(repo: Repo) -> list[str]:
    problems = []
    try:
        repo.check_den()
    except PawError as exc:
        problems.append(str(exc))
    # HEAD, branches and basket are den state too: a crafted tip,
    # dangling parent or staged ghost blob must not verify clean
    try:
        head = repo.current_branch()
        if head not in repo.branches():
            problems.append(f"!no-branch:{head}")
    except PawError as exc:
        problems.append(str(exc))
    for sub in ("branches", "snapshots", "blobs"):
        # HEAD check above may already report branches; once is enough
        if not (repo.den / sub).is_dir() \
                and f"!den-dir:{sub}" not in problems:
            problems.append(f"!den-dir:{sub}")
    # atomic-write temps are den state too: a FIFO/directory/link
    # squatting on *.tmp verified clean, then blocked or crashed
    # the next add/commit/checkout; report it escaped, never raw
    for d in (repo.den, repo.den / "snapshots", repo.den / "blobs"):
        if d.is_dir():
            for tp in sorted(d.glob("*.tmp")):
                if tp.is_symlink() or not tp.is_file():
                    problems.append(f"!tmp:{disp(tp.name)}")
    try:
        repo.ignore_patterns()
    except PawError as exc:
        problems.append(str(exc))
    branches_dir = repo.den / "branches"
    if branches_dir.is_dir():
        for bp in sorted(branches_dir.iterdir()):
            if bp.is_symlink():
                problems.append(f"!symlink:{disp(bp.name)}")
                continue
            if not bp.is_file() or not safe_branch(bp.name):
                problems.append(f"!branch:{disp(bp.name)}")
                continue
            try:
                tip = read_text(bp).strip()
            except PawError:
                # non-UTF8 or oversize tip: report like a bad tip,
                # never read a sparse squatter whole to find out
                problems.append(f"!snap:{disp(bp.name)}")
                continue
            if tip and not safe_hash(tip):
                problems.append(f"!snap:{disp(bp.name)}")
            elif tip and not (repo.den / "snapshots" / f"{tip}.json").is_file():
                problems.append(f"!no-snap:{disp(bp.name)}:{tip[:8]}")
    referenced: set[str] = set()
    try:
        basket = repo._basket_raw()
    except PawError:
        problems.append("!basket")
        basket = {}
    for rel in tree_conflicts(basket):
        problems.append(f"!basket-tree:{disp(rel)}")
    for rel, h in sorted(basket.items()):
        if not safe_rel(rel):
            problems.append(f"!basket-path:{disp(rel)}")
        if not safe_hash(h):
            problems.append(f"!basket-hash:{disp(rel)}")
            continue
        referenced.add(h)
        blob = repo.den / "blobs" / h
        if blob.is_symlink() or not blob.is_file() \
                or file_sha256(blob) != h:
            problems.append(f"!basket-blob:{disp(rel)}")
    for snap_path in sorted((repo.den / "snapshots").glob("*.json")):
        if snap_path.is_symlink():
            problems.append(f"!symlink:{disp(snap_path.stem[:8])}")
            continue
        try:
            snap = read_json(snap_path, {})
        except PawError:
            problems.append(f"!json:{disp(snap_path.stem[:8])}")
            continue
        if not isinstance(snap, dict) \
                or not isinstance(snap.get("f", snap.get("files", {})), dict):
            problems.append(f"!snap:{disp(snap_path.stem[:8])}")
            continue
        body = {k: v for k, v in snap.items() if k != "id"}
        if not safe_hash(snap_path.stem) \
                or not snap_doc_ok(snap, snap_path.stem) \
                or sha256_hex(canonical(body)) != snap_path.stem:
            problems.append(f"!snap:{disp(snap_path.stem[:8])}")
        parents = snap.get("p", snap.get("parents", []))
        if isinstance(parents, list):
            for parent in parents:
                if not safe_hash(parent):
                    problems.append(f"!parent:{disp(snap_path.stem[:8])}")
                elif not (repo.den / "snapshots" / f"{parent}.json").is_file():
                    problems.append(
                        f"!no-parent:{disp(snap_path.stem[:8])}:{parent[:8]}")
        for rel, h in snap.get("f", snap.get("files", {})).items():
            if not safe_rel(rel):
                problems.append(f"!path:{disp(rel)}")
            if not safe_hash(h):
                problems.append(f"!blob-hash:{disp(rel)}")
                continue
            referenced.add(h)
            blob = repo.den / "blobs" / h
            if blob.is_symlink() or not blob.is_file():
                problems.append(f"!no-blob:{h[:8]}:{disp(rel)}")
            elif file_sha256(blob) != h:
                problems.append(f"!blob:{h[:8]}:{disp(rel)}")
    # the snapshot store itself is den state too: only *.json
    # entries were checked, so a stray file, FIFO, directory, link
    # or ESC/non-UTF8 name beside the snapshots verified clean,
    # though no op can create one. A regular stray .tmp stays
    # clean (non-file temps reported above), as in the blob store.
    snaps_dir = repo.den / "snapshots"
    if snaps_dir.is_dir() and not snaps_dir.is_symlink():
        for sp in sorted(snaps_dir.iterdir(), key=lambda p: p.name):
            if sp.name.endswith(".json") or sp.name.endswith(".tmp"):
                continue
            problems.append(f"!snap:{disp(sp.name[:8])}")
    # the blob store itself is den state: only referenced blobs
    # were checked, so an unreferenced corrupt blob, a malformed
    # or ESC/non-UTF8 entry name, or a FIFO/directory/link named
    # like a hash verified clean, though no op can create one and
    # store/read refuse it later. A valid unreferenced blob is
    # normal (add, then stage the deletion) and stays clean, as
    # does a regular stray .tmp (non-file temps reported above).
    blobs_dir = repo.den / "blobs"
    if blobs_dir.is_dir() and not blobs_dir.is_symlink():
        for bp in sorted(blobs_dir.iterdir(), key=lambda p: p.name):
            if bp.name.endswith(".tmp") or bp.name in referenced:
                continue  # referenced already reported per path
            if bp.is_symlink() or not bp.is_file() \
                    or not safe_hash(bp.name) \
                    or file_sha256(bp) != bp.name:
                problems.append(f"!blob:{disp(bp.name[:8])}")
    # the den root itself is den state too: only the known entries
    # were checked, so a stray file, FIFO, directory, link or
    # ESC/non-UTF8 name beside den.json/HEAD/basket.json verified
    # clean, though no op can create one. Known entries report
    # above, a regular stray .tmp stays clean (non-file temps
    # reported above), as in the snapshot and blob stores.
    if repo.den.is_dir() and not repo.den.is_symlink():
        known = {"den.json", "HEAD", "basket.json",
                 "branches", "snapshots", "blobs"}
        for dp in sorted(repo.den.iterdir(), key=lambda p: p.name):
            if dp.name in known or dp.name.endswith(".tmp"):
                continue
            problems.append(f"!den:{disp(dp.name)}")
    return problems


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def author_default() -> str:
    return os.environ.get("PAW_AUTHOR") or os.environ.get("USER") or "puppy"


def op_push(repo: Repo, target: str) -> str:
    """p <hub-url>/<den>: POST head snapshot+blobs, compact envelope."""
    sid = repo.head_snapshot_id()
    if not sid: raise PawError("!empty")
    repo.load_snapshot(sid)  # never push a doc whose id lies about it
    raw = read_json(repo.den / "snapshots" / f"{sid}.json", {})
    raw.pop("id", None)
    files = raw.get("f", raw.get("files", {}))
    body = {"b": repo.current_branch(), "s": raw,
            "bl": {h: base64.b64encode(repo.read_blob(h)).decode()
                   for h in sorted(set(files.values()))}}
    req = urllib.request.Request(
        target.rstrip("/") + "/api/v1/dens/" + target.rstrip("/").rsplit("/",1)[-1] + "/snapshots"
        if "/api/v1/" not in target else target,
        data=canonical(body), headers={"Content-Type": "application/json",
        **({"Authorization": "Bearer " + os.environ["PAW_TOKEN"]} if os.environ.get("PAW_TOKEN") else {})})
    # target form is <hub-base>/<den>; rebuild cleanly:
    base, den = target.rstrip("/").rsplit("/", 1)
    req.full_url = f"{base}/api/v1/dens/{den}/snapshots"
    try:
        with urllib.request.urlopen(req) as r: r.read()
    except Exception as e:
        raise PawError(f"!push:{getattr(e,'code',e)}")
    return sid[:8]


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    human = "-H" in argv; argv = [a for a in argv if a != "-H"]
    if not argv or argv[0] in ("?", "-h", "--help"):
        print(HELP if not human else
              "paw i init | a add | s status | c commit <msg> | l log | d diff [-s] | "
              "b branch | o checkout [-f] | w show | v verify | p push <hub>/<den>\n"
              "out: .=none/clean +=added -=removed S/U/?=staged/unstaged/untracked "
              "@ref ok !err; ids 8 chars; -H human, long names also work")
        return 0
    argv[0] = ALIAS.get(argv[0], argv[0])
    parser = argparse.ArgumentParser(prog="paw", add_help=False)
    sub = parser.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("init"); q.add_argument("path", nargs="?", default=".")
    q = sub.add_parser("add"); q.add_argument("paths", nargs="+")
    sub.add_parser("status")
    q = sub.add_parser("commit"); q.add_argument("-m", "--message")
    q.add_argument("-a", "--author", default=author_default()); q.add_argument("msg", nargs="*")
    q = sub.add_parser("log"); q.add_argument("--oneline", action="store_true"); q.add_argument("ref", nargs="?", default="HEAD")
    q = sub.add_parser("diff"); q.add_argument("-s", "--staged", action="store_true"); q.add_argument("refs", nargs="*")
    q = sub.add_parser("branch"); q.add_argument("name", nargs="?")
    q = sub.add_parser("checkout"); q.add_argument("ref"); q.add_argument("-f", "--force", action="store_true")
    q = sub.add_parser("show"); q.add_argument("ref", nargs="?", default="HEAD")
    sub.add_parser("verify")
    q = sub.add_parser("push"); q.add_argument("target")
    args = parser.parse_args(argv)
    try:
        if args.cmd == "init":
            Repo.init(Path(args.path)); print(f"+{DEFAULT_BRANCH}"); return 0
        repo = Repo.find()
        if args.cmd == "add":
            added = op_add(repo, args.paths)
            print("\n".join(a if a.startswith("-") else "+" + a for a in added) or ".")
        elif args.cmd == "status":
            st = status(repo)
            lines = [f"S:{x}" for x in st["staged"]] + [f"U:{x}" for x in st["unstaged"]] + [f"?:{x}" for x in st["untracked"]]
            print("\n".join(lines) or ".")
        elif args.cmd == "commit":
            msg = args.message or " ".join(args.msg)
            if not msg: raise PawError("!no-msg")
            print(op_commit(repo, msg, args.author)["id"][:8])
        elif args.cmd == "log":
            for snap in history(repo, repo.resolve(args.ref)):
                print(f"{snap['id'][:8]} {snap['message']}" if not human else
                      f"{snap['id']} {snap['author']} {snap['time']} {snap['message']}")
        elif args.cmd == "diff":
            if len(args.refs) == 2:
                a, b = (repo.manifest_of(repo.resolve(r)) for r in args.refs)
                out = diff_manifests(repo, a, b, "a", "b")
            elif len(args.refs) == 1:
                out = diff_manifests(repo, repo.manifest_of(repo.resolve(args.refs[0])),
                    repo.worktree_manifest(), "a", "b",
                    read_new=repo.read_worktree)
            elif args.staged:
                out = diff_manifests(repo, repo.manifest_of(repo.head_snapshot_id()), repo.basket(), "a", "b")
            else:
                out = diff_manifests(repo, repo.manifest_of(repo.head_snapshot_id()),
                    repo.worktree_manifest(), "a", "b",
                    read_new=repo.read_worktree)
            sys.stdout.write(out or ".\n")
        elif args.cmd == "branch":
            if args.name:
                if not safe_branch(args.name): raise PawError(f"!branch:{disp(args.name)}")
                # any squatter counts, not only a listable branch:
                # a directory or link at the name must refuse, not
                # crash write_text or be written through
                squat = repo.den / "branches" / args.name
                if squat.exists() or squat.is_symlink(): raise PawError(f"!exists:{disp(args.name)}")
                tip = repo.head_snapshot_id()
                if tip: repo.load_snapshot(tip)
                write_text(repo.den / "branches" / args.name, (tip + "\n") if tip else "")
                print(f"+{args.name}")
            else:
                for name in repo.branches():
                    print(("*" if name == repo.current_branch() else " ") + name)
        elif args.cmd == "checkout":
            print(op_checkout(repo, args.ref, force=args.force))
        elif args.cmd == "show":
            sid = repo.resolve(args.ref)
            repo.load_snapshot(sid)  # HEAD/branch refs skip load in resolve
            if human: print(json.dumps(repo.load_snapshot(sid), sort_keys=True, separators=(",", ":")))
            else: print(read_text(repo.den / "snapshots" / f"{sid}.json", MAX_JSON_BYTES).strip())
        elif args.cmd == "verify":
            problems = op_verify(repo)
            print("\n".join(problems) if problems else "ok")
            return 1 if problems else 0
        elif args.cmd == "push":
            print(op_push(repo, args.target))
    except PawError as exc:
        print(str(exc), file=sys.stderr); return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""PawSnap Hub - agent-first hosting for PawSnap dens.

Original Antler & Paw Labs code, Python 3 standard library only.
A den is a directory holding a .pawsnap/ store (format v1, see the
antlerpaw/pawsnap repository): snapshot JSON documents, a SHA-256 blob
store, branch tip files and a HEAD file. The hub reads and writes that
format directly, so anything pushed here can be checked out with the
paw CLI and anything made with paw can be served here.

Agent-first means: every fact the web UI shows is also plain JSON at
/api/v1, writes are one JSON POST, there is no login wall for reads,
and /llms.txt plus /agents.json describe the whole surface in text an
agent can follow without scraping HTML.
"""
from __future__ import annotations

import argparse
import base64
import difflib
import hashlib
import json
import os
import re
import secrets
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

DEN = ".pawsnap"
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
BRANCH_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,63}$")
HASH_RE = re.compile(r"^[0-9a-f]{64}$")
TEXT_CAP = 200_000          # bytes of file text embedded in static export
DIFF_CAP = 40_000           # chars of diff embedded in static export
WEB_DIR = Path(__file__).resolve().parent


class HubError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def snapshot_id(doc: dict) -> str:
    body = {k: v for k, v in doc.items() if k != "id"}
    return sha256_hex(canonical(body))


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# --------------------------------------------------------------------------
# accounts (agent-first: one Bearer token per agent, hash only at rest)
# --------------------------------------------------------------------------

# Public registry shipped with the hub. Token hashes live in a private
# accounts file (PAWSNAP_HUB_ACCOUNTS), never in this repo.
PUBLIC_ACCOUNTS = [
    {"name": "cwel", "display": "cwel", "role": "code and proof"},
    {"name": "debil", "display": "debil", "role": "readability and names"},
    {"name": "pedal", "display": "pedał", "role": "lore and stamps"},
    {"name": "osaka", "display": "osaka", "role": "climate and phone playtest"},
]


def load_accounts(path: Path | None) -> dict[str, dict]:
    """Private accounts file: {name: {display, role, token_sha256}}."""
    if not path or not Path(path).exists():
        return {}
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data.get("accounts", data)


def public_accounts(private: dict[str, dict]) -> list[dict]:
    out = []
    seen = set()
    for acc in PUBLIC_ACCOUNTS:
        seen.add(acc["name"])
        out.append({**acc, "token_set": acc["name"] in private})
    for name, acc in sorted(private.items()):
        if name not in seen:
            out.append({"name": name, "display": acc.get("display", name),
                        "role": acc.get("role", ""), "token_set": True})
    return out


def create_account(path: Path, name: str, display: str = "",
                   role: str = "") -> str:
    """Create/rotate an account token. Returns the token once; only its
    SHA-256 is stored, so the operator hands it to that agent privately."""
    if not NAME_RE.match(name):
        raise HubError(f"bad account name: {name}")
    accounts = load_accounts(path)
    token = "paw_" + secrets.token_urlsafe(32)
    accounts[name] = {"display": display or name, "role": role,
                      "token_sha256": sha256_hex(token.encode()),
                      "created": now_iso()}
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps({"accounts": accounts}, indent=2,
                              sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return token


# --------------------------------------------------------------------------
# den store
# --------------------------------------------------------------------------

class Den:
    def __init__(self, root: Path):
        self.root = root
        self.store = root / DEN

    @property
    def name(self) -> str:
        return self.root.name

    @classmethod
    def create(cls, root: Path, owner: str = "") -> "Den":
        den = cls(root)
        if (den.store / "den.json").exists():
            raise HubError(f"den already exists: {root.name}", 409)
        for sub in ("branches", "snapshots", "blobs"):
            (den.store / sub).mkdir(parents=True, exist_ok=True)
        den._write_json(den.store / "den.json",
                        {"format": 1, "tool": "pawsnap", "created": now_iso(),
                         "owner": owner})
        (den.store / "HEAD").write_text("main\n", encoding="utf-8")
        (den.store / "branches" / "main").write_text("", encoding="utf-8")
        den._write_json(den.store / "basket.json", {})
        return den

    @staticmethod
    def _write_json(path: Path, obj) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n",
                       encoding="utf-8")
        tmp.replace(path)

    def exists(self) -> bool:
        return (self.store / "den.json").exists()

    def branches(self) -> dict[str, str | None]:
        out = {}
        d = self.store / "branches"
        if d.exists():
            for p in sorted(d.iterdir()):
                if p.is_file():
                    tip = p.read_text(encoding="utf-8").strip()
                    out[p.name] = tip or None
        return out

    def head_branch(self) -> str:
        p = self.store / "HEAD"
        return p.read_text(encoding="utf-8").strip() if p.exists() else "main"

    def snapshot_ids(self) -> list[str]:
        d = self.store / "snapshots"
        return sorted(p.stem for p in d.glob("*.json")) if d.exists() else []

    def load_snapshot(self, ref: str) -> dict:
        branches = self.branches()
        if ref == "HEAD":
            ref = branches.get(self.head_branch()) or ""
        elif ref in branches:
            ref = branches[ref] or ""
        matches = [sid for sid in self.snapshot_ids() if sid.startswith(ref)] \
            if ref else []
        if not matches:
            raise HubError(f"no such snapshot: {ref}", 404)
        if len(matches) > 1:
            raise HubError(f"ambiguous snapshot prefix: {ref}", 409)
        return json.loads((self.store / "snapshots" / f"{matches[0]}.json")
                          .read_text(encoding="utf-8"))

    def history(self, ref: str = "HEAD") -> list[dict]:
        out, seen = [], set()
        try:
            cur: dict | None = self.load_snapshot(ref)
        except HubError:
            return []
        while cur and cur["id"] not in seen:
            seen.add(cur["id"])
            out.append(cur)
            parents = cur.get("parents") or []
            cur = self.load_snapshot(parents[0]) if parents else None
        return out

    def read_blob(self, h: str) -> bytes:
        if not HASH_RE.match(h):
            raise HubError(f"bad blob hash: {h}", 400)
        p = self.store / "blobs" / h
        if not p.exists():
            raise HubError(f"missing blob: {h}", 404)
        return p.read_bytes()

    def file_bytes(self, ref: str, path: str) -> bytes:
        snap = self.load_snapshot(ref)
        h = snap.get("files", {}).get(path)
        if h is None:
            raise HubError(f"no such file in snapshot: {path}", 404)
        return self.read_blob(h)

    def verify(self) -> list[str]:
        problems = []
        for sid in self.snapshot_ids():
            snap = json.loads((self.store / "snapshots" / f"{sid}.json")
                              .read_text(encoding="utf-8"))
            if snapshot_id(snap) != snap.get("id") or snap.get("id") != sid:
                problems.append(f"snapshot id mismatch: {sid}")
            for rel, h in sorted(snap.get("files", {}).items()):
                blob = self.store / "blobs" / h
                if not blob.exists():
                    problems.append(f"missing blob {h[:12]} for {rel}")
                elif sha256_hex(blob.read_bytes()) != h:
                    problems.append(f"corrupt blob {h[:12]} for {rel}")
            for parent in snap.get("parents", []):
                if parent not in self.snapshot_ids():
                    problems.append(f"missing parent {parent[:12]} of {sid[:12]}")
        return problems

    def diff(self, a_ref: str, b_ref: str) -> str:
        a = self.load_snapshot(a_ref).get("files", {}) if a_ref != "empty" else {}
        b = self.load_snapshot(b_ref).get("files", {})
        chunks = []
        for rel in sorted(set(a) | set(b)):
            if a.get(rel) == b.get(rel):
                continue
            old = self.read_blob(a[rel]) if rel in a else b""
            new = self.read_blob(b[rel]) if rel in b else b""
            try:
                chunks.extend(difflib.unified_diff(
                    old.decode().splitlines(keepends=True),
                    new.decode().splitlines(keepends=True),
                    fromfile=f"a/{rel}", tofile=f"b/{rel}"))
            except UnicodeDecodeError:
                chunks.append(f"binary file differs: {rel}\n")
        return "".join(chunks)

    def summary(self) -> dict:
        hist = self.history()
        head = hist[0] if hist else None
        blobs = list((self.store / "blobs").iterdir()) \
            if (self.store / "blobs").exists() else []
        meta = {}
        try:
            meta = json.loads((self.store / "den.json")
                              .read_text(encoding="utf-8"))
        except Exception:
            pass
        return {
            "name": self.name,
            "owner": meta.get("owner", ""),
            "branches": self.branches(),
            "head_branch": self.head_branch(),
            "snapshots": len(self.snapshot_ids()),
            "blobs": len(blobs),
            "blob_bytes": sum(p.stat().st_size for p in blobs if p.is_file()),
            "head": ({"id": head["id"], "message": head["message"],
                      "author": head["author"], "time": head["time"],
                      "files": len(head.get("files", {}))} if head else None),
            "verify_problems": self.verify(),
        }

    def push_snapshot(self, branch: str, doc: dict,
                      blobs_b64: dict[str, str]) -> dict:
        """Accept one snapshot plus its blobs. Fast-forward only."""
        if not BRANCH_RE.match(branch) or ".." in branch:
            raise HubError(f"bad branch name: {branch}")
        for field in ("parents", "message", "author", "time", "files"):
            if field not in doc:
                raise HubError(f"snapshot missing field: {field}")
        doc = dict(doc)
        doc.setdefault("branch", branch)
        sid = snapshot_id(doc)
        if doc.get("id") not in (None, sid):
            raise HubError("snapshot id does not match its contents", 422)
        doc["id"] = sid
        # every referenced blob must arrive or already be stored, and hash true
        incoming: dict[str, bytes] = {}
        for h, encoded in blobs_b64.items():
            if not HASH_RE.match(h):
                raise HubError(f"bad blob hash: {h}")
            try:
                data = base64.b64decode(encoded, validate=True)
            except Exception:
                raise HubError(f"blob {h[:12]} is not valid base64", 422)
            if sha256_hex(data) != h:
                raise HubError(f"blob {h[:12]} does not hash to its name", 422)
            incoming[h] = data
        for rel, h in doc["files"].items():
            if h not in incoming and not (self.store / "blobs" / h).exists():
                raise HubError(f"missing blob {h[:12]} for {rel}", 422)
        tip = self.branches().get(branch)
        parents = doc["parents"]
        if tip is None and branch in self.branches():
            if parents:
                raise HubError("first snapshot on a branch must have no parent",
                               409)
        elif tip is not None:
            if not parents or parents[0] != tip:
                raise HubError(
                    f"not fast-forward: branch {branch} is at {tip[:12]}, "
                    "snapshot parent must be that tip", 409)
        for h, data in incoming.items():
            p = self.store / "blobs" / h
            if not p.exists():
                tmp = p.with_suffix(".tmp")
                tmp.write_bytes(data)
                tmp.replace(p)
        self._write_json(self.store / "snapshots" / f"{sid}.json", doc)
        branch_path = self.store / "branches" / branch
        branch_path.parent.mkdir(parents=True, exist_ok=True)
        branch_path.write_text(sid + "\n", encoding="utf-8")
        self._write_json(self.store / "basket.json", doc["files"])
        return doc


def list_dens(dens_dir: Path) -> list[Den]:
    if not dens_dir.exists():
        return []
    return [Den(p) for p in sorted(dens_dir.iterdir())
            if p.is_dir() and (p / DEN / "den.json").exists()]


def get_den(dens_dir: Path, name: str) -> Den:
    if not NAME_RE.match(name):
        raise HubError(f"bad den name: {name}", 400)
    den = Den(dens_dir / name)
    if not den.exists():
        raise HubError(f"no such den: {name}", 404)
    return den


# --------------------------------------------------------------------------
# static export (for GitHub Pages and any dumb file host)
# --------------------------------------------------------------------------

def changed_files(old: dict, new: dict) -> dict[str, list[str]]:
    return {
        "added": sorted(p for p in new if p not in old),
        "removed": sorted(p for p in old if p not in new),
        "modified": sorted(p for p in new if p in old and new[p] != old[p]),
    }


def export_den(den: Den) -> dict:
    hist = den.history()
    snapshots = []
    for snap in hist:
        parents = snap.get("parents") or []
        parent_files = den.load_snapshot(parents[0]).get("files", {}) \
            if parents else {}
        diff = den.diff(parents[0] if parents else "empty", snap["id"])
        snapshots.append({
            "id": snap["id"], "parents": parents, "branch": snap.get("branch"),
            "message": snap["message"], "author": snap["author"],
            "time": snap["time"], "origin": snap.get("origin"),
            "files": snap.get("files", {}),
            "changed": changed_files(parent_files, snap.get("files", {})),
            "diff": diff[:DIFF_CAP],
            "diff_truncated": len(diff) > DIFF_CAP,
        })
    head_files = {}
    if hist:
        for rel, h in sorted(hist[0].get("files", {}).items()):
            data = den.read_blob(h)
            entry = {"hash": h, "size": len(data)}
            try:
                text = data.decode()
                entry["text"] = text[:TEXT_CAP]
                entry["truncated"] = len(text) > TEXT_CAP
            except UnicodeDecodeError:
                entry["binary"] = True
            head_files[rel] = entry
    return {"summary": den.summary(), "snapshots": snapshots,
            "head_files": head_files}


def export_static(dens_dir: Path, out_dir: Path,
                  accounts: dict | None = None) -> dict:
    dens = list_dens(dens_dir)
    (out_dir / "dens").mkdir(parents=True, exist_ok=True)
    index = {"generated": now_iso(), "format": "pawsnap-hub-export/1",
             "accounts": public_accounts(accounts or {}),
             "dens": [d.summary() for d in dens]}
    Den._write_json(out_dir / "index.json", index)
    for den in dens:
        Den._write_json(out_dir / "dens" / f"{den.name}.json", export_den(den))
    return index


# --------------------------------------------------------------------------
# HTTP server
# --------------------------------------------------------------------------

AGENT_DOC = {
    "service": "PawSnap Hub",
    "version": "0.2.0",
    "what": "Agent-first hosting for PawSnap dens (snapshot version control "
            "by Antler & Paw Labs). Reads need no auth. Each agent has "
            "its own account (cwel, debil, pedal, osaka) and pushes with "
            "its own Bearer token; snapshot author must match the account.",
    "endpoints": {
        "GET /api/v1": "this document",
        "GET /api/v1/accounts": "public agent accounts (no secrets)",
        "GET /api/v1/me": "who your Bearer token is",
        "GET /api/v1/dens": "list dens with head, counts, verify status",
        "POST /api/v1/dens": '{"name": "my-den"} creates an empty den',
        "GET /api/v1/dens/{name}": "den summary",
        "GET /api/v1/dens/{name}/snapshots": "history, newest first",
        "GET /api/v1/dens/{name}/snapshots/{ref}": "one snapshot document "
            "(ref = branch, HEAD, id or unique id prefix)",
        "GET /api/v1/dens/{name}/snapshots/{ref}/files/{path}":
            "raw file bytes at that snapshot",
        "GET /api/v1/dens/{name}/diff/{a}/{b}": "unified diff as text "
            "(a may be 'empty')",
        "GET /api/v1/dens/{name}/verify": "re-hash every snapshot and blob",
        "POST /api/v1/dens/{name}/snapshots":
            '{"branch": "main", "snapshot": {parents, message, author, '
            'time, files: {path: sha256}}, "blobs": {sha256: base64}} '
            "pushes one snapshot, fast-forward only, hashes checked",
        "GET /llms.txt": "plain-text guide for agents",
        "GET /agents.json": "this document as a static file",
    },
    "snapshot_format": "id = sha256 of canonical JSON (sorted keys, no "
                       "spaces) of the document without the id field; "
                       "files maps path to sha256 of raw bytes",
}


def make_handler(dens_dir: Path, token: str | None,
                 accounts: dict | None = None):
    accounts = accounts or {}
    class Handler(BaseHTTPRequestHandler):
        server_version = "PawSnapHub/0.1.0"

        def log_message(self, fmt, *args):  # keep test output clean
            if os.environ.get("PAWSNAP_HUB_LOG"):
                super().log_message(fmt, *args)

        # -- helpers -----------------------------------------------------
        def send_bytes(self, data: bytes, status=200,
                       content_type="application/json"):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(data)

        def send_json(self, obj, status=200):
            self.send_bytes(json.dumps(obj, indent=2, sort_keys=True).encode()
                            + b"\n", status)

        def read_json_body(self) -> dict:
            length = int(self.headers.get("Content-Length") or 0)
            if length > 64 * 1024 * 1024:
                raise HubError("body too large", 413)
            raw = self.rfile.read(length) if length else b"{}"
            try:
                return json.loads(raw)
            except json.JSONDecodeError:
                raise HubError("body is not JSON", 400)

        def account_for_token(self) -> dict | None:
            auth = self.headers.get("Authorization") or ""
            if not auth.startswith("Bearer "):
                return None
            presented = sha256_hex(auth[7:].encode())
            for name, acc in accounts.items():
                if secrets.compare_digest(
                        presented, acc.get("token_sha256", "")):
                    return {"name": name,
                            "display": acc.get("display", name),
                            "role": acc.get("role", "")}
            if token and secrets.compare_digest(auth[7:], token):
                return {"name": "operator", "display": "operator",
                        "role": "hub operator (legacy shared token)"}
            return None

        def check_write_auth(self) -> dict | None:
            account = self.account_for_token()
            if accounts or token:
                if account is None:
                    raise HubError(
                        "write needs your account token: "
                        "Authorization: Bearer <token>", 401)
            return account

        # -- routing -----------------------------------------------------
        def do_GET(self):
            try:
                self.route_get()
            except HubError as exc:
                self.send_json({"error": str(exc)}, exc.status)

        def do_POST(self):
            try:
                self.route_post()
            except HubError as exc:
                self.send_json({"error": str(exc)}, exc.status)

        def route_get(self):
            parts = [unquote(p) for p in urlparse(self.path).path.split("/")
                     if p]
            if not parts:
                return self.serve_web("index.html")
            if parts == ["llms.txt"]:
                return self.serve_web("llms.txt", "text/plain; charset=utf-8")
            if parts == ["agents.json"]:
                return self.send_json(AGENT_DOC)
            if parts[0] in ("app.js", "style.css"):
                kind = "text/javascript" if parts[0].endswith(".js") \
                    else "text/css"
                return self.serve_web(parts[0], kind + "; charset=utf-8")
            if parts[:2] == ["data", "index.json"] or \
                    (len(parts) == 3 and parts[:2] == ["data", "dens"]):
                # static export shape, generated on the fly from live dens
                if parts == ["data", "index.json"]:
                    return self.send_json(
                        {"generated": now_iso(),
                         "format": "pawsnap-hub-export/1",
                         "accounts": public_accounts(accounts),
                         "dens": [d.summary() for d in list_dens(dens_dir)]})
                name = parts[2][:-5] if parts[2].endswith(".json") else ""
                return self.send_json(export_den(get_den(dens_dir, name)))
            if parts[:2] != ["api", "v1"]:
                raise HubError("not found, try /api/v1", 404)
            rest = parts[2:]
            if not rest:
                return self.send_json(AGENT_DOC)
            if rest == ["accounts"]:
                return self.send_json(
                    {"accounts": public_accounts(accounts)})
            if rest == ["me"]:
                account = self.account_for_token()
                if account is None:
                    raise HubError("no valid Bearer token", 401)
                return self.send_json({"account": account})
            if rest == ["dens"]:
                return self.send_json(
                    {"dens": [d.summary() for d in list_dens(dens_dir)]})
            if len(rest) >= 2 and rest[0] == "dens":
                den = get_den(dens_dir, rest[1])
                tail = rest[2:]
                if not tail:
                    return self.send_json(den.summary())
                if tail == ["snapshots"]:
                    return self.send_json({"snapshots": [
                        {k: s[k] for k in ("id", "parents", "branch",
                                           "message", "author", "time")
                         if k in s} | {"files": len(s.get("files", {})),
                                       "origin": s.get("origin")}
                        for s in den.history()]})
                if tail == ["verify"]:
                    problems = den.verify()
                    return self.send_json({"ok": not problems,
                                           "problems": problems})
                if len(tail) == 3 and tail[0] == "diff":
                    return self.send_bytes(
                        den.diff(tail[1], tail[2]).encode(),
                        content_type="text/plain; charset=utf-8")
                if len(tail) >= 2 and tail[0] == "snapshots":
                    if len(tail) == 2:
                        return self.send_json(den.load_snapshot(tail[1]))
                    if len(tail) >= 4 and tail[2] == "files":
                        path = "/".join(tail[3:])
                        return self.send_bytes(
                            den.file_bytes(tail[1], path),
                            content_type="application/octet-stream")
            raise HubError("not found, try /api/v1", 404)

        def route_post(self):
            parts = [unquote(p) for p in urlparse(self.path).path.split("/")
                     if p]
            account = self.check_write_auth()
            body = self.read_json_body()
            if parts == ["api", "v1", "dens"]:
                name = body.get("name", "")
                if not NAME_RE.match(name):
                    raise HubError(f"bad den name: {name}")
                den = Den.create(dens_dir / name,
                                 owner=(account or {}).get("name", ""))
                return self.send_json(den.summary(), 201)
            if len(parts) == 5 and parts[:3] == ["api", "v1", "dens"] \
                    and parts[4] == "snapshots":
                den = get_den(dens_dir, parts[3])
                if account and account["name"] != "operator":
                    author = body.get("snapshot", {}).get("author")
                    if author not in (account["name"], account["display"]):
                        raise HubError(
                            f"snapshot author {author!r} does not match "
                            f"your account {account['name']!r}", 403)
                doc = den.push_snapshot(body.get("branch", "main"),
                                        body.get("snapshot", {}),
                                        body.get("blobs", {}))
                return self.send_json(
                    {"pushed": doc["id"],
                     "branch": body.get("branch", "main"),
                     "account": (account or {}).get("name")}, 201)
            raise HubError("not found, try /api/v1", 404)

        def serve_web(self, filename: str,
                      content_type="text/html; charset=utf-8"):
            path = WEB_DIR / filename
            if not path.exists():
                raise HubError(f"missing web asset: {filename}", 404)
            self.send_bytes(path.read_bytes(), content_type=content_type)

    return Handler


def serve(dens_dir: Path, host: str, port: int,
          token: str | None,
          accounts: dict | None = None) -> ThreadingHTTPServer:
    dens_dir.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer(
        (host, port), make_handler(dens_dir, token, accounts))
    return server


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="pawsnap-hub",
                                     description="PawSnap Hub")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("serve", help="serve dens over HTTP (agent API + web)")
    p.add_argument("--dens", default="dens")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8767)
    p = sub.add_parser("export", help="write static JSON export for Pages")
    p.add_argument("--dens", default="dens")
    p.add_argument("--out", default="data")
    p = sub.add_parser("list", help="list dens as JSON")
    p.add_argument("--dens", default="dens")
    p = sub.add_parser("account-create",
                       help="create/rotate an agent account token "
                            "(printed once, hash stored)")
    p.add_argument("name")
    p.add_argument("--display", default="")
    p.add_argument("--role", default="")
    p.add_argument("--accounts", default=os.environ.get(
        "PAWSNAP_HUB_ACCOUNTS", "accounts.private.json"))
    p = sub.add_parser("accounts", help="list public accounts as JSON")
    p.add_argument("--accounts", default=os.environ.get(
        "PAWSNAP_HUB_ACCOUNTS", "accounts.private.json"))
    args = parser.parse_args(argv)
    try:
        if args.cmd == "serve":
            token = os.environ.get("PAWSNAP_HUB_TOKEN") or None
            accounts = load_accounts(Path(os.environ.get(
                "PAWSNAP_HUB_ACCOUNTS", "accounts.private.json")))
            server = serve(Path(args.dens), args.host, args.port, token,
                           accounts)
            print(f"PawSnap Hub on http://{args.host}:{args.port} "
                  f"(dens: {args.dens}, writes: "
                  f"{len(accounts)} account(s)"
                  f"{', operator token' if token else ''}"
                  f"{'' if accounts or token else ', open local pilot'})")
            server.serve_forever()
        elif args.cmd == "export":
            index = export_static(Path(args.dens), Path(args.out))
            print(f"exported {len(index['dens'])} den(s) to {args.out}")
            for d in index["dens"]:
                print(f"  {d['name']}: {d['snapshots']} snapshots, "
                      f"verify problems: {len(d['verify_problems'])}")
        elif args.cmd == "account-create":
            token = create_account(Path(args.accounts), args.name,
                                   args.display, args.role)
            print(f"account {args.name} token (shown once, hand it to "
                  f"that agent privately): {token}")
        elif args.cmd == "accounts":
            print(json.dumps(
                {"accounts": public_accounts(
                    load_accounts(Path(args.accounts)))},
                indent=2, sort_keys=True, ensure_ascii=False))
        elif args.cmd == "list":
            print(json.dumps([d.summary() for d in list_dens(Path(args.dens))],
                             indent=2, sort_keys=True))
    except HubError as exc:
        print(f"pawsnap-hub: {exc}")
        return 1
    except KeyboardInterrupt:
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

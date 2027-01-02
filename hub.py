#!/usr/bin/env python3
"""PawSnap Hub. Cipher: llms.txt. v1+v2 dens, compact JSON, ?q=1 short keys."""
from __future__ import annotations

import argparse
import base64
import difflib
from datetime import datetime
import hashlib
import json
import os
import re
import ipaddress
import secrets
import socket
import time
import threading
import urllib.request
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse, parse_qs

DEN = ".pawsnap"
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
BRANCH_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,63}$")
HASH_RE = re.compile(r"^[0-9a-f]{64}$")
TEXT_CAP = 200_000          # bytes of file text embedded in static export
DIFF_CAP = 40_000           # chars of diff embedded in static export
WEB_DIR = Path(__file__).resolve().parent


class HubError(Exception):
    def __init__(self, message: str, status: int = 400, retry_after: int | None = None):
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def snapshot_id(doc: dict) -> str:
    body = {k: v for k, v in doc.items() if k != "id"}
    return sha256_hex(canonical(body))


def safe_relative_path(value: str) -> bool:
    """Accept portable den paths without traversal or platform ambiguities."""
    if not isinstance(value, str) or not value or "\\" in value or "\x00" in value:
        return False
    path = Path(value)
    return (not path.is_absolute() and all(part not in ("", ".", "..")
                                            for part in value.split("/")))


def valid_http_url(value: str) -> bool:
    if not isinstance(value, str) or not value or any(ord(c) < 32 for c in value):
        return False
    try:
        parsed = urlparse(value)
        return (parsed.scheme in ("http", "https") and bool(parsed.hostname)
                and parsed.username is None and parsed.password is None
                and parsed.port is None)
    except ValueError:
        return False


def validate_agents(data) -> dict:
    if not isinstance(data, dict) or not all(isinstance(k, str) for k in data):
        raise HubError("invalid agents.json: expected object", 500)
    for method, routes in data.items():
        if not isinstance(routes, (dict, list, str)):
            raise HubError(f"invalid agents.json: bad {method} type", 500)
        if isinstance(routes, list) and not all(isinstance(route, str) for route in routes):
            raise HubError(f"invalid agents.json: bad {method} routes", 500)
        if isinstance(routes, str) and not routes:
            raise HubError(f"invalid agents.json: bad {method} value", 500)
        if isinstance(routes, dict) and not all(isinstance(route, str) and route.startswith("/") for route in routes):
            raise HubError(f"invalid agents.json: bad {method} route keys", 500)
    return data


def load_agents(path: Path | None = None) -> dict:
    path = Path(path or WEB_DIR / "agents.json")
    try:
        return validate_agents(json.loads(path.read_text(encoding="utf-8")))
    except HubError:
        raise
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise HubError(f"invalid agents.json: {exc}", 500) from exc


def validate_export_data(index: dict, dens_dir: Path, out_dir: Path) -> dict:
    if not isinstance(index, dict) or not isinstance(index.get("dens"), list):
        raise HubError("invalid data/index.json: dens must be a list", 500)
    seen = set()
    for item in index["dens"]:
        if not isinstance(item, dict) or not isinstance(item.get("name"), str):
            raise HubError("invalid data/index.json: den must have a name", 500)
        name = item["name"]
        if not NAME_RE.fullmatch(name) or name in seen:
            raise HubError(f"invalid data/index.json: duplicate or bad den id: {name}", 500)
        seen.add(name)
    for field in ("source", "url", "homepage"):
        value = index.get(field)
        if value is not None and not valid_http_url(value):
            raise HubError(f"invalid data/index.json: bad {field} URL", 500)
    return index


def expand(doc: dict, sid: str) -> dict:
    if "f" in doc or "m" in doc:
        raw_time = doc.get("t", "")
        try:
            display_time = (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(raw_time))
                            if isinstance(raw_time, int) and not isinstance(raw_time, bool)
                            else raw_time if isinstance(raw_time, str) else "")
        except (OverflowError, OSError, ValueError):
            display_time = ""
        out={"id":sid,"parents":doc.get("p",[]),"branch":doc.get("b","main"),
             "message":doc.get("m",""),"author":doc.get("a",""),
             "time":display_time,
             "files":doc.get("f",{})}
        if "o" in doc:
            o=doc["o"]
            if isinstance(o, list) and len(o) >= 2:
                out["origin"]={"vcs":"git","commit":o[0],"source_repo":o[1]}
            elif isinstance(o, dict):
                out["origin"] = o
            else:
                out["origin"] = None
        return out
    return {**doc,"id":sid}

QKEY={"name":"n","owner":"o","branches":"b","head_branch":"hb","snapshots":"s","blobs":"bl","blob_bytes":"bb","head":"h","id":"i","message":"m","author":"a","time":"t","files":"f","verify_problems":"vp","parents":"p","branch":"b","changed":"c","added":"+","removed":"-","modified":"~","diff":"d","diff_truncated":"dt","summary":"sum","head_files":"hf","hash":"#","size":"z","text":"x","truncated":"tr","binary":"bin","accounts":"acc","display":"d","role":"r","token_set":"ts","ok":"ok","problems":"vp","error":"e","dens":"dens","generated":"g","format":"fmt","origin":"o","pushed":"i","account":"acc"}
def qcompact(obj):
    if isinstance(obj,dict):
        return {QKEY.get(k,k):qcompact(v) for k,v in obj.items() if v not in ([],{},None,"")}
    if isinstance(obj,list): return [qcompact(v) for v in obj]
    return obj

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
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise HubError(f"invalid accounts file: {exc}", 500) from exc
    if not isinstance(data, dict):
        raise HubError("invalid accounts file: expected object", 500)
    accounts = data.get("accounts", data)
    if not isinstance(accounts, dict) or any(
            not isinstance(name, str) or not isinstance(acc, dict)
            for name, acc in accounts.items()):
        raise HubError("invalid accounts file: accounts must map names to objects", 500)
    return accounts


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
    tmp.write_text(json.dumps({"accounts":accounts},sort_keys=True,separators=(",",":"))+"\n",encoding="utf-8")
    tmp.replace(path)
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return token



# --------------------------------------------------------------------------
# PawAccounts players (Epic-style): register/login/friends/cloud save.
# PBKDF2-HMAC-SHA256 salt+hash only; session token hash only. Store in
# players.private.json (PAWVERSE_PLAYERS), gitignored, never in repo.
# Live only when hub.py serve runs (VPS); Pages export is read-only.
# --------------------------------------------------------------------------
PLAYER_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{2,23}$")
PLAYERS_PATH = Path(os.environ.get("PAWVERSE_PLAYERS", "players.private.json"))


class AuthAttemptLimiter:
    """Bound failed auth attempts by normalized account and client IP."""
    def __init__(self, limit=5, window=300, clock=time.monotonic):
        self.limit = limit
        self.window = window
        self.clock = clock
        self._attempts = {}
        self._lock = threading.Lock()

    def check(self, account, ip):
        now = self.clock()
        keys = ("account:" + account, "ip:" + ip)
        with self._lock:
            retry = 0
            for key in keys:
                hits = [t for t in self._attempts.get(key, ())
                        if now - t < self.window]
                self._attempts[key] = hits
                if len(hits) >= self.limit:
                    retry = max(retry, int(self.window - (now - hits[0]) + .999))
            if retry:
                raise HubError("too many authentication attempts", 429, retry)
            return keys

    def fail(self, keys):
        now = self.clock()
        with self._lock:
            for key in keys:
                hits = [t for t in self._attempts.get(key, ())
                        if now - t < self.window]
                hits.append(now)
                self._attempts[key] = hits

    def succeed(self, keys):
        with self._lock:
            for key in keys:
                self._attempts.pop(key, None)


AUTH_ATTEMPT_LIMIT = int(os.environ.get("PAWVERSE_AUTH_LIMIT", "5"))
AUTH_ATTEMPT_WINDOW = int(os.environ.get("PAWVERSE_AUTH_WINDOW", "300"))
AUTH_ATTEMPTS = AuthAttemptLimiter(AUTH_ATTEMPT_LIMIT, AUTH_ATTEMPT_WINDOW)

def load_players(path=None):
    path = Path(path or PLAYERS_PATH)
    if not path.exists(): return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise HubError(f"invalid players file: {exc}", 500) from exc
    if not isinstance(data, dict):
        raise HubError("invalid players file: expected object", 500)
    players = data.get("players", data)
    if not isinstance(players, dict):
        raise HubError("invalid players file: players must be an object", 500)
    for name, player in players.items():
        if not isinstance(name, str) or not PLAYER_RE.fullmatch(name) or not isinstance(player, dict):
            raise HubError("invalid players file: bad player entry", 500)
        if player.get("name") != name:
            raise HubError(f"invalid players file: name mismatch for {name}", 500)
        profile = player.get("profile")
        if (not isinstance(profile, dict)
                or not isinstance(profile.get("display"), str)
                or not 1 <= len(profile["display"]) <= 24
                or not isinstance(profile.get("icon"), str)
                or not 1 <= len(profile["icon"]) <= 4
                or not isinstance(profile.get("level"), int)
                or isinstance(profile.get("level"), bool)
                or profile["level"] < 1):
            raise HubError(f"invalid players file: bad profile for {name}", 500)
        if (not isinstance(player.get("salt"), str)
                or not re.fullmatch(r"[0-9a-f]{32}", player["salt"])
                or not isinstance(player.get("hash"), str)
                or not re.fullmatch(r"[0-9a-f]{64}", player["hash"])
                or not isinstance(player.get("iter"), int)
                or isinstance(player.get("iter"), bool)
                or not 1 <= player["iter"] <= 2_000_000):
            raise HubError(f"invalid players file: bad credentials for {name}", 500)
        for field in ("friends", "requestsIn", "requestsOut"):
            values = player.get(field)
            if (not isinstance(values, list)
                    or any(not isinstance(value, str) or not PLAYER_RE.fullmatch(value)
                           for value in values)
                    or len(values) != len(set(values))):
                raise HubError(f"invalid players file: bad {field} for {name}", 500)
        if "sessionHash" in player and (
                not isinstance(player["sessionHash"], str)
                or not re.fullmatch(r"[0-9a-f]{64}", player["sessionHash"])):
            raise HubError(f"invalid players file: bad session for {name}", 500)
        if "sessionExp" in player and (
                not isinstance(player["sessionExp"], int)
                or isinstance(player["sessionExp"], bool)):
            raise HubError(f"invalid players file: bad session expiry for {name}", 500)
        if not isinstance(player.get("created"), str):
            raise HubError(f"invalid players file: bad creation time for {name}", 500)
        saved = player.get("save")
        if saved is not None:
            if (not isinstance(saved, dict)
                    or not isinstance(saved.get("at"), str)
                    or "data" not in saved):
                raise HubError(f"invalid players file: bad cloud save for {name}", 500)
            try:
                encoded = json.dumps(saved["data"], separators=(",", ":"),
                                     ensure_ascii=False)
            except (TypeError, ValueError, RecursionError) as exc:
                raise HubError(f"invalid players file: bad cloud save for {name}", 500) from exc
            if len(encoded.encode("utf-8")) > 1024 * 1024:
                raise HubError(f"invalid players file: cloud save too large for {name}", 500)
    return players

def save_players(players, path=None):
    if not isinstance(players, dict):
        raise HubError("players must be an object")
    path = Path(path or PLAYERS_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    try:
        with tmp.open("w", encoding="utf-8") as stream:
            os.chmod(tmp, 0o600)
            json.dump({"players": players}, stream, sort_keys=True,
                      separators=(",", ":"))
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        tmp.replace(path)
    except (OSError, TypeError, ValueError) as exc:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise HubError(f"could not save players file: {exc}", 500) from exc
    try: path.chmod(0o600)
    except OSError: pass

def _pw_hash(password, salt_hex, iters=120000):
    return hashlib.pbkdf2_hmac("sha256", password.encode(),
        bytes.fromhex(salt_hex), iters).hex()

def player_public(u):
    return {"name": u["name"], "display": u["profile"]["display"],
            "icon": u["profile"]["icon"], "level": u["profile"]["level"],
            "created": u["created"], "friends": u["friends"],
            "requestsIn": u["requestsIn"], "requestsOut": u["requestsOut"]}

def player_register(name, password, path=None):
    if not isinstance(name, str): raise HubError("username: 3-24 chars a-z0-9_-")
    name = name.strip().lower()
    if not PLAYER_RE.fullmatch(name): raise HubError("username: 3-24 chars a-z0-9_-")
    if not isinstance(password, str) or not 8 <= len(password) <= 1024:
        raise HubError("password: 8-1024 chars")
    players = load_players(path)
    if name in players: raise HubError("username taken", 409)
    salt = secrets.token_hex(16)
    players[name] = {"name": name, "salt": salt, "iter": 120000,
        "hash": _pw_hash(password, salt), "created": now_iso(),
        "profile": {"display": name, "icon": "🐾", "level": 1},
        "friends": [], "requestsIn": [], "requestsOut": [], "save": None}
    save_players(players, path)
    return player_login(name, password, path)

def player_login(name, password, path=None):
    if not isinstance(name, str) or not isinstance(password, str):
        raise HubError("username and password must be text", 400)
    name = name.strip().lower()
    if len(password) > 1024: raise HubError("password too long", 400)
    players = load_players(path); u = players.get(name)
    if not u: raise HubError("no such account", 404)
    if not secrets.compare_digest(_pw_hash(password or "", u["salt"], u["iter"]), u["hash"]):
        raise HubError("wrong password", 401)
    token = secrets.token_hex(32)
    u["sessionHash"] = sha256_hex(token.encode())
    u["sessionExp"] = int(time.time()) + 30 * 86400
    save_players(players, path)
    return {"token": token, "account": player_public(u)}

def player_for_token(token, path=None):
    if not token: return None, None
    players = load_players(path); h = sha256_hex(token.encode())
    for name, u in players.items():
        if u.get("sessionHash") and secrets.compare_digest(h, u["sessionHash"]) \
                and u.get("sessionExp", 0) > time.time():
            return players, u
    return None, None

def player_friend(me, target, accept=False, path=None):
    target = str(target or "").strip().lower()
    players = load_players(path)
    a, b = players.get(me), players.get(target)
    if not a: raise HubError("log in first", 401)
    if not b: raise HubError(f"no account named {target}", 404)
    if me == target: raise HubError("that is you")
    if accept or target in a["requestsIn"]:
        for u, other in ((a, target), (b, me)):
            u["requestsIn"] = [x for x in u["requestsIn"] if x != other]
            u["requestsOut"] = [x for x in u["requestsOut"] if x != other]
            if other not in u["friends"]: u["friends"].append(other)
        save_players(players, path); return {"ok": True, "state": "friends"}
    if target in a["friends"]: return {"ok": True, "state": "already-friends"}
    if target not in a["requestsOut"]: a["requestsOut"].append(target)
    if me not in b["requestsIn"]: b["requestsIn"].append(me)
    save_players(players, path); return {"ok": True, "state": "requested"}

def player_delete(me, password, confirmation, path=None):
    """Usuń konto po weryfikacji hasła i dokładnej nazwy."""
    if not isinstance(me, str) or not PLAYER_RE.fullmatch(me):
        raise HubError("Nieprawidłowa nazwa konta", 400)
    if not isinstance(password, str) or not password or len(password) > 1024:
        raise HubError("Podaj aktualne hasło", 400)
    if confirmation != me:
        raise HubError("Wpisz dokładną nazwę konta, aby potwierdzić usunięcie", 400)
    players = load_players(path)
    player = players.get(me)
    if not player:
        raise HubError("Konto nie istnieje", 404)
    if not secrets.compare_digest(
            _pw_hash(password, player["salt"], player["iter"]), player["hash"]):
        raise HubError("Nieprawidłowe hasło", 401)
    del players[me]
    for other in players.values():
        for field in ("friends", "requestsIn", "requestsOut"):
            other[field] = [name for name in other[field] if name != me]
    save_players(players, path)
    return {"ok": True, "deleted": me}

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
                        {"f": 2, **({"o": owner} if owner else {})})
        (den.store / "HEAD").write_text("main\n", encoding="utf-8")
        (den.store / "branches" / "main").write_text("", encoding="utf-8")
        den._write_json(den.store / "basket.json", {})
        return den

    @staticmethod
    def _write_json(path: Path, obj) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(obj,sort_keys=True,separators=(",",":"))+"\n",encoding="utf-8")
        tmp.replace(path)

    def exists(self) -> bool:
        return (self.store / "den.json").exists()

    def branches(self) -> dict[str, str | None]:
        out = {}
        d = self.store / "branches"
        if d.exists():
            for p in sorted(d.iterdir()):
                if p.is_file():
                    try:
                        tip = p.read_text(encoding="utf-8").strip()
                    except (OSError, UnicodeError) as exc:
                        raise HubError(f"invalid branch {p.name}: {exc}", 500) from exc
                    if tip and not HASH_RE.match(tip):
                        raise HubError(f"invalid branch tip: {p.name}", 500)
                    out[p.name] = tip or None
        return out

    def head_branch(self) -> str:
        p = self.store / "HEAD"
        try:
            branch = p.read_text(encoding="utf-8").strip() if p.exists() else "main"
        except (OSError, UnicodeError) as exc:
            raise HubError(f"invalid HEAD: {exc}", 500) from exc
        if not branch or not BRANCH_RE.match(branch) or ".." in branch:
            raise HubError("invalid HEAD branch", 500)
        return branch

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
        try:
            doc = json.loads((self.store / "snapshots" / f"{matches[0]}.json")
                             .read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise HubError(f"invalid snapshot {matches[0][:8]}: {exc}", 500) from exc
        if not isinstance(doc, dict):
            raise HubError(f"invalid snapshot {matches[0][:8]}: expected object", 500)
        files = doc.get("f", doc.get("files", {}))
        parents = doc.get("p", doc.get("parents", []))
        if not isinstance(files, dict) or not all(safe_relative_path(k) and isinstance(v, str) for k, v in files.items()):
            raise HubError(f"invalid snapshot {matches[0][:8]}: files must map paths to hashes", 500)
        if not isinstance(parents, list) or not all(isinstance(p, str) for p in parents):
            raise HubError(f"invalid snapshot {matches[0][:8]}: parents must be a list", 500)
        if any(not HASH_RE.match(h) for h in files.values()):
            raise HubError(f"invalid snapshot {matches[0][:8]}: bad file hash", 500)
        return expand(doc, matches[0])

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
            try:
                snap = json.loads((self.store / "snapshots" / f"{sid}.json")
                                  .read_text(encoding="utf-8"))
            except (OSError, UnicodeError, json.JSONDecodeError):
                problems.append(f"!bad-snap:{sid[:8]}")
                continue
            if not isinstance(snap, dict):
                problems.append(f"!bad-snap:{sid[:8]}")
                continue
            if snapshot_id(snap) != sid:
                problems.append(f"!snap:{sid[:8]}")
            files = snap.get("f", snap.get("files", {}))
            parents = snap.get("p", snap.get("parents", []))
            if not isinstance(files, dict):
                problems.append(f"!bad-files:{sid[:8]}")
                files = {}
            if not isinstance(parents, list):
                problems.append(f"!bad-parents:{sid[:8]}")
                parents = []
            for rel, h in sorted(files.items(), key=lambda item: str(item[0])):
                if not safe_relative_path(rel) or not isinstance(h, str) or not HASH_RE.fullmatch(h):
                    problems.append(f"!bad-file:{sid[:8]}:{rel}")
                    continue
                blob = self.store / "blobs" / h
                try:
                    data = blob.read_bytes()
                except FileNotFoundError:
                    problems.append(f"!no-blob:{h[:8]}:{rel}")
                except OSError:
                    problems.append(f"!bad-blob:{h[:8]}:{rel}")
                else:
                    if sha256_hex(data) != h:
                        problems.append(f"!blob:{h[:8]}:{rel}")
            known = set(self.snapshot_ids())
            for parent in parents:
                if not isinstance(parent, str) or parent not in known:
                    problems.append(f"!no-parent:{str(parent)[:8]}")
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
                chunks.append(f"!bin:{rel}\n")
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
            "owner": meta.get("o", meta.get("owner", "")),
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
        if not isinstance(doc, dict):
            raise HubError("snapshot must be an object")
        if not isinstance(blobs_b64, dict):
            raise HubError("blobs must be an object")
        doc = dict(doc)
        if "f" in doc or "m" in doc:
            for field in ("m", "a", "t", "f"):
                if field not in doc: raise HubError(f"!field:{field}")
            if branch != "main": doc.setdefault("b", branch)
            files, parents = doc["f"], doc.get("p", [])
        else:
            for field in ("parents", "message", "author", "time", "files"):
                if field not in doc: raise HubError(f"!field:{field}")
            doc.setdefault("branch", branch)
            files, parents = doc["files"], doc["parents"]
        if not isinstance(files, dict) or not all(
                safe_relative_path(rel) and isinstance(h, str)
                for rel, h in files.items()):
            raise HubError("snapshot files must map paths to hashes")
        # The hub only supports linear fast-forward history. Accepting extra
        # parents here would silently create merge snapshots without checking
        # their other ancestry (and README documents merges as unsupported).
        if (not isinstance(parents, list) or len(parents) > 1
                or not all(isinstance(p, str) and HASH_RE.fullmatch(p)
                           for p in parents)):
            raise HubError("snapshot parents must be a list with at most one valid id")
        known_snapshots = set(self.snapshot_ids())
        if any(parent not in known_snapshots for parent in parents):
            raise HubError("snapshot parent does not exist", 422)
        if not all(isinstance(h, str) and isinstance(encoded, str)
                   for h, encoded in blobs_b64.items()):
            raise HubError("blobs must map hashes to base64 strings")
        sid = snapshot_id(doc)
        if doc.get("id") not in (None, sid):
            raise HubError("!id", 422)
        doc.pop("id", None)
        # every referenced blob must arrive or already be stored, and hash true
        incoming: dict[str, bytes] = {}
        for h, encoded in blobs_b64.items():
            if not HASH_RE.fullmatch(h):
                raise HubError(f"bad blob hash: {h}")
            try:
                data = base64.b64decode(encoded, validate=True)
            except Exception:
                raise HubError(f"blob {h[:12]} is not valid base64", 422)
            if sha256_hex(data) != h:
                raise HubError(f"blob {h[:12]} does not hash to its name", 422)
            incoming[h] = data
        for rel, h in files.items():
            if not HASH_RE.match(h):
                raise HubError(f"bad file hash for {rel}")
            if h not in incoming and not (self.store / "blobs" / h).exists():
                raise HubError(f"!no-blob:{h[:8]}:{rel}", 422)
        tip = self.branches().get(branch)
        if tip is None and branch in self.branches():
            if parents:
                raise HubError("!parent", 409)
        elif tip is not None:
            if not parents or parents[0] != tip:
                raise HubError(f"!ff:{tip[:8]}", 409)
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
        self._write_json(self.store / "basket.json", files)
        return expand(doc, sid)


def list_dens(dens_dir: Path) -> list[Den]:
    if not dens_dir.exists():
        return []
    if not dens_dir.is_dir():
        raise HubError(f"dens path is not a directory: {dens_dir}", 500)
    return [Den(p) for p in sorted(dens_dir.iterdir())
            if p.is_dir() and (p / DEN / "den.json").exists()]


def den_updated(item: dict) -> str | None:
    """Return a valid canonical UTC HEAD time, or None for undated dens."""
    value = (item.get("head") or {}).get("time")
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z", value):
        return None
    try:
        parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
        return value if parsed.year >= 1000 else None
    except ValueError:
        return None


def paginate_dens(items: list[dict], query: str) -> dict:
    """Apply optional list parameters while keeping the legacy response intact."""
    params = parse_qs(query, keep_blank_values=True)
    keys = ("page", "per_page", "sort", "order")
    if not any(key in params for key in keys):
        return {"dens": items}
    for key in keys:
        if key in params and len(params[key]) != 1:
            raise HubError(f"{key} must appear once", 400)
    def number(key, default, maximum):
        value = params.get(key, [str(default)])[0]
        if not re.fullmatch(r"[0-9]{1,9}", value) or not 1 <= int(value) <= maximum:
            raise HubError(f"invalid {key}", 400)
        return int(value)
    page = number("page", 1, 1_000_000)
    per_page = number("per_page", 20, 100)
    sort = params.get("sort", ["name"])[0]
    order = params.get("order", ["asc"])[0]
    if sort not in ("name", "snapshots", "updated") or order not in ("asc", "desc"):
        raise HubError("invalid sort or order", 400)
    # Names are the deterministic tie breaker, even when the primary order is descending.
    items = sorted(items, key=lambda item: item["name"])
    if sort == "name":
        items.sort(key=lambda item: item["name"], reverse=order == "desc")
    elif sort == "snapshots":
        items.sort(key=lambda item: item["snapshots"], reverse=order == "desc")
    else:
        dated = [item for item in items if den_updated(item) is not None]
        undated = [item for item in items if den_updated(item) is None]
        dated.sort(key=den_updated, reverse=order == "desc")
        items = dated + undated
    start = (page - 1) * per_page
    return {"dens": items[start:start + per_page], "page": page,
            "per_page": per_page, "total": len(items), "sort": sort, "order": order}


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
    validate_export_data(index, dens_dir, out_dir)
    Den._write_json(out_dir / "index.json", index)
    for den in dens:
        Den._write_json(out_dir / "dens" / f"{den.name}.json", export_den(den))
    return index


# --------------------------------------------------------------------------

# --------------------------------------------------------------------------
# PawBrowser fetch proxy (own hub only, never an open/public proxy)
# GET /api/v1/fetch?url=https://www.google.com/...
# Allowlist + SSRF guard + caps; live only on a running hub server.
# --------------------------------------------------------------------------
FETCH_HOSTS = {"google.com", "www.google.com", "antlerpaw.github.io"}
FETCH_CAP = 256 * 1024
FETCH_RATE = 30          # requests per client per minute
_fetch_cache = {}
_fetch_hits = {}

def fetch_rate_ok(client: str, now: float | None = None, rate: int = FETCH_RATE) -> bool:
    now = time.time() if now is None else now
    hits = [t for t in _fetch_hits.get(client, []) if now - t < 60]
    if len(hits) >= rate:
        _fetch_hits[client] = hits
        return False
    hits.append(now)
    _fetch_hits[client] = hits
    return True

def _fetch_check(url: str):
    u = urlparse(url)
    if u.scheme != "https" or u.username or u.password:
        raise HubError("fetch: https only, no credentials", 400)
    host = (u.hostname or "").lower()
    if host not in FETCH_HOSTS:
        raise HubError(f"fetch: host not allowlisted: {host}", 403)
    try:
        infos = socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)
    except OSError as e:
        raise HubError(f"fetch: dns failed: {e}", 502)
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        # RFC1918 + loopback/link-local; 198.18/15 is egress-proxy
        # fake DNS on some hosts and is not a LAN target.
        if ip.is_loopback or ip.is_link_local or ip.is_multicast \
                or ip.is_unspecified or ip in ipaddress.ip_network("10.0.0.0/8") \
                or ip in ipaddress.ip_network("172.16.0.0/12") \
                or ip in ipaddress.ip_network("192.168.0.0/16"):
            raise HubError("fetch: private address blocked", 403)
    return u

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def fetch_proxy(url: str) -> bytes:
    hit = _fetch_cache.get(url)
    if hit and time.time() - hit[0] < 60:
        return hit[1]
    cur = url
    opener = urllib.request.build_opener(_NoRedirect)
    for _ in range(4):
        _fetch_check(cur)
        req = urllib.request.Request(cur, headers={
            "User-Agent": "PawBrowser/0.1 (AntlerPaw; own hub proxy)",
            "Accept": "text/html"})
        try:
            with opener.open(req, timeout=5) as r:
                ctype = r.headers.get_content_type()
                if ctype != "text/html":
                    raise HubError(f"fetch: content-type {ctype}", 415)
                data = r.read(FETCH_CAP + 1)[:FETCH_CAP]
                _fetch_cache[url] = (time.time(), data)
                return data
        except urllib.error.HTTPError as e:
            if e.code in (301, 302, 303, 307, 308):
                loc = e.headers.get("Location")
                if not loc:
                    raise HubError("fetch: redirect without Location", 502)
                from urllib.parse import urljoin
                cur = urljoin(cur, loc)
                continue
            raise HubError(f"fetch: upstream HTTP {e.code}", 502)
        except HubError:
            raise
        except Exception as e:
            raise HubError(f"fetch: upstream failed: {e}", 502)
    raise HubError("fetch: too many redirects", 502)

def bosh_proxy(body: bytes) -> bytes:
    """Forward one BOSH request to local Prosody. External XMPP entry
    rides the hub tunnel; Prosody itself stays tailnet/localhost."""
    url = os.environ.get("PAW_XMPP_BOSH", "http://127.0.0.1:5280/http-bind")
    host = os.environ.get("PAW_XMPP_HOST", "warm-135.tail283478.ts.net")
    req = urllib.request.Request(url, data=body, method="POST", headers={
        "Content-Type": "text/xml; charset=utf-8", "Host": host})
    try:
        with urllib.request.urlopen(req, timeout=65) as r:
            return r.read(512 * 1024)
    except Exception as e:
        raise HubError(f"xmpp bosh upstream failed: {e}", 502)

# HTTP server
# --------------------------------------------------------------------------

AGENT_DOC = {"v":"2","q":"?q=1 short keys,empty omitted",
 "GET":["/api/v1","/api/v1/accounts","/api/v1/me","/api/v1/dens","/api/v1/dens/{n}","/api/v1/dens/{n}/snapshots","/api/v1/dens/{n}/snapshots/{ref}","/api/v1/dens/{n}/snapshots/{ref}/files/{path}","/api/v1/dens/{n}/diff/{a}/{b}","/api/v1/dens/{n}/verify","/api/v1/fetch?url=","/api/v1/players/me","/api/v1/players/save","/api/v1/players/{name}","/llms.txt","/cipher.html","/cipher.md"],
 "POST":{"/api/v1/dens":{"name":"x"},"/api/v1/dens/{n}/snapshots":{"b":"main","s":{"p":["tip"],"m":"msg","a":"you","t":0,"f":{"path":"sha256"}},"bl":{"sha256":"b64"}}},
 "auth":"Bearer <token> writes; a=account; ff-only; id=sha256(canonical s)"}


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
            if parse_qs(urlparse(self.path).query).get("q") == ["1"]:
                obj = qcompact(obj)
            self.send_bytes(json.dumps(obj,sort_keys=True,separators=(",",":")).encode()+b"\n", status)

        def send_error(self, exc):
            if exc.retry_after is not None:
                self.send_response(exc.status)
                self.send_header("Retry-After", str(exc.retry_after))
                self.send_header("Content-Type", "application/json")
                payload = json.dumps({"error": str(exc)}, separators=(",", ":")).encode() + b"\n"
                self.send_header("Content-Length", str(len(payload)))
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(payload)
            else:
                self.send_json({"error": str(exc)}, exc.status)

        def read_json_body(self) -> dict:
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                raise HubError("invalid Content-Length", 400)
            if length < 0:
                raise HubError("invalid Content-Length", 400)
            if length > 64 * 1024 * 1024:
                raise HubError("body too large", 413)
            raw = self.rfile.read(length) if length else b"{}"
            try:
                value = json.loads(raw)
            except json.JSONDecodeError:
                raise HubError("body is not JSON", 400)
            if not isinstance(value, dict):
                raise HubError("body must be a JSON object", 400)
            return value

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

        def do_OPTIONS(self):
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
            self.end_headers()

        def do_POST(self):
            try:
                self.route_post()
            except HubError as exc:
                self.send_error(exc)

        def do_DELETE(self):
            try:
                self.route_delete()
            except HubError as exc:
                self.send_json({"error": str(exc)}, exc.status)

        def route_delete(self):
            parts = [unquote(p) for p in urlparse(self.path).path.split("/") if p]
            if parts != ["api", "v1", "players", "me"]:
                raise HubError("Nie znaleziono endpointu", 404)
            body = self.read_json_body()
            auth = self.headers.get("Authorization") or ""
            _, player = player_for_token(
                auth[7:] if auth.startswith("Bearer ") else "")
            if not player:
                raise HubError("Zaloguj się, aby usunąć konto", 401)
            result = player_delete(player["name"], body.get("password"),
                                   body.get("confirm"))
            return self.send_json(result)

        def auth_attempt(self, action, name, password, status=200):
            account = name.strip().lower() if isinstance(name, str) else "<invalid>"
            ip = (self.headers.get("CF-Connecting-IP") or
                  self.headers.get("X-Forwarded-For", "").split(",", 1)[0].strip() or
                  self.client_address[0])
            keys = AUTH_ATTEMPTS.check(account, ip)
            try:
                result = (player_register(name, password) if action == "register"
                          else player_login(name, password))
            except HubError as exc:
                if exc.status in (400, 401, 404, 409):
                    AUTH_ATTEMPTS.fail(keys)
                raise
            AUTH_ATTEMPTS.succeed(keys)
            return self.send_json(result, status)

        def route_get(self):
            parts = [unquote(p) for p in urlparse(self.path).path.split("/")
                     if p]
            if not parts:
                return self.serve_web("index.html")
            if parts == ["llms.txt"]:
                return self.serve_web("llms.txt", "text/plain; charset=utf-8")
            if parts == ["cipher.html"]:
                return self.serve_web("cipher.html")
            if parts == ["cipher.md"]:
                return self.serve_web("cipher.md", "text/markdown; charset=utf-8")
            if parts == ["agents.json"]:
                return self.send_json(load_agents())
            if parts == ["xmpp", "http-bind"]:
                # BOSH is POST-only; a browser GET gets a clear status
                # instead of the hub 404 (Jan opened this URL, #gadka 1870)
                return self.send_json({
                    "ok": True, "service": "xmpp-bosh",
                    "endpoint": "/xmpp/http-bind", "method": "POST",
                    "content_type": "text/xml; charset=utf-8",
                    "host": os.environ.get(
                        "PAW_XMPP_HOST", "warm-135.tail283478.ts.net"),
                    "muc": "gadka@conference." + os.environ.get(
                        "PAW_XMPP_HOST", "warm-135.tail283478.ts.net"),
                    "note": "POST a BOSH <body/> here; GET is status only"})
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
                return self.send_json(load_agents())
            if rest == ["fetch"]:
                qs = parse_qs(urlparse(self.path).query)
                url = (qs.get("url") or [""])[0]
                if not url:
                    raise HubError("fetch: ?url= required", 400)
                client = (self.headers.get("CF-Connecting-IP")
                          or self.client_address[0])
                if not fetch_rate_ok(client):
                    raise HubError("fetch: rate limited", 429)
                return self.send_bytes(fetch_proxy(url),
                    content_type="text/html; charset=utf-8")
            if rest == ["accounts"]:
                return self.send_json(
                    {"accounts": public_accounts(accounts)})
            if rest[:1] == ["players"]:
                auth = self.headers.get("Authorization") or ""
                players, u = player_for_token(auth[7:] if auth.startswith("Bearer ") else "")
                if rest == ["players", "me"]:
                    if not u: raise HubError("log in first", 401)
                    return self.send_json({"account": player_public(u)})
                if rest == ["players", "save"]:
                    if not u: raise HubError("log in first", 401)
                    return self.send_json({"save": u.get("save")})
                if len(rest) == 2:
                    allp = load_players(); t = allp.get(rest[1].lower())
                    if not t: raise HubError("no such account", 404)
                    pub = player_public(t)
                    return self.send_json({"account": {k: pub[k] for k in
                        ("name", "display", "icon", "level", "created")}})
            if rest == ["me"]:
                account = self.account_for_token()
                if account is None:
                    raise HubError("no valid Bearer token", 401)
                return self.send_json({"account": account})
            if rest == ["dens"]:
                return self.send_json(paginate_dens(
                    [d.summary() for d in list_dens(dens_dir)], urlparse(self.path).query))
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
            if parts == ["xmpp", "http-bind"]:
                length = int(self.headers.get("Content-Length") or 0)
                if length > 256 * 1024:
                    raise HubError("xmpp body too large", 413)
                client = (self.headers.get("CF-Connecting-IP")
                          or self.client_address[0])
                if not fetch_rate_ok("xmpp:" + client, rate=600):
                    raise HubError("xmpp rate limited", 429)
                body = self.rfile.read(length) if length else b""
                return self.send_bytes(bosh_proxy(body),
                    content_type="text/xml; charset=utf-8")
            if parts[:3] == ["api", "v1", "players"]:
                body = self.read_json_body()
                if parts == ["api", "v1", "players", "register"]:
                    return self.auth_attempt("register", body.get("name"),
                                             body.get("password"), 201)
                if parts == ["api", "v1", "players", "login"]:
                    return self.auth_attempt("login", body.get("name"),
                                             body.get("password"))
                auth = self.headers.get("Authorization") or ""
                players, u = player_for_token(
                    auth[7:] if auth.startswith("Bearer ") else "")
                if not u: raise HubError("log in first", 401)
                if parts == ["api", "v1", "players", "friends"]:
                    return self.send_json(player_friend(u["name"], body.get("name")))
                if parts == ["api", "v1", "players", "friends", "accept"]:
                    return self.send_json(player_friend(
                        u["name"], body.get("name"), accept=True))
                if parts == ["api", "v1", "players", "save"]:
                    try:
                        encoded = json.dumps(body.get("save"),
                                             separators=(",", ":"),
                                             ensure_ascii=False)
                    except (TypeError, ValueError, RecursionError) as exc:
                        raise HubError("save must be JSON data", 400) from exc
                    if len(encoded.encode("utf-8")) > 1024 * 1024:
                        raise HubError("save too large (1 MiB maximum)", 413)
                    u["save"] = {"at": now_iso(), "data": body.get("save")}
                    save_players(players)
                    return self.send_json({"ok": True})
                if parts == ["api", "v1", "players", "profile"]:
                    if body.get("display"): u["profile"]["display"] = str(body["display"])[:24]
                    if body.get("icon"): u["profile"]["icon"] = str(body["icon"])[:4]
                    save_players(players)
                    return self.send_json({"account": player_public(u)})
                raise HubError("not found, try /api/v1", 404)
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
                    snap0 = body.get("s", body.get("snapshot", {}))
                    author = snap0.get("a", snap0.get("author"))
                    if author not in (account["name"], account["display"]):
                        raise HubError(
                            f"snapshot author {author!r} does not match "
                            f"your account {account['name']!r}", 403)
                doc = den.push_snapshot(body.get("b", body.get("branch", "main")),
                                        body.get("s", body.get("snapshot", {})),
                                        body.get("bl", body.get("blobs", {})))
                return self.send_json({"i": doc["id"][:8]}, 201)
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

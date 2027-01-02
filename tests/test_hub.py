import base64
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import hub
import migrate


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class MigrateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.src = self.tmp / "src"
        self.src.mkdir()
        env = ["git", "-C", str(self.src)]
        subprocess.run(env + ["init", "-q", "-b", "main"], check=True)
        subprocess.run(env + ["config", "user.name", "testpuppy"], check=True)
        subprocess.run(env + ["config", "user.email", "secret@example.invalid"],
                       check=True)
        (self.src / "a.txt").write_text("woof\n")
        (self.src / "bin.dat").write_bytes(b"\x00\x01\x02")
        subprocess.run(env + ["add", "."], check=True)
        subprocess.run(env + ["commit", "-qm", "first"], check=True)
        (self.src / "a.txt").write_text("woof bark\n")
        (self.src / "b.txt").write_text("new\n")
        subprocess.run(env + ["add", "."], check=True)
        subprocess.run(env + ["commit", "-qm", "second"], check=True)
        (self.src / "b.txt").unlink()
        subprocess.run(env + ["add", "-A"], check=True)
        subprocess.run(env + ["commit", "-qm", "third removes b"], check=True)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_migration_preserves_history_without_emails(self):
        dest = self.tmp / "dens" / "src"
        report = migrate.migrate(self.src, dest)
        self.assertEqual(report["commits_migrated"], 3)
        self.assertEqual(report["verify_problems"], [])
        den = hub.Den(dest)
        hist = den.history()
        self.assertEqual([s["message"] for s in hist],
                         ["third removes b", "second", "first"])
        self.assertEqual(hist[0]["author"], "testpuppy")
        self.assertEqual(set(hist[0]["files"]), {"a.txt", "bin.dat"})
        self.assertEqual(den.file_bytes("HEAD", "a.txt"), b"woof bark\n")
        self.assertEqual(den.file_bytes(hist[1]["id"], "b.txt"), b"new\n")
        self.assertIn("origin", hist[0])
        # anonymisation: the author email appears nowhere in the den
        for p in dest.rglob("*"):
            if p.is_file():
                self.assertNotIn(b"secret@example.invalid", p.read_bytes(),
                                 str(p))
        self.assertIn("-new", den.diff(hist[1]["id"], hist[0]["id"]))

    def test_migrated_den_works_with_paw_cli(self):
        paw = Path(__file__).resolve().parents[2] / "pawsnap" / "paw"
        if not paw.exists():
            self.skipTest("pawsnap sibling repo not present")
        dest = self.tmp / "dens" / "src"
        migrate.migrate(self.src, dest)
        out = subprocess.run([str(paw), "verify"], cwd=dest,
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout.strip(), "ok")
        out = subprocess.run([str(paw), "checkout", "main", "--force"],
                             cwd=dest, capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual((dest / "a.txt").read_text(), "woof bark\n")


class HubApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.dens = self.tmp / "dens"
        self.server = hub.serve(self.dens, "127.0.0.1", 0, token="test-token")
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever,
                                       daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        shutil.rmtree(self.tmp)

    def call(self, method, path, body=None, token=None):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={"Content-Type": "application/json",
                     **({"Authorization": f"Bearer {token}"} if token else {})})
        try:
            with urllib.request.urlopen(req) as res:
                return res.status, res.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read()

    def push(self, den, parents, files, message="snap", timestamp=1798332000):
        blobs = {sha(data): base64.b64encode(data).decode()
                 for data in files.values()}
        doc = {"m": message, "a": "osaka", "t": timestamp,
               "f": {p: sha(d) for p, d in files.items()}}
        if parents: doc["p"] = parents
        return self.call("POST", f"/api/v1/dens/{den}/snapshots",
                         {"b": "main", "s": doc, "bl": blobs},
                         token="test-token")

    def test_den_updated_sort_and_pagination(self):
        for name in ("alpha", "beta", "gamma", "empty"):
            self.call("POST", "/api/v1/dens", {"name": name}, token="test-token")
        self.push("alpha", [], {}, timestamp=1798332000)
        self.push("beta", [], {}, timestamp=1798333000)
        self.push("gamma", [], {}, timestamp=1798332000)
        for order, expected in (("asc", ["alpha", "gamma", "beta", "empty"]),
                                ("desc", ["beta", "alpha", "gamma", "empty"])):
            names = []
            for page in (1, 2):
                status, body = self.call("GET", f"/api/v1/dens?sort=updated&order={order}&per_page=2&page={page}")
                self.assertEqual(status, 200)
                result = json.loads(body)
                self.assertEqual((result["sort"], result["total"]), ("updated", 4))
                names.extend(d["name"] for d in result["dens"])
            self.assertEqual(names, expected)
        for query in ("sort=", "sort=updated&sort=name", "sort=UPDATED"):
            self.assertEqual(self.call("GET", "/api/v1/dens?" + query)[0], 400)

    def test_updated_sort_invalid_dates_last(self):
        items = [{"name": "bad", "head": {"time": "2026-02-30T00:00:00Z"}},
                 {"name": "empty", "head": None},
                 {"name": "valid", "head": {"time": "2026-02-28T00:00:00Z"}}]
        for order in ("asc", "desc"):
            result = hub.paginate_dens(items, "sort=updated&order=" + order)
            self.assertEqual([d["name"] for d in result["dens"]], ["valid", "bad", "empty"])

    def test_agent_flow_create_push_read_diff_verify(self):
        status, _ = self.call("POST", "/api/v1/dens", {"name": "demo"})
        self.assertEqual(status, 401)  # writes need the token
        status, body = self.call("POST", "/api/v1/dens", {"name": "demo"},
                                 token="test-token")
        self.assertEqual(status, 201)
        status, body = self.push("demo", [], {"a.txt": b"woof\n"}, "first")
        self.assertEqual(status, 201, body)
        first = json.loads(self.call("GET", "/api/v1/dens/demo/snapshots")[1])["snapshots"][0]["id"]
        status, body = self.push("demo", [first],
                                 {"a.txt": b"woof bark\n"}, "second")
        self.assertEqual(status, 201, body)
        second = json.loads(self.call("GET", "/api/v1/dens/demo/snapshots")[1])["snapshots"][0]["id"]

        status, body = self.call("GET", "/api/v1/dens")
        dens = json.loads(body)["dens"]
        self.assertEqual(dens[0]["name"], "demo")
        self.assertEqual(dens[0]["snapshots"], 2)
        self.assertEqual(dens[0]["verify_problems"], [])

        status, body = self.call("GET", "/api/v1/dens/demo/snapshots")
        msgs = [s["message"] for s in json.loads(body)["snapshots"]]
        self.assertEqual(msgs, ["second", "first"])

        status, body = self.call(
            "GET", "/api/v1/dens/demo/snapshots/HEAD/files/a.txt")
        self.assertEqual(body, b"woof bark\n")

        status, body = self.call(
            "GET", f"/api/v1/dens/demo/diff/{first}/{second}")
        self.assertIn(b"+woof bark", body)

        status, body = self.call("GET", "/api/v1/dens/demo/verify")
        self.assertTrue(json.loads(body)["ok"])

        status, body = self.call("GET", "/api/v1")
        self.assertIn("POST", json.loads(body))
        status, qbody = self.call("GET", "/api/v1/dens?q=1")
        self.assertNotIn(b"verify_problems", qbody); self.assertNotIn(b"  ", qbody)
        status, body = self.call("GET", "/llms.txt")
        self.assertIn(b"cipher", body.lower())

    def test_den_pagination_sorting_and_validation(self):
        for name in ("alpha", "beta", "gamma"):
            self.call("POST", "/api/v1/dens", {"name": name}, token="test-token")
        self.push("beta", [], {"a.txt": b"one"})
        status, body = self.call("GET", "/api/v1/dens?sort=snapshots&order=desc&per_page=2&page=1")
        result = json.loads(body)
        self.assertEqual(status, 200)
        self.assertEqual([d["name"] for d in result["dens"]], ["beta", "alpha"])
        self.assertEqual((result["total"], result["page"], result["per_page"]), (3, 1, 2))
        result = json.loads(self.call("GET", "/api/v1/dens?sort=name&order=desc&per_page=2&page=2")[1])
        self.assertEqual([d["name"] for d in result["dens"]], ["alpha"])
        self.assertEqual(json.loads(self.call("GET", "/api/v1/dens?page=9")[1])["dens"], [])
        self.assertNotIn("total", json.loads(self.call("GET", "/api/v1/dens")[1]))
        for query in ("page=0", "page=-1", "page=", "page=1&page=2", "per_page=101", "per_page=abc", "sort=owner", "order=DESC"):
            with self.subTest(query=query):
                self.assertEqual(self.call("GET", "/api/v1/dens?" + query)[0], 400)
        self.assertEqual(self.call("GET", "/api/v1/dens?page=1&q=1")[0], 200)

    def test_push_rejects_bad_hash_and_non_fast_forward(self):
        self.call("POST", "/api/v1/dens", {"name": "demo"},
                  token="test-token")
        status, body = self.push("demo", [], {"a.txt": b"woof\n"})
        first = json.loads(self.call("GET", "/api/v1/dens/demo/snapshots")[1])["snapshots"][0]["id"]
        # stale parent: not fast-forward
        status, body = self.push("demo", [], {"a.txt": b"other\n"})
        self.assertEqual(status, 409)
        # blob that does not hash to its name
        doc = {"parents": [first], "branch": "main", "message": "x",
               "author": "pedal", "time": "2026-12-27T01:00:00Z",
               "files": {"a.txt": sha(b"real")}}
        status, body = self.call(
            "POST", "/api/v1/dens/demo/snapshots",
            {"branch": "main", "snapshot": doc,
             "blobs": {sha(b"real"): base64.b64encode(b"fake").decode()}},
            token="test-token")
        self.assertEqual(status, 422)

    def test_push_rejects_merge_and_unknown_parent_before_writing(self):
        self.call("POST", "/api/v1/dens", {"name": "demo"},
                  token="test-token")
        status, body = self.push("demo", [], {"a.txt": b"first\n"})
        self.assertEqual(status, 201, body)
        first = json.loads(self.call(
            "GET", "/api/v1/dens/demo/snapshots")[1])["snapshots"][0]["id"]
        data = b"second\n"
        digest = sha(data)
        doc = {"parents": [first, "f" * 64], "branch": "main",
               "message": "merge attempt", "author": "pedal",
               "time": "2026-12-27T01:00:00Z", "files": {"a.txt": digest}}
        status, _ = self.call(
            "POST", "/api/v1/dens/demo/snapshots",
            {"snapshot": doc, "blobs": {digest: base64.b64encode(data).decode()}},
            token="test-token")
        self.assertEqual(status, 400)
        self.assertEqual(len(json.loads(self.call(
            "GET", "/api/v1/dens/demo/snapshots")[1])["snapshots"]), 1)

        doc["parents"] = ["f" * 64]
        status, _ = self.call(
            "POST", "/api/v1/dens/demo/snapshots",
            {"snapshot": doc, "blobs": {digest: base64.b64encode(data).decode()}},
            token="test-token")
        self.assertEqual(status, 422)
        self.assertEqual(len(json.loads(self.call(
            "GET", "/api/v1/dens/demo/snapshots")[1])["snapshots"]), 1)
        # missing blob
        status, body = self.call(
            "POST", "/api/v1/dens/demo/snapshots",
            {"branch": "main", "snapshot": doc, "blobs": {}},
            token="test-token")
        self.assertEqual(status, 422)

    def test_static_export_shape(self):
        self.call("POST", "/api/v1/dens", {"name": "demo"},
                  token="test-token")
        self.push("demo", [], {"README.md": b"# demo\n",
                               "bin.dat": b"\x00\xff"})
        out = self.tmp / "data"
        index = hub.export_static(self.dens, out)
        self.assertEqual(index["dens"][0]["name"], "demo")
        den = json.loads((out / "dens" / "demo.json").read_text())
        self.assertEqual(den["head_files"]["README.md"]["text"], "# demo\n")
        self.assertTrue(den["head_files"]["bin.dat"]["binary"])
        self.assertEqual(den["snapshots"][0]["changed"]["added"],
                         ["README.md", "bin.dat"])
        self.assertIn("# demo", den["snapshots"][0]["diff"])


class CorruptDataTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.den = hub.Den.create(self.tmp / "demo")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_broken_snapshot_is_reported_and_load_is_controlled(self):
        path = self.den.store / "snapshots" / ("a" * 64 + ".json")
        path.write_text("{broken", encoding="utf-8")
        self.assertEqual(self.den.verify(), ["!bad-snap:aaaaaaaa"])
        with self.assertRaisesRegex(hub.HubError, "invalid snapshot"):
            self.den.load_snapshot("a" * 64)

    def test_snapshot_wrong_field_types_do_not_crash_verify(self):
        path = self.den.store / "snapshots" / ("b" * 64 + ".json")
        path.write_text(json.dumps({"f": [], "p": 7}), encoding="utf-8")
        self.assertIn("!bad-files:bbbbbbbb", self.den.verify())
        self.assertIn("!bad-parents:bbbbbbbb", self.den.verify())
        with self.assertRaisesRegex(hub.HubError, "files must map"):
            self.den.load_snapshot("b" * 64)

    def test_invalid_compact_origin_and_timestamp_are_tolerated(self):
        expanded = hub.expand({"m": "x", "t": "bad", "f": {}, "o": []},
                              "c" * 64)
        self.assertEqual(expanded["time"], "bad")
        self.assertIsNone(expanded["origin"])

    def test_push_rejects_wrong_shapes_before_writing(self):
        with self.assertRaisesRegex(hub.HubError, "files must map"):
            self.den.push_snapshot("main", {"m": "x", "a": "y", "t": 1,
                "f": []}, {})
        with self.assertRaisesRegex(hub.HubError, "blobs must be an object"):
            self.den.push_snapshot("main", {"m": "x", "a": "y", "t": 1,
                "f": {}}, [])

    def test_accounts_file_corruption_is_explicit(self):
        path = self.tmp / "accounts.json"
        path.write_text("[]", encoding="utf-8")
        with self.assertRaisesRegex(hub.HubError, "expected object"):
            hub.load_accounts(path)

    def test_non_directory_dens_path_is_explicit(self):
        path = self.tmp / "not-a-dir"
        path.write_text("file", encoding="utf-8")
        with self.assertRaisesRegex(hub.HubError, "not a directory"):
            hub.list_dens(path)

    def test_manifest_rejects_traversal_and_absolute_paths(self):
        sid = "c" * 64
        path = self.den.store / "snapshots" / f"{sid}.json"
        path.write_text(json.dumps({"f": {"../escape": "d" * 64}, "p": []}))
        with self.assertRaisesRegex(hub.HubError, "files must map"):
            self.den.load_snapshot(sid)
        self.assertTrue(any(p.startswith("!bad-file:") for p in self.den.verify()))

    def test_agents_schema_and_urls(self):
        path = self.tmp / "agents.json"
        path.write_text('{"GET":["/api/v1"]}', encoding="utf-8")
        self.assertEqual(hub.load_agents(path)["GET"], ["/api/v1"])
        path.write_text('{"GET":7}', encoding="utf-8")
        with self.assertRaisesRegex(hub.HubError, "bad GET type"):
            hub.load_agents(path)
        self.assertTrue(hub.valid_http_url("https://example.org/a"))
        for bad in ("javascript:alert(1)", "//example.org", "https://user@example.org", "https://example.org:443"):
            self.assertFalse(hub.valid_http_url(bad), bad)

    def test_export_index_rejects_duplicate_ids(self):
        with self.assertRaisesRegex(hub.HubError, "duplicate or bad den id"):
            hub.validate_export_data({"dens": [{"name": "demo"}, {"name": "demo"}]},
                                     self.tmp, self.tmp)


class CipherCorpusParityTest(unittest.TestCase):
    def test_corpus100_val_enc_dec_roundtrip(self):
        # every corpus example must validate and re-encode to itself
        # in the canonical codec (sibling pawsnap/sz.py): catches
        # spec/codec drift like : status heads, ;clauses, PO topic.
        import importlib.util, re
        sz_path = Path(__file__).resolve().parents[2] / "pawsnap" / "sz.py"
        if not sz_path.exists():
            self.skipTest("pawsnap sibling repo not present")
        spec = importlib.util.spec_from_file_location("sz", sz_path)
        sz = importlib.util.module_from_spec(spec); spec.loader.exec_module(sz)
        corpus = (Path(__file__).resolve().parent.parent
                  / "cipher-corpus.md").read_text()
        rows = re.findall(r"^\| \d+ \| `([^`]+)`", corpus, re.M)
        self.assertEqual(len(rows), 100)
        for row in rows:
            self.assertEqual(sz.val(row), "ok", row)
            self.assertEqual(sz.enc(row), row, row)
            self.assertEqual(sz.enc(sz.dec(row)), row, (row, sz.dec(row)))
        # KP/KE punishment topics+args parity with pawszyfr 1.9.0,
        # and the hub spec/page must list them (no spec/codec drift)
        for row in ["p:KP kp0 kp4 KP8", "p:KE Ke21 ke22;ke970"]:
            self.assertEqual(sz.val(row), "ok", row)
            self.assertEqual(sz.enc(row), row, row)
            self.assertEqual(sz.enc(sz.dec(row)), row, row)
        root = Path(__file__).resolve().parent.parent
        for name in ["cipher.md", "cipher.html"]:
            text = (root / name).read_text()
            self.assertIn("KP KE", text, name)
            self.assertIn("kp", text, name)
            self.assertIn("+PH", text, name)
            self.assertIn("100", text, name)

class I18nParityTest(unittest.TestCase):
    def test_ui_pl_en_sz_parity_and_sz_valid(self):
        # real hub UI: EN/PL/SZ dicts same keys, index data-i18n keys
        # covered, lang switch present, every SZ string is valid SZv3
        # (placeholders sampled), not raw keys or Polish passthrough.
        import importlib.util, re
        root = Path(__file__).resolve().parent.parent
        app = (root / "app.js").read_text()
        blocks = {}
        for lang in ["en", "pl", "sz"]:
            m = re.search(r"\n  " + lang + r": \{(.*?)\n  \},", app, re.S)
            self.assertIsNotNone(m, lang)
            blocks[lang] = dict(re.findall(
                r'(\w+): "((?:[^"\\]|\\.)*)"', m.group(1)))
        self.assertEqual(set(blocks["en"]), set(blocks["pl"]))
        self.assertEqual(set(blocks["en"]), set(blocks["sz"]))
        self.assertGreaterEqual(len(blocks["en"]), 30)
        index = (root / "index.html").read_text()
        for key in re.findall(r'data-i18n="(\w+)"', index):
            self.assertIn(key, blocks["en"], key)
        for lang in ["en", "pl", "sz"]:
            self.assertIn('data-lang="' + lang + '"', index)
        sz_path = root.parent / "pawsnap" / "sz.py"
        if not sz_path.exists():
            self.skipTest("pawsnap sibling repo not present")
        spec = importlib.util.spec_from_file_location("sz", sz_path)
        sz = importlib.util.module_from_spec(spec); spec.loader.exec_module(sz)
        for key, val in blocks["sz"].items():
            sample = re.sub(r"\{id8\}", "abc123de", val)
            sample = re.sub(r"\{\w+\}", "5", sample)
            self.assertEqual(sz.val(sample), "ok", (key, sample))
            self.assertEqual(sz.enc(sample), sample, (key, sample))

if __name__ == "__main__":
    unittest.main()


class AccountsTest(unittest.TestCase):
    def test_account_token_author_binding(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            accounts_file = tmp / "accounts.private.json"
            osaka_token = hub.create_account(
                accounts_file, "osaka", "osaka", "climate")
            cwel_token = hub.create_account(accounts_file, "cwel")
            # only hashes at rest, never the token itself
            raw = accounts_file.read_text()
            self.assertNotIn(osaka_token, raw)
            self.assertIn("token_sha256", raw)
            accounts = hub.load_accounts(accounts_file)
            server = hub.serve(tmp / "dens", "127.0.0.1", 0, token=None,
                               accounts=accounts)
            port = server.server_address[1]
            thread = threading.Thread(target=server.serve_forever,
                                      daemon=True)
            thread.start()
            try:
                def call(method, path, body=None, token=None):
                    req = urllib.request.Request(
                        f"http://127.0.0.1:{port}{path}", method=method,
                        data=json.dumps(body).encode()
                        if body is not None else None,
                        headers={"Content-Type": "application/json",
                                 **({"Authorization": f"Bearer {token}"}
                                    if token else {})})
                    try:
                        with urllib.request.urlopen(req) as res:
                            return res.status, json.loads(res.read())
                    except urllib.error.HTTPError as exc:
                        return exc.code, json.loads(exc.read())

                status, body = call("GET", "/api/v1/accounts")
                self.assertEqual(status, 200)
                names = [a["name"] for a in body["accounts"]]
                self.assertEqual(names[:4],
                                 ["cwel", "debil", "pedal", "osaka"])
                self.assertNotIn("token_sha256", json.dumps(body))
                status, body = call("GET", "/api/v1/me",
                                    token=osaka_token)
                self.assertEqual(body["account"]["name"], "osaka")
                status, _ = call("POST", "/api/v1/dens",
                                 {"name": "demo"})
                self.assertEqual(status, 401)
                status, body = call("POST", "/api/v1/dens",
                                    {"name": "demo"}, token=osaka_token)
                self.assertEqual(status, 201)
                self.assertEqual(body["owner"], "osaka")
                data = b"woof\n"
                doc = {"parents": [], "branch": "main", "message": "x",
                       "author": "cwel",
                       "time": "2026-12-27T01:00:00Z",
                       "files": {"a.txt": sha(data)}}
                blobs = {sha(data): base64.b64encode(data).decode()}
                # osaka cannot push as cwel
                status, _ = call("POST", "/api/v1/dens/demo/snapshots",
                                 {"branch": "main", "snapshot": doc,
                                  "blobs": blobs}, token=osaka_token)
                self.assertEqual(status, 403)
                doc["author"] = "osaka"
                status, body = call("POST", "/api/v1/dens/demo/snapshots",
                                    {"branch": "main", "snapshot": doc,
                                     "blobs": blobs}, token=osaka_token)
                self.assertEqual(status, 201, body)
                self.assertEqual(len(body["i"]), 8)
                self.assertTrue(cwel_token.startswith("paw_"))
            finally:
                server.shutdown()
                server.server_close()
        finally:
            shutil.rmtree(tmp)


class FetchProxyTest(unittest.TestCase):
    def test_allowlist_and_ssrf_guards(self):
        for bad in ["http://www.google.com/", "https://evil.example/",
                    "https://user@www.google.com/", "https://127.0.0.1/"]:
            with self.assertRaises(hub.HubError):
                hub._fetch_check(bad)
    def test_google_host_passes_check(self):
        u = hub._fetch_check("https://www.google.com/search?q=paw")
        self.assertEqual(u.hostname, "www.google.com")
    def test_fetch_rate_limit(self):
        hub._fetch_hits.clear()
        for i in range(hub.FETCH_RATE):
            self.assertTrue(hub.fetch_rate_ok("203.0.113.9", now=1000 + i))
        self.assertFalse(hub.fetch_rate_ok("203.0.113.9", now=1031))
        self.assertTrue(hub.fetch_rate_ok("203.0.113.10", now=1031))
        self.assertTrue(hub.fetch_rate_ok("203.0.113.9", now=1061))

class BoshEndpointTest(unittest.TestCase):
    def test_get_status_and_post_proxy(self):
        # GET must say BOSH POST-only, not hub 404 (#gadka 1870);
        # POST still proxies body to Prosody upstream (mocked here)
        seen = {}
        orig = hub.bosh_proxy
        def fake_bosh(body):
            seen["body"] = body
            return (b"<body xmlns='http://jabber.org/protocol/httpbind'"
                    b" sid='s1'/>")
        hub.bosh_proxy = fake_bosh
        try:
            with tempfile.TemporaryDirectory() as td:
                server = hub.serve(Path(td) / "dens", "127.0.0.1", 0,
                                   token=None)
                port = server.server_address[1]
                thread = threading.Thread(target=server.serve_forever,
                                          daemon=True)
                thread.start()
                try:
                    with urllib.request.urlopen(
                            f"http://127.0.0.1:{port}/xmpp/http-bind") as r:
                        self.assertEqual(r.status, 200)
                        doc = json.loads(r.read())
                    self.assertEqual(doc["service"], "xmpp-bosh")
                    self.assertEqual(doc["method"], "POST")
                    self.assertNotIn("error", doc)
                    req = urllib.request.Request(
                        f"http://127.0.0.1:{port}/xmpp/http-bind",
                        data=b"<body rid='1'/>", method="POST",
                        headers={"Content-Type": "text/xml"})
                    with urllib.request.urlopen(req) as r:
                        self.assertEqual(r.status, 200)
                        self.assertIn(b"sid='s1'", r.read())
                    self.assertEqual(seen["body"], b"<body rid='1'/>")
                finally:
                    server.shutdown()
                    server.server_close()
        finally:
            hub.bosh_proxy = orig


class PlayersTest(unittest.TestCase):
    def test_auth_attempts_limited_per_account_and_ip_with_retry_and_reset(self):
        with tempfile.TemporaryDirectory() as td:
            old_path, old_limiter = hub.PLAYERS_PATH, hub.AUTH_ATTEMPTS
            hub.PLAYERS_PATH = Path(td) / "players.json"
            now = [100.0]
            hub.AUTH_ATTEMPTS = hub.AuthAttemptLimiter(limit=2, window=30,
                                                       clock=lambda: now[0])
            server = hub.serve(Path(td) / "dens", "127.0.0.1", 0, token=None)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            port = server.server_address[1]
            def request(name, password, ip="192.0.2.10", action="login"):
                req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/v1/players/{action}",
                    method="POST", data=json.dumps({"name":name,"password":password}).encode(),
                    headers={"Content-Type":"application/json", "X-Forwarded-For":ip})
                try:
                    with urllib.request.urlopen(req) as res:
                        return res.status, res.headers, json.loads(res.read())
                except urllib.error.HTTPError as exc:
                    return exc.code, exc.headers, json.loads(exc.read())
            try:
                request("player_one", "wrongpass")
                request("player_one", "wrongpass")
                status, headers, body = request("player_one", "wrongpass")
                self.assertEqual(status, 429)
                self.assertEqual(headers.get("Retry-After"), "30")
                self.assertIn("error", body)
                # Same account gets blocked from a different IP; another
                # account is independently blocked by the original IP.
                self.assertEqual(request("player_one", "wrongpass", "192.0.2.11")[0], 429)
                self.assertEqual(request("player_two", "wrongpass", "192.0.2.10")[0], 429)

                # Successful registration clears both account and IP counters.
                status, _, _ = request("player_three", "long-secret",
                                       "192.0.2.12", action="register")
                self.assertEqual(status, 201)
                # The successful request clears the whole IP bucket; a new
                # account can now make two failed attempts from that IP.
                self.assertEqual(request("player_two", "wrongpass", "192.0.2.12")[0], 404)
                self.assertEqual(request("player_two", "wrongpass", "192.0.2.12")[0], 404)
                self.assertEqual(request("player_four", "wrongpass", "192.0.2.12")[0], 429)
                # Attempts expire at the configured window boundary.
                now[0] += 31
                self.assertEqual(request("missing_user", "wrongpass")[0], 404)
            finally:
                server.shutdown(); server.server_close()
                hub.PLAYERS_PATH, hub.AUTH_ATTEMPTS = old_path, old_limiter

    def test_player_http_flow_register_friends_and_cloud_save(self):
        with tempfile.TemporaryDirectory() as td:
            old_path = hub.PLAYERS_PATH
            hub.PLAYERS_PATH = Path(td) / "players.private.json"
            server = hub.serve(Path(td) / "dens", "127.0.0.1", 0, token=None)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            port = server.server_address[1]
            def request(method, path, body=None, token=None):
                req = urllib.request.Request(
                    f"http://127.0.0.1:{port}{path}", method=method,
                    data=json.dumps(body).encode() if body is not None else None,
                    headers={"Content-Type":"application/json",
                             **({"Authorization":"Bearer " + token} if token else {})})
                try:
                    with urllib.request.urlopen(req) as res:
                        return res.status, json.loads(res.read())
                except urllib.error.HTTPError as exc:
                    return exc.code, json.loads(exc.read())
            try:
                status, one = request("POST", "/api/v1/players/register",
                                      {"name":"player_one", "password":"long-secret"})
                self.assertEqual(status, 201)
                status, two = request("POST", "/api/v1/players/register",
                                      {"name":"player_two", "password":"long-secret"})
                self.assertEqual(status, 201)
                status, _ = request("POST", "/api/v1/players/friends",
                                    {"name":"player_two"}, one["token"])
                self.assertEqual(status, 200)
                status, _ = request("POST", "/api/v1/players/friends/accept",
                                    {"name":"player_one"}, two["token"])
                self.assertEqual(status, 200)
                status, me = request("GET", "/api/v1/players/me", token=one["token"])
                self.assertEqual(me["account"]["friends"], ["player_two"])
                save = {"level": 4, "inventory": ["leaf", "stone"]}
                status, _ = request("POST", "/api/v1/players/save",
                                    {"save":save}, one["token"])
                self.assertEqual(status, 200)
                status, loaded = request("GET", "/api/v1/players/save", token=one["token"])
                self.assertEqual(loaded["save"]["data"], save)
                status, error = request("POST", "/api/v1/players/register",
                                        {"name":"bad/name", "password":"long-secret"})
                self.assertEqual(status, 400)
                self.assertIn("username", error["error"])
                status, error = request("POST", "/api/v1/players/save",
                                        {"save":"x" * (1024 * 1024 + 1)}, one["token"])
                self.assertEqual(status, 413)
                status, _ = request("GET", "/api/v1/players/me")
                self.assertEqual(status, 401)
                status, error = request("DELETE", "/api/v1/players/me",
                                        {"password":"wrong", "confirm":"player_one"},
                                        one["token"])
                self.assertEqual(status, 401)
                status, error = request("DELETE", "/api/v1/players/me",
                                        {"password":"long-secret", "confirm":"wrong"},
                                        one["token"])
                self.assertEqual(status, 400)
                status, result = request("DELETE", "/api/v1/players/me",
                                         {"password":"long-secret", "confirm":"player_one"},
                                         one["token"])
                self.assertEqual(status, 200)
                self.assertEqual(result["deleted"], "player_one")
                status, _ = request("GET", "/api/v1/players/me", token=one["token"])
                self.assertEqual(status, 401)
                remaining = json.loads(hub.PLAYERS_PATH.read_text())["players"]
                self.assertNotIn("player_one", remaining)
                self.assertNotIn("player_one", remaining["player_two"]["friends"])
            finally:
                server.shutdown(); server.server_close(); hub.PLAYERS_PATH = old_path

    def test_register_login_friends_save(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "players.private.json"
            r = hub.player_register("Janek", "secret123", p)
            self.assertEqual(r["account"]["name"], "janek")
            self.assertNotIn("secret123", p.read_text())
            with self.assertRaises(hub.HubError):
                hub.player_login("janek", "wrongpass", p)
            hub.player_register("natka", "secret123", p)
            self.assertEqual(hub.player_friend("janek", "natka", path=p)["state"], "requested")
            self.assertEqual(hub.player_friend("natka", "janek", accept=True, path=p)["state"], "friends")
            with self.assertRaises(hub.HubError):
                hub.player_friend("janek", "ghost99", path=p)
            players, u = hub.player_for_token(r["token"], p)
            self.assertEqual(u["friends"], ["natka"])

    def test_delete_player_cleans_relationships_and_revokes_session(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "players.json"
            one = hub.player_register("janek", "secret123", p)
            hub.player_register("natka", "secret123", p)
            hub.player_friend("janek", "natka", path=p)
            hub.player_friend("natka", "janek", accept=True, path=p)
            players = hub.load_players(p)
            players["janek"]["save"] = {"at":"now", "data":{"x":1}}
            hub.save_players(players, p)
            with self.assertRaisesRegex(hub.HubError, "dokładną nazwę"):
                hub.player_delete("janek", "secret123", "Janek", p)
            with self.assertRaisesRegex(hub.HubError, "hasło"):
                hub.player_delete("janek", "bad-password", "janek", p)
            result = hub.player_delete("janek", "secret123", "janek", p)
            self.assertEqual(result, {"ok": True, "deleted": "janek"})
            remaining = hub.load_players(p)
            self.assertNotIn("janek", remaining)
            self.assertEqual(remaining["natka"]["friends"], [])
            self.assertEqual(remaining["natka"]["requestsIn"], [])
            self.assertEqual(hub.player_for_token(one["token"], p), (None, None))

    def test_player_store_corruption_is_explicit_and_preserved(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "players.json"
            self.assertEqual(hub.load_players(p), {})
            p.write_text("{broken", encoding="utf-8")
            with self.assertRaisesRegex(hub.HubError, "invalid players file"):
                hub.player_register("janek", "secret123", p)
            self.assertEqual(p.read_text(encoding="utf-8"), "{broken")
            p.write_text(json.dumps({"players": []}), encoding="utf-8")
            with self.assertRaisesRegex(hub.HubError, "players must be an object"):
                hub.load_players(p)

    def test_player_store_rejects_malformed_credentials_and_lists(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "players.json"
            hub.player_register("janek", "secret123", p)
            players = json.loads(p.read_text(encoding="utf-8"))["players"]
            players["janek"]["salt"] = "bad"
            p.write_text(json.dumps({"players": players}), encoding="utf-8")
            with self.assertRaisesRegex(hub.HubError, "bad credentials"):
                hub.player_login("janek", "secret123", p)
            players["janek"]["salt"] = "a" * 32
            players["janek"]["friends"] = ["../bad"]
            p.write_text(json.dumps({"players": players}), encoding="utf-8")
            with self.assertRaisesRegex(hub.HubError, "bad friends"):
                hub.load_players(p)

    def test_player_store_rejects_bad_profile_and_cloud_save(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "players.json"
            hub.player_register("janek", "secret123", p)
            players = json.loads(p.read_text(encoding="utf-8"))["players"]
            players["janek"]["profile"]["level"] = True
            p.write_text(json.dumps({"players": players}), encoding="utf-8")
            with self.assertRaisesRegex(hub.HubError, "bad profile"):
                hub.load_players(p)

            players["janek"]["profile"]["level"] = 1
            players["janek"]["save"] = {"at": "now"}
            p.write_text(json.dumps({"players": players}), encoding="utf-8")
            with self.assertRaisesRegex(hub.HubError, "bad cloud save"):
                hub.load_players(p)

            players["janek"]["save"] = {"at": "now", "data": "x" * (1024 * 1024 + 1)}
            p.write_text(json.dumps({"players": players}), encoding="utf-8")
            with self.assertRaisesRegex(hub.HubError, "cloud save too large"):
                hub.load_players(p)

    def test_player_store_writes_canonical_private_file(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "nested" / "players.json"
            hub.player_register("janek", "secret123", p)
            raw = p.read_text(encoding="utf-8")
            self.assertTrue(raw.endswith("\n"))
            self.assertNotIn(": ", raw)
            self.assertEqual(sorted(p.parent.iterdir()), [p])
            self.assertEqual(p.stat().st_mode & 0o777, 0o600)

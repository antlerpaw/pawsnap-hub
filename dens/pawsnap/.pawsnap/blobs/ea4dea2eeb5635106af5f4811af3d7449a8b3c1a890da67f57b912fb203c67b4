import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import pawsnap
from pawsnap import Repo, PawError


class PawSnapTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.repo = Repo.init(self.root)
        self._cwd = os.getcwd()
        os.chdir(self.root)

    def tearDown(self):
        os.chdir(self._cwd)
        self.tmp.cleanup()

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def commit_all(self, message):
        pawsnap.op_add(self.repo, ["."])
        return pawsnap.op_commit(self.repo, message, "tester")

    def test_init_layout(self):
        self.assertTrue((self.root / ".pawsnap" / "den.json").exists())
        self.assertEqual(self.repo.current_branch(), "main")
        self.assertIsNone(self.repo.head_snapshot_id())
        with self.assertRaises(PawError):
            Repo.init(self.root)

    def test_add_commit_log(self):
        self.write("hello.txt", "woof\n")
        self.write("sub/deep.txt", "deep\n")
        snap = self.commit_all("first snapshot")
        self.assertEqual(len(snap["files"]), 2)
        self.assertEqual(snap["parents"], [])
        self.assertEqual(self.repo.head_snapshot_id(), snap["id"])
        hist = pawsnap.history(self.repo, snap["id"])
        self.assertEqual([s["message"] for s in hist], ["first snapshot"])
        # identical content is stored once
        self.write("copy.txt", "woof\n")
        snap2 = self.commit_all("add a copy")
        self.assertEqual(snap2["parents"], [snap["id"]])
        blobs = list((self.root / ".pawsnap" / "blobs").iterdir())
        self.assertEqual(len(blobs), 2)

    def test_status_and_diff(self):
        self.write("a.txt", "one\n")
        self.commit_all("one")
        self.write("a.txt", "two\n")
        self.write("new.txt", "fresh\n")
        st = pawsnap.status(self.repo)
        self.assertEqual(st["unstaged"], ["a.txt"])
        self.assertEqual(st["untracked"], ["new.txt"])
        self.assertEqual(st["staged"], [])
        out = pawsnap.diff_manifests(
            self.repo, self.repo.manifest_of(self.repo.head_snapshot_id()),
            self.repo.worktree_manifest(), "HEAD", "worktree",
            read_new=lambda rel: (self.root / rel).read_bytes())
        self.assertIn("-one", out)
        self.assertIn("+two", out)
        pawsnap.op_add(self.repo, ["a.txt"])
        st = pawsnap.status(self.repo)
        self.assertEqual(st["staged"], ["a.txt"])
        self.assertEqual(st["unstaged"], [])

    def test_empty_commit_refused(self):
        with self.assertRaises(PawError):
            pawsnap.op_commit(self.repo, "nothing", "tester")
        self.write("a.txt", "x\n")
        self.commit_all("real")
        with self.assertRaises(PawError):
            pawsnap.op_commit(self.repo, "again", "tester")

    def test_branch_and_checkout(self):
        self.write("a.txt", "main version\n")
        self.commit_all("on main")
        # create branch feature at same tip, switch, diverge
        (self.root / ".pawsnap" / "branches" / "feature").write_text(
            self.repo.head_snapshot_id() + "\n")
        pawsnap.op_checkout(self.repo, "feature")
        self.assertEqual(self.repo.current_branch(), "feature")
        self.write("a.txt", "feature version\n")
        self.write("only-feature.txt", "hi\n")
        self.commit_all("on feature")
        # back to main: file content restored, feature-only file removed
        pawsnap.op_checkout(self.repo, "main")
        self.assertEqual((self.root / "a.txt").read_text(), "main version\n")
        self.assertFalse((self.root / "only-feature.txt").exists())
        pawsnap.op_checkout(self.repo, "feature")
        self.assertEqual((self.root / "a.txt").read_text(), "feature version\n")
        self.assertTrue((self.root / "only-feature.txt").exists())

    def test_checkout_dirty_refused_and_force(self):
        self.write("a.txt", "v1\n")
        self.commit_all("v1")
        self.write("a.txt", "dirty\n")
        with self.assertRaises(PawError):
            pawsnap.op_checkout(self.repo, "main")
        pawsnap.op_checkout(self.repo, "main", force=True)
        self.assertEqual((self.root / "a.txt").read_text(), "v1\n")

    def test_checkout_snapshot_prefix(self):
        self.write("a.txt", "v1\n")
        first = self.commit_all("v1")
        self.write("a.txt", "v2\n")
        self.commit_all("v2")
        pawsnap.op_checkout(self.repo, first["id"][:10])
        self.assertEqual((self.root / "a.txt").read_text(), "v1\n")

    def test_deletion_staged_by_add_all(self):
        self.write("a.txt", "x\n")
        self.write("b.txt", "y\n")
        self.commit_all("both")
        (self.root / "b.txt").unlink()
        st = pawsnap.status(self.repo)
        self.assertEqual(st["unstaged"], ["b.txt"])
        snap = self.commit_all("drop b")
        self.assertEqual(sorted(snap["files"]), ["a.txt"])

    def test_pawignore(self):
        self.write(".pawignore", "*.log\nbuild/\n")
        self.write("keep.txt", "k\n")
        self.write("noise.log", "n\n")
        self.write("build/out.bin", "b\n")
        snap = self.commit_all("with ignores")
        self.assertEqual(sorted(snap["files"]), [".pawignore", "keep.txt"])

    def test_verify_detects_corruption(self):
        self.write("a.txt", "good\n")
        self.commit_all("good")
        self.assertEqual(pawsnap.op_verify(self.repo), [])
        blob = next((self.root / ".pawsnap" / "blobs").iterdir())
        blob.write_bytes(b"tampered")
        problems = pawsnap.op_verify(self.repo)
        self.assertTrue(any(p.startswith("!blob:") for p in problems))

    def test_checkout_path_traversal_refused(self):
        self.write("a.txt", "v1\n")
        snap = self.commit_all("v1")
        h = snap["files"]["a.txt"]
        for evil in ("../evil.txt", "/tmp/evil.txt", ".pawsnap/HEAD",
                     ".git/hooks/x", "sub/../../evil.txt"):
            doc = {"m": "evil", "a": "t", "t": 1, "f": {evil: h}}
            sid = pawsnap.sha256_hex(pawsnap.canonical(doc))
            pawsnap.write_json(
                self.root / ".pawsnap/snapshots" / f"{sid}.json", doc)
            with self.assertRaises(PawError, msg=evil):
                pawsnap.op_checkout(self.repo, sid, force=True)
            self.assertIn(f"!path:{evil}", pawsnap.op_verify(self.repo))
            (self.root / ".pawsnap/snapshots" / f"{sid}.json").unlink()
        self.assertFalse((self.root.parent / "evil.txt").exists())
        self.assertEqual((self.root / "a.txt").read_text(), "v1\n")
        self.assertEqual(self.repo.current_branch(), "main")

    def test_checkout_untracked_clash_refused(self):
        self.write("a.txt", "v1\n")
        first = self.commit_all("v1")
        self.write("b.txt", "tracked\n")
        self.commit_all("v2")
        pawsnap.op_checkout(self.repo, first["id"])
        self.write("b.txt", "mine, untracked\n")
        with self.assertRaises(PawError):
            pawsnap.op_checkout(self.repo, "main")
        self.assertEqual((self.root / "b.txt").read_text(),
                         "mine, untracked\n")
        pawsnap.op_checkout(self.repo, "main", force=True)
        self.assertEqual((self.root / "b.txt").read_text(), "tracked\n")

    def test_branch_name_traversal_refused(self):
        self.write("a.txt", "v1\n")
        self.commit_all("v1")
        for evil in ("../evil", "a/b", "HEAD", ".."):
            self.assertEqual(pawsnap.main(["branch", evil]), 1, evil)
        self.assertFalse((self.root / ".pawsnap/evil").exists())
        self.assertEqual(pawsnap.main(["branch", "ok-name_1.2"]), 0)

    def test_symlink_escapes_refused(self):
        outside = Path(self.tmp.name).parent / f"out-{os.getpid()}.txt"
        outside.write_text("secret\n")
        self.addCleanup(lambda: outside.unlink(missing_ok=True))
        self.write("a.txt", "v1\n")
        self.write("sub/b.txt", "v1\n")
        first = self.commit_all("v1")
        # explicit add of a link and add-all both refuse to read through it
        (self.root / "link.txt").symlink_to(outside)
        with self.assertRaises(PawError):
            pawsnap.op_add(self.repo, ["link.txt"])
        pawsnap.op_add(self.repo, ["."])
        self.assertNotIn("link.txt", self.repo.basket())
        # tracked file replaced by a link: checkout replaces the link
        # itself, the outside file is never written through
        (self.root / "a.txt").unlink()
        (self.root / "a.txt").symlink_to(outside)
        pawsnap.op_checkout(self.repo, first["id"], force=True)
        self.assertFalse((self.root / "a.txt").is_symlink())
        self.assertEqual((self.root / "a.txt").read_text(), "v1\n")
        self.assertEqual(outside.read_text(), "secret\n")
        # a symlinked parent dir would escape on write and on removal
        import shutil
        shutil.rmtree(self.root / "sub")
        (self.root / "sub").symlink_to(outside.parent)
        with self.assertRaises(PawError):
            pawsnap.op_checkout(self.repo, first["id"], force=True)
        self.assertEqual(outside.read_text(), "secret\n")

    def test_blob_hash_traversal_refused(self):
        self.write("a.txt", "v1\n")
        self.commit_all("v1")
        for evil in ("../../etc/passwd", "z" * 64, "ab", 42):
            doc = {"m": "evil", "a": "t", "t": 1, "f": {"a.txt": evil}}
            sid = pawsnap.sha256_hex(pawsnap.canonical(doc))
            pawsnap.write_json(
                self.root / ".pawsnap/snapshots" / f"{sid}.json", doc)
            with self.assertRaises(PawError, msg=str(evil)):
                pawsnap.op_checkout(self.repo, sid, force=True)
            self.assertIn("!blob-hash:a.txt", pawsnap.op_verify(self.repo))
            (self.root / ".pawsnap/snapshots" / f"{sid}.json").unlink()
        self.assertEqual((self.root / "a.txt").read_text(), "v1\n")
        # a crafted basket cannot commit a traversal path or bad hash
        h = self.repo.basket()["a.txt"]
        for basket in ({"../evil.txt": h}, {"a.txt": "../../etc/passwd"}):
            self.repo.set_basket(basket)
            with self.assertRaises(PawError):
                pawsnap.op_commit(self.repo, "evil", "t")

    def test_den_metadata_symlink_writes_refused(self):
        victim = self.root.parent / f"victim-{os.getpid()}.txt"
        victim.write_text("victim\n")
        self.addCleanup(lambda: victim.unlink(missing_ok=True))
        self.write("a.txt", "v1\n")
        self.commit_all("v1")
        # branch tip link: commit must not write the snapshot id through it
        branch = self.root / ".pawsnap/branches/main"
        branch.unlink(); branch.symlink_to(victim)
        with self.assertRaises(PawError):
            self.repo.branch_tip("main")
        with self.assertRaises(PawError):
            self.repo.set_branch_tip("main", "0" * 64)
        sid = sorted(p.stem for p in
                     (self.root / ".pawsnap/snapshots").glob("*.json"))[0]
        branch.unlink(); branch.write_text(sid + "\n")
        # HEAD link: neither read nor write follows it
        head = self.root / ".pawsnap/HEAD"
        head.unlink(); head.symlink_to(victim)
        with self.assertRaises(PawError):
            self.repo.current_branch()
        with self.assertRaises(PawError):
            self.repo.set_head("main")
        head.unlink(); head.write_text("main\n")
        # basket tmp link: atomic-write temp must not clobber the target
        tmp = self.root / ".pawsnap/basket.json.tmp"
        tmp.symlink_to(victim)
        with self.assertRaises(PawError):
            self.repo.set_basket({})
        tmp.unlink()
        # blob tmp link and pre-planted blob link both refuse
        data = b"new blob\n"
        h = pawsnap.sha256_hex(data)
        (self.root / ".pawsnap/blobs" / f"{h}.tmp").symlink_to(victim)
        with self.assertRaises(PawError):
            self.repo.store_blob(data)
        (self.root / ".pawsnap/blobs" / f"{h}.tmp").unlink()
        (self.root / ".pawsnap/blobs" / h).symlink_to(victim)
        with self.assertRaises(PawError):
            self.repo.store_blob(data)
        self.assertEqual(victim.read_text(), "victim\n")

    def test_init_and_snapshot_symlink_refused(self):
        # init through a symlinked .pawsnap would write into the target
        outside = Path(self.tmp.name) / "outside-den"
        outside.mkdir()
        target = Path(self.tmp.name) / "fresh"
        target.mkdir()
        (target / ".pawsnap").symlink_to(outside, target_is_directory=True)
        with self.assertRaises(PawError):
            Repo.init(target)
        self.assertEqual(list(outside.iterdir()), [])
        # a snapshot replaced by a link: load refuses, verify reports
        self.write("a.txt", "v1\n")
        snap = self.commit_all("v1")
        snap_path = self.root / ".pawsnap/snapshots" / f"{snap['id']}.json"
        keep = Path(self.tmp.name) / "keep.json"
        keep.write_text(snap_path.read_text())
        snap_path.unlink(); snap_path.symlink_to(keep)
        with self.assertRaises(PawError):
            self.repo.load_snapshot(snap["id"])
        self.assertIn(f"!symlink:{snap['id'][:8]}",
                      pawsnap.op_verify(self.repo))

    def test_crafted_den_content_refused(self):
        self.write("a.txt", "v1\n")
        snap = self.commit_all("v1")
        # branch tip is a path in disguise: push would read outside den
        branch = self.root / ".pawsnap/branches/main"
        branch.write_text("../../etc/passwd\n")
        with self.assertRaises(PawError):
            self.repo.head_snapshot_id()
        with self.assertRaises(PawError):
            pawsnap.op_push(self.repo, "https://hub.example/pawsnap")
        branch.write_text(snap["id"] + "\n")
        # snapshot prefix must be bare hex, empty matches nothing
        for bad in ("", "../", "zz", snap["id"] + "0"):
            with self.assertRaises(PawError, msg=bad):
                self.repo.load_snapshot(bad)
        # malformed basket: clean error, not a crash in status/commit
        basket = self.root / ".pawsnap/basket.json"
        for raw in ("{nope", "[1,2]", '"str"'):
            basket.write_text(raw)
            with self.assertRaises(PawError, msg=raw):
                pawsnap.status(self.repo)
        basket.write_text(pawsnap.canonical(snap["files"]).decode())
        # malformed snapshot docs: load refuses, verify reports
        bad_path = self.root / ".pawsnap/snapshots" / ("a" * 64 + ".json")
        for raw in ("{nope", "[1,2]", '{"f":[1]}', '{"p":"x","f":{}}'):
            bad_path.write_text(raw)
            with self.assertRaises(PawError, msg=raw):
                self.repo.load_snapshot("a" * 64)
            self.assertTrue(any(p.endswith("aaaaaaaa")
                                for p in pawsnap.op_verify(self.repo)), raw)
        bad_path.unlink()
        self.assertEqual(pawsnap.op_verify(self.repo), [])


    def test_verify_covers_head_branches_basket_parents(self):
        self.write("a.txt", "v1\n")
        snap = self.commit_all("v1")
        self.assertEqual(pawsnap.op_verify(self.repo), [])
        branch = self.root / ".pawsnap/branches/main"
        # dangling branch tip and crafted tip both reported, not clean
        branch.write_text("0" * 64 + "\n")
        self.assertIn("!no-snap:main:00000000", pawsnap.op_verify(self.repo))
        branch.write_text("../../etc/passwd\n")
        self.assertIn("!snap:main", pawsnap.op_verify(self.repo))
        branch.write_text(snap["id"] + "\n")
        # HEAD naming a missing branch
        head = self.root / ".pawsnap/HEAD"
        head.write_text("ghost\n")
        self.assertIn("!no-branch:ghost", pawsnap.op_verify(self.repo))
        head.write_text("main\n")
        # staged ghost blob, traversal path and bad hash in basket
        self.repo.set_basket({"a.txt": "1" * 64})
        self.assertIn("!basket-blob:a.txt", pawsnap.op_verify(self.repo))
        self.repo.set_basket({"../evil.txt": "nope"})
        probs = pawsnap.op_verify(self.repo)
        self.assertIn("!basket-path:../evil.txt", probs)
        self.assertIn("!basket-hash:../evil.txt", probs)
        self.repo.set_basket(dict(snap["files"]))
        # snapshot with a dangling / crafted parent (hash-correct doc)
        for parents, code in ((["2" * 64], "!no-parent:"), (["../x"], "!parent:")):
            doc = {"m": "orphan", "a": "t", "t": 1, "f": snap["files"],
                   "p": parents}
            sid = pawsnap.sha256_hex(pawsnap.canonical(doc))
            pawsnap.write_json(
                self.root / ".pawsnap/snapshots" / f"{sid}.json", doc)
            self.assertTrue(any(x.startswith(code)
                                for x in pawsnap.op_verify(self.repo)), code)
            (self.root / ".pawsnap/snapshots" / f"{sid}.json").unlink()
        self.assertEqual(pawsnap.op_verify(self.repo), [])

    def test_blob_integrity_commit_read_store_checkout(self):
        self.write("a.txt", "v1\n")
        snap = self.commit_all("v1")
        h = snap["files"]["a.txt"]
        blob = self.root / ".pawsnap/blobs" / h
        snaps = lambda: sorted(
            p.name for p in (self.root / ".pawsnap/snapshots").glob("*.json"))
        before = snaps()
        # crafted basket naming a ghost blob: commit refuses, tip and
        # snapshot set unchanged (no ghost enters history)
        self.repo.set_basket({"a.txt": "1" * 64})
        with self.assertRaises(PawError):
            pawsnap.op_commit(self.repo, "ghost", "tester")
        self.assertEqual(self.repo.head_snapshot_id(), snap["id"])
        self.assertEqual(snaps(), before)
        # corrupt blob: commit, read, checkout and diff all refuse,
        # and checkout leaves the worktree file untouched
        self.repo.set_basket(dict(snap["files"]))
        blob.write_bytes(b"corrupt")
        with self.assertRaises(PawError):
            pawsnap.op_commit(self.repo, "corrupt", "tester")
        with self.assertRaises(PawError):
            self.repo.read_blob(h)
        with self.assertRaises(PawError):
            pawsnap.op_checkout(self.repo, "main", force=True)
        self.assertEqual((self.root / "a.txt").read_text(), "v1\n")
        with self.assertRaises(PawError):
            pawsnap.diff_manifests(self.repo, snap["files"], {},
                                   "a", "b")
        self.assertEqual(snaps(), before)
        # re-adding the same content repairs the corrupt blob in place
        pawsnap.op_add(self.repo, ["."])
        self.assertEqual(self.repo.read_blob(h), b"v1\n")
        self.assertEqual(pawsnap.op_verify(self.repo), [])
        # a directory squatting on a blob name is an error, not a crash
        blob.unlink()
        blob.mkdir()
        with self.assertRaises(PawError):
            self.repo.read_blob(h)
        with self.assertRaises(PawError):
            self.repo.store_blob(b"v1\n")

    def test_snapshot_id_integrity_on_load(self):
        self.write("a.txt", "v1\n")
        snap = self.commit_all("v1")
        path = self.root / ".pawsnap/snapshots" / f"{snap['id']}.json"
        raw = path.read_text()
        # edited doc under the old id: every read path refuses, the
        # worktree and branch tip stay untouched, verify agrees
        doc = {"m": "forged", "a": "t", "t": 1, "f": snap["files"]}
        path.write_text(pawsnap.canonical(doc).decode())
        for fn in (lambda: self.repo.load_snapshot(snap["id"]),
                   lambda: pawsnap.history(self.repo, snap["id"]),
                   lambda: pawsnap.op_checkout(self.repo, "main", force=True),
                   lambda: pawsnap.op_push(self.repo, "https://hub.example/x")):
            with self.assertRaises(PawError):
                fn()
        self.assertEqual(pawsnap.main(["w"]), 1)
        self.assertEqual(pawsnap.main(["l"]), 1)
        self.assertEqual((self.root / "a.txt").read_text(), "v1\n")
        self.assertIn(f"!snap:{snap['id'][:8]}", pawsnap.op_verify(self.repo))
        path.write_text(raw)
        self.assertEqual(pawsnap.op_verify(self.repo), [])
        # hash-correct doc with crafted field types still refuses on
        # load instead of crashing history or following a bad parent
        for bad in ({"m": "x", "a": "t", "t": 1, "f": snap["files"],
                     "p": ["../x"]},
                    {"m": "x", "a": "t", "t": 1, "f": snap["files"],
                     "p": [42]},
                    {"m": ["x"], "a": "t", "t": 1, "f": snap["files"]},
                    {"m": "x", "a": "t", "t": 1, "f": {"a.txt": 42}}):
            sid = pawsnap.sha256_hex(pawsnap.canonical(bad))
            pawsnap.write_json(
                self.root / ".pawsnap/snapshots" / f"{sid}.json", bad)
            with self.assertRaises(PawError, msg=str(bad)):
                self.repo.load_snapshot(sid)
            (self.root / ".pawsnap/snapshots" / f"{sid}.json").unlink()
        # a snapshot file whose name is not a hash never loads by prefix
        (self.root / ".pawsnap/snapshots" / "abc.json").write_text(raw)
        with self.assertRaises(PawError):
            self.repo.load_snapshot("abc")
        (self.root / ".pawsnap/snapshots" / "abc.json").unlink()
        self.assertEqual(pawsnap.op_verify(self.repo), [])

    def test_den_marker_validated(self):
        self.write("a.txt", "v1\n")
        self.commit_all("v1")
        marker = self.root / ".pawsnap/den.json"
        raw = marker.read_text()
        self.assertEqual(Repo.find(self.root).root, self.root.resolve())
        # crafted / future-format / wrong-type markers refuse in find
        # and report in verify, never verify clean
        for bad in ('{"f":99}', '{"f":"2"}', '{"f":true}', '{"f":2,"o":42}',
                    '[2]', '"den"', 'not json', '{}'):
            marker.write_text(bad)
            with self.assertRaises(PawError, msg=bad):
                Repo.find(self.root)
            self.assertTrue(pawsnap.op_verify(self.repo), bad)
        # a directory or symlink squatting on the marker: no crash
        marker.unlink(); marker.mkdir()
        with self.assertRaises(PawError):
            Repo.find(self.root)
        self.assertIn("!den", pawsnap.op_verify(self.repo))
        marker.rmdir(); marker.symlink_to(self.root / "a.txt")
        with self.assertRaises(PawError):
            Repo.find(self.root)
        self.assertIn("!symlink:den.json", pawsnap.op_verify(self.repo))
        marker.unlink()
        # v1 long marker and hub owner marker still open and verify
        for good in ('{"format":1,"owner":"","tool":"pawsnap"}',
                     '{"f":2,"o":"cwel"}', raw):
            marker.write_text(good)
            self.assertEqual(Repo.find(self.root).root, self.root.resolve())
            self.assertEqual(pawsnap.op_verify(self.repo), [])

    def test_den_marker_form_purity_integrity(self):
        self.write("a.txt", "v1\n")
        self.commit_all("v1")
        marker = self.root / ".pawsnap/den.json"
        raw = marker.read_text()
        # mixed v1/v2 aliases, unknown keys and cross-era format
        # values: find refuses, verify reports, never clean - a
        # second format/owner must not hide in ignored fields
        for bad in ('{"f":2,"format":99}', '{"format":1,"f":2}',
                    '{"f":2,"o":"cwel","owner":"evil"}',
                    '{"f":2,"x":"\\u001b[31m"}', '{"f":1}',
                    '{"format":2}', '{"f":2.0}', '{"format":1.0}',
                    '{"o":"cwel"}', '{"owner":"cwel"}',
                    '{"format":1,"created":"whenever"}',
                    '{"format":1,"created":42}',
                    '{"format":1,"tool":42}'):
            marker.write_text(bad)
            with self.assertRaises(PawError, msg=bad):
                Repo.find(self.root)
            self.assertIn("!den", pawsnap.op_verify(self.repo), bad)
        # pure v2, hub owner and real v1 markers still open/verify
        for good in (raw, '{"f":2,"o":"cwel"}', '{"format":1}',
                     '{"format":1,"tool":"pawsnap",'
                     '"created":"2026-12-27T01:02:03Z"}',
                     '{"format":1,"owner":"","tool":"pawsnap"}'):
            marker.write_text(good)
            self.assertEqual(Repo.find(self.root).root,
                             self.root.resolve(), good)
            self.assertEqual(pawsnap.op_verify(self.repo), [], good)
        marker.write_text(raw)

    def test_snapshot_time_origin_fields_and_verify_parity(self):
        self.write("a.txt", "v1\n")
        snap = self.commit_all("v1")
        # hash-correct crafted docs: load refuses with PawError (no
        # OSError/IndexError crash in expand) and verify reports the
        # same doc instead of verifying clean
        for bad in ({"m": "x", "a": "t", "t": 10**18, "f": snap["files"]},
                    {"m": "x", "a": "t", "t": -1, "f": snap["files"]},
                    {"m": "x", "a": "t", "t": True, "f": snap["files"]},
                    {"m": "x", "a": "t", "t": "now", "f": snap["files"]},
                    {"m": "x", "a": "t", "t": 1, "f": snap["files"],
                     "o": ["only"]},
                    {"m": "x", "a": "t", "t": 1, "f": snap["files"],
                     "o": [42, None]},
                    # dict origins validate keys as well as values;
                    # crafted control keys must not verify clean.
                    {"m": "x", "a": "t", "t": 1, "f": snap["files"],
                     "o": {"vcs\x1b": "git"}},
                    {"m": "x", "a": "t", "t": 1, "f": snap["files"],
                     "o": None},
                    {"m": ["x"], "a": "t", "t": 1, "f": snap["files"]},
                    {"m": "x", "a": "t", "t": 1, "f": snap["files"],
                     "p": "x"}):
            sid = pawsnap.sha256_hex(pawsnap.canonical(bad))
            pawsnap.write_json(
                self.root / ".pawsnap/snapshots" / f"{sid}.json", bad)
            with self.assertRaises(PawError, msg=str(bad)):
                self.repo.load_snapshot(sid)
            self.assertIn(f"!snap:{sid[:8]}",
                          pawsnap.op_verify(self.repo), str(bad))
            (self.root / ".pawsnap/snapshots" / f"{sid}.json").unlink()
        # real origin pair and boundary time still load and verify
        good = {"m": "x", "a": "t", "t": 253402300799,
                "f": snap["files"], "o": ["0" * 40, "pawsnap"]}
        sid = pawsnap.sha256_hex(pawsnap.canonical(good))
        pawsnap.write_json(
            self.root / ".pawsnap/snapshots" / f"{sid}.json", good)
        self.assertEqual(self.repo.load_snapshot(sid)["origin"]["commit"],
                         "0" * 40)
        self.assertEqual(pawsnap.op_verify(self.repo), [])
        (self.root / ".pawsnap/snapshots" / f"{sid}.json").unlink()
        # verify reports, never crashes: blob dir squatting, no HEAD
        h = snap["files"]["a.txt"]
        blob = self.root / ".pawsnap/blobs" / h
        blob.unlink(); blob.mkdir()
        probs = pawsnap.op_verify(self.repo)
        self.assertIn("!basket-blob:a.txt", probs)
        self.assertTrue(any(x.startswith("!no-blob:") for x in probs))
        blob.rmdir(); blob.write_bytes(b"v1\n")
        head = self.root / ".pawsnap/HEAD"
        head.unlink()
        self.assertIn("!no-file:HEAD", pawsnap.op_verify(self.repo))
        with self.assertRaises(PawError):
            pawsnap.status(self.repo)
        head.write_text("main\n")
        self.assertEqual(pawsnap.op_verify(self.repo), [])

    def test_den_entry_type_encoding_integrity(self):
        self.write("a.txt", "v1\n")
        snap = self.commit_all("v1")
        den = self.root / ".pawsnap"
        # non-UTF8 HEAD/branch: PawError on read, reported in verify
        head = den / "HEAD"; head.write_bytes(b"\xff\xfe")
        with self.assertRaises(PawError):
            pawsnap.status(self.repo)
        self.assertIn("!text:HEAD", pawsnap.op_verify(self.repo))
        head.write_text("main\n")
        tip = den / "branches/main"; raw_tip = tip.read_text()
        tip.write_bytes(b"\xff")
        with self.assertRaises(PawError):
            self.repo.branch_tip("main")
        self.assertIn("!snap:main", pawsnap.op_verify(self.repo))
        tip.write_text(raw_tip)
        # directory squatting on basket.json / a snapshot doc
        basket = den / "basket.json"; raw_basket = basket.read_text()
        basket.unlink(); basket.mkdir()
        with self.assertRaises(PawError):
            self.repo.basket()
        self.assertIn("!basket", pawsnap.op_verify(self.repo))
        basket.rmdir(); basket.write_text(raw_basket)
        fake = den / "snapshots/deadbeef.json"; fake.mkdir()
        with self.assertRaises(PawError):
            self.repo.load_snapshot("deadbeef")
        self.assertIn("!json:deadbeef", pawsnap.op_verify(self.repo))
        fake.rmdir()
        # branches replaced by a file: no iterdir crash, verify reports
        import shutil
        shutil.rmtree(den / "branches")
        (den / "branches").write_text("x")
        with self.assertRaises(PawError):
            self.repo.branches()
        self.assertIn("!den-dir:branches", pawsnap.op_verify(self.repo))
        (den / "branches").unlink(); (den / "branches").mkdir()
        (den / "branches/main").write_text(raw_tip)
        # crafted .pawignore (non-UTF8 or directory) refuses, reports
        ignore = self.root / ".pawignore"; ignore.write_bytes(b"\xff")
        with self.assertRaises(PawError):
            pawsnap.status(self.repo)
        self.assertIn("!ignore", pawsnap.op_verify(self.repo))
        ignore.unlink(); ignore.mkdir()
        with self.assertRaises(PawError):
            pawsnap.status(self.repo)
        self.assertIn("!ignore", pawsnap.op_verify(self.repo))
        ignore.rmdir()
        self.assertEqual(pawsnap.op_verify(self.repo), [])
        self.assertEqual(self.repo.load_snapshot(snap["id"])["message"], "v1")

    def test_snapshot_core_manifest_integrity(self):
        self.write("a.txt", "v1\n")
        snap = self.commit_all("v1")
        blob = snap["files"]["a.txt"]
        den = self.root / ".pawsnap"
        def plant(doc):
            sid = pawsnap.sha256_hex(pawsnap.canonical(doc))
            pawsnap.write_json(den / "snapshots" / f"{sid}.json", doc)
            return sid
        base = {"m": "x", "a": "y", "t": 1, "f": {"a.txt": blob}}
        crafted = [{}, {"m": "x", "f": {}},
                   {**base, "f": {"../evil": blob}},
                   {**base, "f": {".pawsnap/HEAD": blob}},
                   {**base, "f": {"a.txt": "../blobs/x"}},
                   {**base, "p": [snap["id"], snap["id"]]},
                   {**base, "p": [[snap["id"]]]},
                   {**base, "b": "../evil"}, {**base, "b": 7}]
        for doc in crafted:
            sid = plant(doc)
            with self.assertRaises(PawError):
                self.repo.load_snapshot(sid)
            self.assertIn(f"!snap:{sid[:8]}", pawsnap.op_verify(self.repo))
            (den / "snapshots" / f"{sid}.json").unlink()
        # legit v2 root (no p/b) and v1 long form still load + verify
        ok = plant(base)
        self.assertEqual(self.repo.load_snapshot(ok)["message"], "x")
        (den / "snapshots" / f"{ok}.json").unlink()
        self.assertEqual(pawsnap.op_verify(self.repo), [])

    def test_manifest_tree_shape_integrity(self):
        self.write("a/b.txt", "nested\n")
        self.write("a/c.txt", "sibling\n")
        snap = self.commit_all("v1")
        blob = snap["files"]["a/b.txt"]
        den = self.root / ".pawsnap"
        # hash-correct crafted manifests that can never check out:
        # a file that is also a directory, NUL/surrogate/oversize
        # components. Load refuses, verify reports, never clean.
        for files in ({"a": blob, "a/b": blob},
                      {"a/b": blob, "a/b/c/d": blob},
                      {"a\x00b": blob}, {"a\ud800b": blob},
                      {"x" * 256: blob}):
            doc = {"m": "x", "a": "y", "t": 1, "f": files}
            sid = pawsnap.sha256_hex(pawsnap.canonical(doc))
            pawsnap.write_json(den / "snapshots" / f"{sid}.json", doc)
            with self.assertRaises(PawError, msg=str(files)):
                self.repo.load_snapshot(sid)
            self.assertIn(f"!snap:{sid[:8]}",
                          pawsnap.op_verify(self.repo), str(files))
            (den / "snapshots" / f"{sid}.json").unlink()
        # crafted basket with the same conflict: verify reports it,
        # commit and checkout refuse with PawError, nothing written
        tip = self.repo.head_snapshot_id()
        self.repo.set_basket({"a": blob, "a/b": blob})
        self.assertIn("!basket-tree:a/b", pawsnap.op_verify(self.repo))
        with self.assertRaises(PawError):
            pawsnap.op_commit(self.repo, "bad", "t")
        self.assertEqual(self.repo.head_snapshot_id(), tip)
        with self.assertRaises(PawError):
            pawsnap.op_checkout(self.repo, "main", force=True)
        self.assertEqual((self.root / "a/b.txt").read_text(), "nested\n")
        # legit nested manifest still loads, verifies, checks out
        self.repo.set_basket(dict(snap["files"]))
        self.assertEqual(pawsnap.op_verify(self.repo), [])
        self.assertEqual(pawsnap.op_checkout(self.repo, "main",
                                             force=True), "@main")

    def test_snapshot_mixed_form_and_inner_id_integrity(self):
        self.write("a.txt", "x\n")
        snap = self.commit_all("v1")
        blob = snap["files"]["a.txt"]
        den = self.root / ".pawsnap"
        v2 = {"m": "x", "a": "y", "t": 1, "f": {"a.txt": blob}}
        v1 = {"message": "x", "author": "y",
              "time": "2026-01-01T00:00:00Z", "files": {"a.txt": blob}}
        # hash-correct crafted docs whose second form/unknown field
        # every reader silently ignores: mixed v1+v2 aliases, a lone
        # alias from the other form, unknown key, wrong inner id.
        # Load refuses, verify reports, never clean.
        for doc in ({**v2, "files": {"evil.txt": blob}},
                    {**v2, "message": "OTHER"},
                    {**v2, "parents": [snap["id"]]},
                    {**v2, "p": [], "parents": [snap["id"]]},
                    {**v1, "f": {"evil.txt": blob}},
                    {**v1, "t": 1},
                    {**v2, "zzz": {"hidden": [1, 2]}},
                    {**v1, "id": "0" * 64},
                    {**v2, "id": snap["id"]}):
            sid = pawsnap.sha256_hex(pawsnap.canonical(
                {k: v for k, v in doc.items() if k != "id"}))
            pawsnap.write_json(den / "snapshots" / f"{sid}.json", doc)
            with self.assertRaises(PawError, msg=str(doc)):
                self.repo.load_snapshot(sid)
            self.assertIn(f"!snap:{sid[:8]}",
                          pawsnap.op_verify(self.repo), str(doc))
            (den / "snapshots" / f"{sid}.json").unlink()
        # pure v1 with its own inner id and pure v2 still pass
        sid = pawsnap.sha256_hex(pawsnap.canonical(v1))
        pawsnap.write_json(den / "snapshots" / f"{sid}.json",
                           {**v1, "id": sid})
        self.assertEqual(self.repo.load_snapshot(sid)["message"], "x")
        self.assertEqual(pawsnap.op_verify(self.repo), [])

    def test_duplicate_json_keys_refuse_and_report(self):
        self.write("a.txt", "x\n")
        snap = self.commit_all("v1")
        blob = snap["files"]["a.txt"]
        den = self.root / ".pawsnap"
        # snapshot whose raw text hides a first message/manifest entry
        # behind a duplicate key: parsed doc hash-matches its filename,
        # so plain json.loads would load it and verify clean
        doc = {"m": "real", "a": "y", "t": 1, "f": {"a.txt": blob}}
        sid = pawsnap.sha256_hex(pawsnap.canonical(doc))
        for raw in ('{"a":"y","f":{"a.txt":"%s"},"m":"HIDDEN",'
                    '"m":"real","t":1}' % blob,
                    '{"a":"y","f":{"a.txt":"%s","a.txt":"%s"},'
                    '"m":"real","t":1}' % ("0" * 64, blob)):
            (den / "snapshots" / f"{sid}.json").write_text(raw)
            with self.assertRaises(PawError, msg=raw):
                self.repo.load_snapshot(sid)
            self.assertIn(f"!json:{sid[:8]}",
                          pawsnap.op_verify(self.repo), raw)
        (den / "snapshots" / f"{sid}.json").unlink()
        # basket hiding a first staged hash behind a duplicate key
        basket = den / "basket.json"; raw_basket = basket.read_text()
        basket.write_text('{"a.txt":"%s","a.txt":"%s"}'
                          % ("0" * 64, blob))
        with self.assertRaises(PawError):
            self.repo.basket()
        self.assertIn("!basket", pawsnap.op_verify(self.repo))
        basket.write_text(raw_basket)
        # den marker hiding a future format behind a duplicate key
        marker = den / "den.json"; raw_marker = marker.read_text()
        marker.write_text('{"f":99,"f":2}')
        with self.assertRaises(PawError):
            Repo.find(self.root)
        self.assertTrue(pawsnap.op_verify(self.repo))
        marker.write_text(raw_marker)
        # legit docs still load and verify clean
        self.assertEqual(self.repo.load_snapshot(snap["id"])["message"],
                         "v1")
        self.assertEqual(pawsnap.op_verify(self.repo), [])

    def test_total_path_length_integrity(self):
        self.write("a.txt", "x\n")
        snap = self.commit_all("v1")
        blob = snap["files"]["a.txt"]
        den = self.root / ".pawsnap"
        # every component legal (200 bytes) but the whole path past
        # PATH_MAX: hash-correct doc verified clean and loaded, then
        # checkout crashed with OSError. Now load refuses, verify
        # reports, checkout/basket refuse with PawError, no crash.
        long_rel = "/".join(["d" * 200] * 25 + ["f.txt"])
        self.assertGreater(len(long_rel), 4096)
        self.assertFalse(pawsnap.safe_rel(long_rel))
        doc = {"m": "x", "a": "y", "t": 1, "f": {long_rel: blob}}
        sid = pawsnap.sha256_hex(pawsnap.canonical(doc))
        pawsnap.write_json(den / "snapshots" / f"{sid}.json", doc)
        with self.assertRaises(PawError):
            self.repo.load_snapshot(sid)
        problems = pawsnap.op_verify(self.repo)
        self.assertIn(f"!snap:{sid[:8]}", problems)
        self.assertTrue(any(p.startswith("!path:") for p in problems))
        with self.assertRaises(PawError):
            pawsnap.op_checkout(self.repo, sid, force=True)
        (den / "snapshots" / f"{sid}.json").unlink()
        # crafted basket with the same path: verify reports, commit
        # and checkout refuse, tip and worktree untouched
        tip = self.repo.head_snapshot_id()
        self.repo.set_basket({long_rel: blob})
        self.assertTrue(any(p.startswith("!basket-path:")
                            for p in pawsnap.op_verify(self.repo)))
        with self.assertRaises(PawError):
            pawsnap.op_commit(self.repo, "bad", "t")
        self.assertEqual(self.repo.head_snapshot_id(), tip)
        with self.assertRaises(PawError):
            pawsnap.op_checkout(self.repo, "main", force=True)
        self.assertEqual((self.root / "a.txt").read_text(), "x\n")
        # under the rel cap but overflowing once this root is
        # prefixed: checkout preflight still refuses, never crashes
        target_len = min(4094, 4096 - len(self.root.as_posix()))
        chars = ["e"] * target_len
        for i in range(200, target_len, 201):
            chars[i] = "/"
        near = "".join(chars)
        self.assertTrue(pawsnap.safe_rel(near), len(near))
        self.assertGreaterEqual(
            len((self.root / near).as_posix().encode()), 4096)
        self.repo.set_basket({near: blob})
        with self.assertRaises(PawError):
            pawsnap.op_checkout(self.repo, "main", force=True)
        self.assertEqual((self.root / "a.txt").read_text(), "x\n")
        # legit deep-but-sane path still commits, verifies, checks out
        deep = "/".join(["sub"] * 10 + ["deep.txt"])
        self.write(deep, "deep\n")
        self.repo.set_basket(dict(snap["files"]))
        snap2 = self.commit_all("deep")
        self.assertIn(deep, snap2["files"])
        self.assertEqual(pawsnap.op_verify(self.repo), [])
        self.assertEqual(pawsnap.op_checkout(self.repo, "main",
                                             force=True), "@main")

    def test_deeply_nested_json_refuses_and_reports(self):
        self.write("a.txt", "x\n")
        snap = self.commit_all("base")
        den = self.root / ".pawsnap"
        deep = "[" * 20000 + "]" * 20000
        # nested basket: status/commit refuse PawError, verify reports,
        # never a RecursionError traceback out of the JSON decoder
        basket = den / "basket.json"; raw_basket = basket.read_text()
        basket.write_text(deep)
        with self.assertRaises(PawError):
            pawsnap.status(self.repo)
        with self.assertRaises(PawError):
            pawsnap.op_commit(self.repo, "x", "tester")
        self.assertIn("!basket", pawsnap.op_verify(self.repo))
        basket.write_text(raw_basket)
        # nested den marker: find refuses, verify reports
        marker = den / "den.json"; raw_marker = marker.read_text()
        marker.write_text(deep)
        with self.assertRaises(PawError):
            Repo.find(self.root)
        self.assertTrue(pawsnap.op_verify(self.repo))
        marker.write_text(raw_marker)
        # nested snapshot doc squatting on a hash name: load refuses,
        # verify reports, real history untouched
        fake = "0" * 64
        (den / "snapshots" / f"{fake}.json").write_text(deep)
        with self.assertRaises(PawError):
            self.repo.load_snapshot(fake)
        self.assertTrue(any(p.startswith("!json:")
                            for p in pawsnap.op_verify(self.repo)))
        (den / "snapshots" / f"{fake}.json").unlink()
        self.assertEqual(self.repo.load_snapshot(snap["id"])["id"],
                         snap["id"])
        self.assertEqual(pawsnap.op_verify(self.repo), [])

    def test_missing_basket_refuses_and_reports(self):
        self.write("a.txt", "x\n")
        snap = self.commit_all("base")
        den = self.root / ".pawsnap"
        basket = den / "basket.json"; raw_basket = basket.read_text()
        tip = (den / "branches/main").read_text()
        snaps = sorted(p.name for p in (den / "snapshots").iterdir())
        basket.unlink()
        # missing basket is crafted den state, not empty staging:
        # status/add/commit/checkout refuse, verify reports, and no
        # empty-manifest snapshot silently wipes the tracked files
        with self.assertRaises(PawError):
            pawsnap.status(self.repo)
        with self.assertRaises(PawError):
            pawsnap.op_add(self.repo, ["."])
        with self.assertRaises(PawError):
            pawsnap.op_commit(self.repo, "wipe", "tester")
        with self.assertRaises(PawError):
            pawsnap.op_checkout(self.repo, "main", force=True)
        self.assertIn("!basket", pawsnap.op_verify(self.repo))
        self.assertEqual((den / "branches/main").read_text(), tip)
        self.assertEqual(sorted(p.name for p in
                                (den / "snapshots").iterdir()), snaps)
        self.assertEqual((self.root / "a.txt").read_text(), "x\n")
        basket.write_text(raw_basket)
        self.assertEqual(self.repo.basket(), snap["files"])
        self.assertEqual(pawsnap.op_verify(self.repo), [])

    def test_special_files_never_block_or_crash(self):
        if not hasattr(os, "mkfifo"):
            self.skipTest("no mkfifo")
        self.write("a.txt", "x\n")
        snap = self.commit_all("base")
        # untracked FIFO: status/add-all/diff skip it like a symlink
        # instead of blocking forever reading it; explicit add refuses
        os.mkfifo(self.root / "pipe")
        self.assertEqual(pawsnap.status(self.repo),
                         {"staged": [], "unstaged": [], "untracked": []})
        self.assertEqual(pawsnap.op_add(self.repo, ["."]), [])
        with self.assertRaises(PawError):
            pawsnap.op_add(self.repo, ["pipe"])
        # checkout onto an untracked FIFO replaces it, never writes
        # through it (which would block) and leaves a regular file
        (self.root / "a.txt").unlink()
        os.mkfifo(self.root / "a.txt")
        self.assertEqual(pawsnap.op_checkout(self.repo, "main",
                                             force=True), "@main")
        self.assertTrue((self.root / "a.txt").is_file())
        self.assertEqual((self.root / "a.txt").read_text(), "x\n")
        # tracked file replaced by a FIFO stages as a deletion on
        # add-all, exactly like a symlink replacement
        (self.root / "a.txt").unlink()
        os.mkfifo(self.root / "a.txt")
        self.assertEqual(pawsnap.status(self.repo)["unstaged"], ["a.txt"])
        self.assertEqual(pawsnap.op_add(self.repo, ["."]), ["-a.txt"])
        self.assertEqual(self.repo.basket(), {})
        # a directory at a tracked file path refuses checkout in
        # preflight instead of crashing unlink/mkdir midway
        (self.root / "a.txt").unlink()
        (self.root / "a.txt").mkdir()
        (self.root / "a.txt" / "keep").write_text("keep\n")
        with self.assertRaises(PawError):
            pawsnap.op_checkout(self.repo, snap["id"], force=True)
        self.assertEqual((self.root / "a.txt" / "keep").read_text(),
                         "keep\n")
        self.assertEqual(pawsnap.op_verify(self.repo), [])

    def test_lone_surrogate_text_refuses_and_reports(self):
        self.write("a.txt", "x\n")
        snap = self.commit_all("base")
        # hash-correct docs with a lone surrogate in message, author
        # or origin: load refuses and verify reports, never verifies
        # clean then crashes log with UnicodeEncodeError on print
        for bad in ({"m": "x\ud800y", "a": "t", "t": 1,
                     "f": snap["files"]},
                    {"m": "x", "a": "t\udfff", "t": 1,
                     "f": snap["files"]},
                    {"m": "x", "a": "t", "t": 1, "f": snap["files"],
                     "o": ["0" * 40, "repo\ud800"]},
                    {"message": "x\ud800", "author": "t",
                     "time": "2026-01-01T00:00:00Z",
                     "files": snap["files"]}):
            sid = pawsnap.sha256_hex(pawsnap.canonical(bad))
            pawsnap.write_json(
                self.root / ".pawsnap/snapshots" / f"{sid}.json", bad)
            with self.assertRaises(PawError, msg=repr(bad)):
                self.repo.load_snapshot(sid)
            self.assertIn(f"!snap:{sid[:8]}",
                          pawsnap.op_verify(self.repo), repr(bad))
            (self.root / ".pawsnap/snapshots" / f"{sid}.json").unlink()
        # commit never mints one either (non-UTF8 argv surrogates),
        # and the branch tip does not move
        self.write("a.txt", "y\n")
        pawsnap.op_add(self.repo, ["."])
        for msg, author in (("bad\ud800", "t"), ("ok", "t\udfff")):
            with self.assertRaises(PawError):
                pawsnap.op_commit(self.repo, msg, author)
        self.assertEqual(self.repo.head_snapshot_id(), snap["id"])
        # den owner surrogate refuses on find and reports in verify
        marker = self.root / ".pawsnap/den.json"
        raw = marker.read_text()
        marker.write_text('{"f":2,"o":"cwel\\ud800"}')
        with self.assertRaises(PawError):
            Repo.find(self.root)
        self.assertIn("!den", pawsnap.op_verify(self.repo))
        marker.write_text(raw)
        # real unicode text still commits, loads and verifies
        good = pawsnap.op_commit(self.repo, "woof \U0001f43e zażółć",
                                 "t")
        self.assertEqual(self.repo.load_snapshot(good["id"])["message"],
                         "woof \U0001f43e zażółć")
        self.assertEqual(pawsnap.op_verify(self.repo), [])

    def test_control_char_text_refuses_and_reports(self):
        self.write("a.txt", "x\n")
        snap = self.commit_all("base")
        h = snap["files"]["a.txt"]
        # hash-correct docs with terminal controls in message (ESC,
        # CR), author (newline), origin (ESC) or a manifest path
        # (ESC/newline): load refuses, verify reports, and no problem
        # string itself emits the control bytes
        for bad in ({"m": "x\x1b[31mred", "a": "t", "t": 1,
                     "f": snap["files"]},
                    {"m": "x\rforged", "a": "t", "t": 1,
                     "f": snap["files"]},
                    {"m": "x", "a": "t\nforged", "t": 1,
                     "f": snap["files"]},
                    {"m": "x", "a": "t", "t": 1, "f": snap["files"],
                     "o": ["0" * 40, "repo\x1b"]},
                    {"m": "x", "a": "t", "t": 1,
                     "f": {"a\x1b.txt": h}},
                    {"m": "x", "a": "t", "t": 1,
                     "f": {"a\n.txt": h}}):
            sid = pawsnap.sha256_hex(pawsnap.canonical(bad))
            pawsnap.write_json(
                self.root / ".pawsnap/snapshots" / f"{sid}.json", bad)
            with self.assertRaises(PawError, msg=repr(bad)):
                self.repo.load_snapshot(sid)
            probs = pawsnap.op_verify(self.repo)
            self.assertIn(f"!snap:{sid[:8]}", probs, repr(bad))
            self.assertFalse(any("\x1b" in x or "\r" in x
                                 for x in probs), repr(probs))
            (self.root / ".pawsnap/snapshots" / f"{sid}.json").unlink()
        # multiline message body (migrated git history) still passes
        doc = {"m": "subject\n\nbody\ttext", "a": "t", "t": 1,
               "f": snap["files"]}
        sid = pawsnap.sha256_hex(pawsnap.canonical(doc))
        pawsnap.write_json(
            self.root / ".pawsnap/snapshots" / f"{sid}.json", doc)
        self.assertEqual(self.repo.load_snapshot(sid)["message"],
                         "subject\n\nbody\ttext")
        self.assertEqual(pawsnap.op_verify(self.repo), [])
        (self.root / ".pawsnap/snapshots" / f"{sid}.json").unlink()
        # commit never mints one; tip does not move
        self.write("a.txt", "y\n")
        pawsnap.op_add(self.repo, ["."])
        for msg, author in (("bad\x1b[2J", "t"), ("ok", "t\nforged")):
            with self.assertRaises(PawError):
                pawsnap.op_commit(self.repo, msg, author)
        self.assertEqual(self.repo.head_snapshot_id(), snap["id"])
        # crafted basket path with ESC: verify reports it escaped,
        # commit refuses, neither emits the raw byte
        self.repo.set_basket({"a\x1b.txt": h})
        probs = pawsnap.op_verify(self.repo)
        self.assertTrue(any(x.startswith("!basket-path:")
                            for x in probs), repr(probs))
        self.assertFalse(any("\x1b" in x for x in probs), repr(probs))
        with self.assertRaises(PawError) as ctx:
            pawsnap.op_commit(self.repo, "x", "t")
        self.assertNotIn("\x1b", str(ctx.exception))
        self.repo.set_basket(dict(snap["files"]))
        # a worktree name with ESC/newline refuses status and add
        # instead of forging protocol lines; explicit add too
        for name in ("evil\x1b.txt", "evil\n.txt"):
            (self.root / name).write_text("x\n")
            with self.assertRaises(PawError, msg=repr(name)):
                pawsnap.status(self.repo)
            with self.assertRaises(PawError, msg=repr(name)) as ctx:
                pawsnap.op_add(self.repo, [name])
            self.assertNotIn("\x1b", str(ctx.exception))
            (self.root / name).unlink()
        # den owner with ESC refuses on find and reports in verify
        marker = self.root / ".pawsnap/den.json"
        raw = marker.read_text()
        marker.write_text('{"f":2,"o":"cwel\\u001b"}')
        with self.assertRaises(PawError):
            Repo.find(self.root)
        self.assertIn("!den", pawsnap.op_verify(self.repo))
        marker.write_text(raw)
        self.assertEqual(pawsnap.op_verify(self.repo), [])

    def test_basket_form_and_branch_entry_integrity(self):
        import contextlib, io, shutil
        self.write("a.txt", "x\n")
        snap = self.commit_all("base")
        h = snap["files"]["a.txt"]
        # crafted basket form (ESC/traversal path, bad hash, tree
        # conflict) refuses on status/add/staged-diff/checkout, not
        # only commit: status must not echo the raw path, add must
        # not carry the entry into the rewritten basket, and
        # verify still reports each problem escaped
        for bad, tag in (({"a\x1b.txt": h}, "!basket-path:"),
                         ({"../evil.txt": h}, "!basket-path:"),
                         ({"a.txt": "../../etc/passwd"}, "!basket-hash:"),
                         ({"a.txt": 7}, "!basket-hash:"),
                         ({"a": h, "a/b": h}, "!basket-tree:")):
            self.repo.set_basket(bad)
            raw = (self.root / ".pawsnap/basket.json").read_text()
            for op in (lambda: pawsnap.status(self.repo),
                       lambda: pawsnap.op_add(self.repo, ["."]),
                       lambda: pawsnap.op_add(self.repo, ["a.txt"]),
                       lambda: pawsnap.op_checkout(
                           self.repo, "main", force=True)):
                with self.assertRaises(PawError, msg=repr(bad)) as ctx:
                    op()
                self.assertNotIn("\x1b", str(ctx.exception))
            self.assertEqual(pawsnap.main(["diff", "-s"]), 1, repr(bad))
            self.assertEqual(
                (self.root / ".pawsnap/basket.json").read_text(), raw)
            probs = pawsnap.op_verify(self.repo)
            self.assertTrue(any(x.startswith(tag) for x in probs),
                            repr(probs))
            self.assertFalse(any("\x1b" in x for x in probs),
                             repr(probs))
        # form only: a ghost staged blob still lists in status and
        # re-add repairs the basket, commit/verify refuse it
        self.repo.set_basket({"a.txt": "1" * 64})
        self.assertEqual(pawsnap.status(self.repo)["staged"], ["a.txt"])
        self.assertIn("!basket-blob:a.txt", pawsnap.op_verify(self.repo))
        with self.assertRaises(PawError):
            pawsnap.op_commit(self.repo, "ghost", "tester")
        pawsnap.op_add(self.repo, ["."])
        self.assertEqual(self.repo.basket(), snap["files"])
        # crafted branch entries never list or echo: ESC/newline
        # names, a directory and a link squatting on branch names;
        # verify reports them, branch create refuses the squatters
        den = self.root / ".pawsnap"
        (den / "branches/evil\x1b").write_text(snap["id"] + "\n")
        (den / "branches/evil\nname").write_text(snap["id"] + "\n")
        (den / "branches/squat").mkdir()
        (den / "branches/link").symlink_to(den / "branches/main")
        self.assertEqual(self.repo.branches(), ["main"])
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(pawsnap.main(["branch"]), 0)
        self.assertEqual(buf.getvalue(), "*main\n")
        probs = pawsnap.op_verify(self.repo)
        self.assertIn("!symlink:link", probs)
        self.assertTrue(any(x.startswith("!branch:") for x in probs),
                        repr(probs))
        self.assertFalse(any("\x1b" in x or "\n" in x for x in probs),
                         repr(probs))
        self.assertEqual(pawsnap.main(["branch", "squat"]), 1)
        self.assertEqual(pawsnap.main(["branch", "link"]), 1)
        (den / "branches/evil\x1b").unlink()
        (den / "branches/evil\nname").unlink()
        shutil.rmtree(den / "branches/squat")
        (den / "branches/link").unlink()
        self.assertEqual(pawsnap.op_verify(self.repo), [])

    def test_crafted_snapshot_filename_never_echoes_raw(self):
        # snapshot filenames are crafted input: ESC/newline stems
        # forged protocol lines and a non-UTF8 stem (surrogateescape)
        # could crash the verify print, all echoed raw from load
        # and verify errors while every other name went via disp()
        self.write("a.txt", "x\n"); snap = self.commit_all("one")
        den = self.root / ".pawsnap/snapshots"
        (den / "abc\x1b[31mevil.json").write_text("{}")
        (den / "evil\nname.json").write_text("{}")
        (den / "def\x1b[31mlink.json").symlink_to(
            den / f"{snap['id']}.json")
        fd = os.open(os.fsencode(den) + b"/\xffbad.json",
                     os.O_CREAT | os.O_WRONLY)
        os.close(fd)
        for prefix in ("abc", "def"):
            with self.assertRaises(PawError) as cm:
                self.repo.load_snapshot(prefix)
            self.assertNotIn("\x1b", str(cm.exception))
            self.assertIn("\\x1b", str(cm.exception))
        probs = pawsnap.op_verify(self.repo)
        self.assertEqual(len(probs), 4, repr(probs))
        self.assertFalse(any("\x1b" in x or "\n" in x
                             or any(0xD800 <= ord(c) <= 0xDFFF
                                    for c in x) for x in probs),
                         repr(probs))
        # real snapshot still loads and, once crafted entries are
        # gone, the den verifies clean again
        self.assertEqual(self.repo.load_snapshot(snap["id"])["message"],
                         "one")
        for name in ("abc\x1b[31mevil.json", "evil\nname.json",
                     "def\x1b[31mlink.json"):
            (den / name).unlink()
        os.unlink(os.fsencode(den) + b"/\xffbad.json")
        self.assertEqual(pawsnap.op_verify(self.repo), [])

    def test_crafted_tmp_squatter_never_blocks_or_crashes(self):
        # atomic-write temps are crafted input: a FIFO squatting on
        # basket.json.tmp verified clean, then add blocked forever
        # writing to it; a directory crashed with IsADirectoryError
        if not hasattr(os, "mkfifo"):
            self.skipTest("no mkfifo")
        self.write("a.txt", "x\n"); snap = self.commit_all("one")
        den = self.root / ".pawsnap"
        tmp = den / "basket.json.tmp"
        os.mkfifo(tmp)
        self.assertIn("!tmp:basket.json.tmp", pawsnap.op_verify(self.repo))
        self.write("a.txt", "y\n")
        with self.assertRaises(PawError):
            pawsnap.op_add(self.repo, ["."])
        with self.assertRaises(PawError):
            pawsnap.op_checkout(self.repo, "main", force=True)
        self.assertEqual(self.repo.basket(), snap["files"])  # untouched
        tmp.unlink(); tmp.mkdir()
        self.assertIn("!tmp:basket.json.tmp", pawsnap.op_verify(self.repo))
        with self.assertRaises(PawError):
            pawsnap.op_add(self.repo, ["."])
        tmp.rmdir(); tmp.symlink_to(den / "basket.json")
        self.assertIn("!tmp:basket.json.tmp", pawsnap.op_verify(self.repo))
        with self.assertRaises(PawError):
            pawsnap.op_add(self.repo, ["."])
        tmp.unlink()
        # blob temp squatter: storing new content refuses, reports
        h = pawsnap.sha256_hex(b"y\n")
        os.mkfifo(den / "blobs" / f"{h}.tmp")
        self.assertIn(f"!tmp:{h}.tmp", pawsnap.op_verify(self.repo))
        with self.assertRaises(PawError):
            pawsnap.op_add(self.repo, ["."])
        (den / "blobs" / f"{h}.tmp").unlink()
        # ESC/non-UTF8 temp names report escaped, never raw
        os.mkfifo(den / "blobs" / "evil\x1b[31m.tmp")
        fd = os.open(os.fsencode(den / "blobs") + b"/\xffbad.tmp",
                     os.O_CREAT | os.O_WRONLY)
        os.close(fd)  # regular stray temp: no hazard, not reported
        os.mkfifo(den / "snapshots" / "snap.json.tmp")
        probs = pawsnap.op_verify(self.repo)
        self.assertIn("!tmp:snap.json.tmp", probs)
        self.assertTrue(any(x.startswith("!tmp:") and "\\x1b" in x
                            for x in probs), repr(probs))
        self.assertFalse(any("\x1b" in x or "\n" in x
                             or any(0xD800 <= ord(c) <= 0xDFFF
                                    for c in x) for x in probs),
                         repr(probs))
        (den / "blobs" / "evil\x1b[31m.tmp").unlink()
        os.unlink(os.fsencode(den / "blobs") + b"/\xffbad.tmp")
        (den / "snapshots" / "snap.json.tmp").unlink()
        # directory squatting on a write destination refuses, and a
        # FIFO HEAD refuses set_head instead of blocking on it
        dest = den / "snapshots" / "dest.json"; dest.mkdir()
        with self.assertRaises(PawError):
            pawsnap.write_json(dest, {})
        dest.rmdir()
        (den / "HEAD").unlink(); os.mkfifo(den / "HEAD")
        with self.assertRaises(PawError):
            self.repo.set_head("main")
        (den / "HEAD").unlink(); (den / "HEAD").write_text("main\n")
        # half-made den: init preflight refuses before writing, so
        # removing the squatter lets a retry actually init
        fresh = self.root / "fresh"
        (fresh / ".pawsnap").mkdir(parents=True)
        os.mkfifo(fresh / ".pawsnap" / "basket.json.tmp")
        with self.assertRaises(PawError):
            Repo.init(fresh)
        self.assertFalse((fresh / ".pawsnap" / "den.json").exists())
        (fresh / ".pawsnap" / "basket.json.tmp").unlink()
        Repo.init(fresh)
        # squatters gone: add/commit/verify all work again
        pawsnap.op_add(self.repo, ["."])
        pawsnap.op_commit(self.repo, "two", "tester")
        self.assertEqual(pawsnap.op_verify(self.repo), [])

    def test_init_den_structure_squatter_refuses_not_crashes(self):
        # file/FIFO squatting on the init target, the den itself or
        # a den subdir crashed init with FileExists/NotADirectory
        # instead of refusing; preflight must refuse before writing
        # a partial den, so removing the squatter lets retry init
        cases = []
        target_file = self.root / "afile"; target_file.write_text("x")
        cases.append(target_file)
        cases.append(target_file / "sub")  # under a file
        den_file = self.root / "denfile"; den_file.mkdir()
        (den_file / ".pawsnap").write_text("x"); cases.append(den_file)
        for sub in ("branches", "snapshots", "blobs"):
            d = self.root / f"sub-{sub}"
            (d / ".pawsnap").mkdir(parents=True)
            (d / ".pawsnap" / sub).write_text("x"); cases.append(d)
        if hasattr(os, "mkfifo"):
            d = self.root / "sub-fifo"
            (d / ".pawsnap").mkdir(parents=True)
            os.mkfifo(d / ".pawsnap" / "blobs"); cases.append(d)
            d = self.root / "den-fifo"; d.mkdir()
            os.mkfifo(d / ".pawsnap"); cases.append(d)
        for case in cases:
            with self.assertRaises(PawError, msg=str(case)):
                Repo.init(case)
            self.assertFalse((case / ".pawsnap" / "den.json").exists(),
                             str(case))
        # squatter removed: retry inits and verifies clean
        (self.root / "sub-blobs" / ".pawsnap" / "blobs").unlink()
        repo = Repo.init(self.root / "sub-blobs")
        self.assertEqual(pawsnap.op_verify(repo), [])
        # existing den with branches replaced by a file reports the
        # den-dir problem once, not twice
        self.write("a.txt", "x\n"); self.commit_all("one")
        import shutil
        shutil.rmtree(self.root / ".pawsnap" / "branches")
        (self.root / ".pawsnap" / "branches").write_text("x")
        probs = pawsnap.op_verify(self.repo)
        self.assertEqual(probs.count("!den-dir:branches"), 1, repr(probs))

    def test_branch_name_length_integrity(self):
        # a branch name is one filename component: past 255 bytes
        # branch create crashed ENAMETOOLONG, a hash-correct
        # snapshot with b=<300 chars> loaded and verified clean,
        # and HEAD naming one was accepted as a branch
        self.write("a.txt", "x\n"); self.commit_all("one")
        for name in ("a" * 256, "a" * 300, "ż" * 128, "a\ud800"):
            self.assertFalse(pawsnap.safe_branch(name), repr(name[:8]))
            self.assertEqual(pawsnap.main(["branch", name]), 1)
            with self.assertRaises(PawError):
                self.repo.set_head(name)
        self.assertEqual(self.repo.branches(), ["main"])
        # exactly at the cap still works, ASCII and unicode bytes
        for name in ("a" * 255, "ż" * 127):
            self.assertTrue(pawsnap.safe_branch(name))
            self.assertEqual(pawsnap.main(["branch", name]), 0)
        self.assertEqual(pawsnap.op_verify(self.repo), [])
        # crafted snapshot branch field past the cap refuses on
        # load and reports in verify; at the cap it still loads
        for name, ok in (("b" * 255, True), ("b" * 256, False)):
            doc = {"m": "x", "a": "t", "t": 1, "f": {}, "b": name}
            sid = pawsnap.sha256_hex(pawsnap.canonical(doc))
            (self.root / ".pawsnap/snapshots" / f"{sid}.json").write_text(
                pawsnap.canonical(doc).decode())
            if ok:
                self.assertEqual(
                    self.repo.load_snapshot(sid)["branch"], name)
                self.assertEqual(pawsnap.op_verify(self.repo), [])
            else:
                with self.assertRaises(PawError):
                    self.repo.load_snapshot(sid)
                self.assertIn(f"!snap:{sid[:8]}",
                              pawsnap.op_verify(self.repo))
            (self.root / ".pawsnap/snapshots" / f"{sid}.json").unlink()
        # HEAD naming an over-cap branch refuses, never a branch
        (self.root / ".pawsnap/HEAD").write_text("a" * 300 + "\n")
        with self.assertRaises(PawError):
            self.repo.current_branch()
        self.assertTrue(any(p.startswith("!branch:")
                            for p in pawsnap.op_verify(self.repo)))
        (self.root / ".pawsnap/HEAD").write_text("main\n")
        self.assertEqual(pawsnap.op_verify(self.repo), [])

    def test_orphan_blob_store_integrity(self):
        # only referenced blobs were checked: an unreferenced
        # corrupt blob, malformed/ESC/non-UTF8 entry name or
        # FIFO/directory/link named like a hash verified clean,
        # though no op can create one. A valid orphan is normal
        # (add, then stage the deletion) and stays clean.
        self.write("a.txt", "x\n"); snap = self.commit_all("one")
        self.write("orphan.txt", "y\n")
        pawsnap.op_add(self.repo, ["orphan.txt"])
        (self.root / "orphan.txt").unlink()
        pawsnap.op_add(self.repo, ["."])
        blobs = self.root / ".pawsnap" / "blobs"
        (blobs / "stray.tmp").write_text("leftover")
        self.assertEqual(pawsnap.op_verify(self.repo), [])
        (blobs / ("0" * 64)).write_text("not zeros")
        (blobs / "evil\x1b[31m").write_text("x")
        fd = os.open(os.fsencode(blobs) + b"/\xffbad",
                     os.O_CREAT | os.O_WRONLY)
        os.close(fd)
        if hasattr(os, "mkfifo"):
            os.mkfifo(blobs / ("1" * 64))
        (blobs / ("2" * 64)).mkdir()
        (blobs / ("3" * 64)).symlink_to(
            blobs / snap["files"]["a.txt"])
        probs = pawsnap.op_verify(self.repo)
        for want in ("!blob:00000000", "!blob:22222222",
                     "!blob:33333333"):
            self.assertIn(want, probs)
        if hasattr(os, "mkfifo"):
            self.assertIn("!blob:11111111", probs)
        self.assertTrue(any(x.startswith("!blob:") and "\\x1b" in x
                            for x in probs), repr(probs))
        self.assertFalse(any("\x1b" in x or "\n" in x
                             or any(0xD800 <= ord(c) <= 0xDFFF
                                    for c in x) for x in probs),
                         repr(probs))
        for name in ("0" * 64, "evil\x1b[31m", "2" * 64, "3" * 64):
            p = blobs / name
            p.rmdir() if p.is_dir() and not p.is_symlink() \
                else p.unlink()
        os.unlink(os.fsencode(blobs) + b"/\xffbad")
        if hasattr(os, "mkfifo"):
            (blobs / ("1" * 64)).unlink()
        self.assertEqual(pawsnap.op_verify(self.repo), [])
        # referenced corrupt blob reports per path once from the
        # manifest checks, never again from the store scan
        h = snap["files"]["a.txt"]
        (blobs / h).write_text("corrupt")
        probs = pawsnap.op_verify(self.repo)
        self.assertIn(f"!blob:{h[:8]}:a.txt", probs)
        self.assertNotIn(f"!blob:{h[:8]}", probs)

    def test_snapshot_store_inventory_integrity(self):
        # only *.json entries were checked: a stray file, FIFO,
        # directory, link or ESC/non-UTF8 name in snapshots/
        # verified clean, though no op can create one. A regular
        # stray .tmp stays clean, like in the blob store.
        self.write("a.txt", "x\n"); self.commit_all("one")
        snaps = self.root / ".pawsnap" / "snapshots"
        (snaps / "stray.tmp").write_text("leftover")
        self.assertEqual(pawsnap.op_verify(self.repo), [])
        (snaps / "evil.txt").write_text("x")
        (snaps / "evil\x1b[31m").write_text("x")
        fd = os.open(os.fsencode(snaps) + b"/\xffbad",
                     os.O_CREAT | os.O_WRONLY)
        os.close(fd)
        if hasattr(os, "mkfifo"):
            os.mkfifo(snaps / ("1" * 64))
        (snaps / ("2" * 64)).mkdir()
        (snaps / ("3" * 64)).symlink_to(snaps / "evil.txt")
        probs = pawsnap.op_verify(self.repo)
        for want in ("!snap:evil.txt", "!snap:11111111",
                     "!snap:22222222", "!snap:33333333"):
            if want == "!snap:11111111" and not hasattr(os, "mkfifo"):
                continue
            self.assertIn(want, probs)
        self.assertTrue(any(x.startswith("!snap:") and "\\x1b" in x
                            for x in probs), repr(probs))
        self.assertFalse(any("\x1b" in x or "\n" in x
                             or any(0xD800 <= ord(c) <= 0xDFFF
                                    for c in x) for x in probs),
                         repr(probs))
        for name in ("evil.txt", "evil\x1b[31m", "2" * 64, "3" * 64):
            p = snaps / name
            p.rmdir() if p.is_dir() and not p.is_symlink() \
                else p.unlink()
        os.unlink(os.fsencode(snaps) + b"/\xffbad")
        if hasattr(os, "mkfifo"):
            (snaps / ("1" * 64)).unlink()
        self.assertEqual(pawsnap.op_verify(self.repo), [])

    def test_den_root_inventory_integrity(self):
        # only the known den entries were checked: a stray file,
        # FIFO, directory, link or ESC/non-UTF8 name beside
        # den.json/HEAD/basket.json verified clean, though no op
        # can create one. A regular stray .tmp stays clean, like
        # in the snapshot and blob stores.
        self.write("a.txt", "x\n"); self.commit_all("one")
        den = self.root / ".pawsnap"
        (den / "stray.tmp").write_text("leftover")
        self.assertEqual(pawsnap.op_verify(self.repo), [])
        (den / "evil.txt").write_text("x")
        (den / "evil\x1b[31m").write_text("x")
        fd = os.open(os.fsencode(den) + b"/\xffbad",
                     os.O_CREAT | os.O_WRONLY)
        os.close(fd)
        if hasattr(os, "mkfifo"):
            os.mkfifo(den / "pipe")
        (den / "subdir").mkdir()
        (den / "link").symlink_to(self.root / "a.txt")
        probs = pawsnap.op_verify(self.repo)
        for want in ("!den:evil.txt", "!den:subdir", "!den:link"):
            self.assertIn(want, probs)
        if hasattr(os, "mkfifo"):
            self.assertIn("!den:pipe", probs)
        self.assertTrue(any(x.startswith("!den:") and "\\x1b" in x
                            for x in probs), repr(probs))
        self.assertFalse(any("\x1b" in x or "\n" in x
                             or any(0xD800 <= ord(c) <= 0xDFFF
                                    for c in x) for x in probs),
                         repr(probs))
        for name in ("evil.txt", "evil\x1b[31m", "subdir", "link"):
            p = den / name
            p.rmdir() if p.is_dir() and not p.is_symlink() \
                else p.unlink()
        os.unlink(os.fsencode(den) + b"/\xffbad")
        if hasattr(os, "mkfifo"):
            (den / "pipe").unlink()
        self.assertEqual(pawsnap.op_verify(self.repo), [])

    def test_oversize_den_metadata_never_ooms(self):
        # den metadata was read whole: a sparse multi-GB HEAD,
        # branch tip, den.json, basket, snapshot or .pawignore
        # OOMed (or burned minutes) verify/status/load instead of
        # refusing like every other crafted den entry. Sparse
        # truncates past each cap must refuse/report at once,
        # while padded-to-the-cap legit files still work.
        self.write("a.txt", "x\n"); snap = self.commit_all("one")
        den = self.root / ".pawsnap"

        def sparse(p, size):
            with open(p, "wb") as f:
                f.truncate(size)

        head = den / "HEAD"
        head.write_text("main" + " " * (pawsnap.MAX_TEXT_BYTES - 4))
        self.assertEqual(self.repo.current_branch(), "main")
        sparse(head, pawsnap.MAX_TEXT_BYTES + 1)
        with self.assertRaises(PawError):
            pawsnap.status(self.repo)
        self.assertIn("!text:HEAD", pawsnap.op_verify(self.repo))
        head.write_text("main\n")
        tip = den / "branches/main"; raw_tip = tip.read_text()
        tip.write_text(raw_tip.strip()
                       + " " * (pawsnap.MAX_TEXT_BYTES - 64))
        self.assertEqual(self.repo.branch_tip("main"), snap["id"])
        sparse(tip, pawsnap.MAX_TEXT_BYTES + 1)
        with self.assertRaises(PawError):
            self.repo.branch_tip("main")
        self.assertIn("!snap:main", pawsnap.op_verify(self.repo))
        tip.write_text(raw_tip)
        for name, want in (("den.json", "!json:den.json"),
                           ("basket.json", "!basket")):
            p = den / name; raw = p.read_bytes()
            sparse(p, pawsnap.MAX_JSON_BYTES + 1)
            with self.assertRaises(PawError):
                Repo.find(self.root) if name == "den.json" \
                    else self.repo.basket()
            self.assertIn(want, pawsnap.op_verify(self.repo))
            p.write_bytes(raw)
        doc = den / "snapshots" / f"{snap['id']}.json"
        raw = doc.read_bytes()
        sparse(doc, pawsnap.MAX_JSON_BYTES + 1)
        with self.assertRaises(PawError):
            self.repo.load_snapshot(snap["id"])
        self.assertIn(f"!json:{snap['id'][:8]}",
                      pawsnap.op_verify(self.repo))
        doc.write_bytes(raw)
        ignore = self.root / ".pawignore"
        sparse(ignore, pawsnap.MAX_IGNORE_BYTES + 1)
        with self.assertRaises(PawError):
            pawsnap.status(self.repo)
        self.assertIn("!ignore", pawsnap.op_verify(self.repo))
        ignore.unlink()
        self.assertEqual(pawsnap.op_verify(self.repo), [])
        self.assertEqual(self.repo.load_snapshot(snap["id"])["message"],
                         "one")

    def test_markerless_den_never_falls_through_to_ancestor(self):
        # a .pawsnap entry with no den.json behind it (empty or
        # half-made den dir, file/FIFO squatter, dangling or empty
        # link target) stopped nothing: find climbed past it and
        # status/add inside silently used the parent repo. Any den
        # entry must refuse in place, never stage into the ancestor.
        self.write("a.txt", "parent\n")
        self.commit_all("parent")
        basket_before = (self.root / ".pawsnap/basket.json").read_text()
        for kind in ("empty", "half", "file", "fifo", "link", "dangling"):
            inner = self.root / kind
            inner.mkdir()
            (inner / "b.txt").write_text("inner\n")
            if kind == "empty":
                (inner / ".pawsnap").mkdir()
            elif kind == "half":
                (inner / ".pawsnap/branches").mkdir(parents=True)
                (inner / ".pawsnap/HEAD").write_text("main\n")
            elif kind == "file":
                (inner / ".pawsnap").write_text("squat\n")
            elif kind == "fifo":
                if not hasattr(os, "mkfifo"):
                    continue
                os.mkfifo(inner / ".pawsnap")
            elif kind == "link":
                elsewhere = self.root / "elsewhere"
                elsewhere.mkdir(exist_ok=True)
                (inner / ".pawsnap").symlink_to(elsewhere)
            else:
                (inner / ".pawsnap").symlink_to(inner / "gone")
            with self.assertRaises(PawError, msg=kind):
                Repo.find(inner)
            os.chdir(inner)
            try:
                self.assertEqual(pawsnap.main(["status"]), 1, kind)
                self.assertEqual(pawsnap.main(["add", "."]), 1, kind)
            finally:
                os.chdir(self.root)
            # the parent basket never absorbed the inner worktree
            self.assertEqual(
                (self.root / ".pawsnap/basket.json").read_text(),
                basket_before, kind)
        self.assertEqual(pawsnap.status(self.repo),
                         {"staged": [], "unstaged": [],
                          "untracked": ["dangling/b.txt", "empty/b.txt",
                                        "fifo/b.txt", "file/b.txt",
                                        "half/b.txt", "link/b.txt"]}
                         if hasattr(os, "mkfifo") else
                         pawsnap.status(self.repo))
        # a plain subdir still finds the parent, and init completes
        # an empty den dir in place instead of the parent winning
        plain = self.root / "plain"
        plain.mkdir()
        self.assertEqual(Repo.find(plain).root, self.root.resolve())
        inner_repo = Repo.init(self.root / "empty")
        self.assertEqual(Repo.find(self.root / "empty").root,
                         inner_repo.root)
        self.assertEqual(pawsnap.op_verify(inner_repo), [])

    def test_missing_den_subdir_refuses_not_crashes_or_heals(self):
        # a deleted branches/snapshots/blobs is crafted den state
        # like a missing basket, but add crashed FileNotFound on
        # the blob temp, commit silently recreated an empty
        # snapshots/ under an empty tip (write_json mkdir) and a
        # deletion-only commit succeeded with no blob store.
        # Verify already reported !den-dir; writes must refuse in
        # preflight, never crash, heal or half-commit.
        self.write("a.txt", "x\n"); self.commit_all("one")
        self.write("a.txt", "y\n")
        pawsnap.op_add(self.repo, ["."])
        den = self.root / ".pawsnap"
        snaps_before = sorted(p.name for p in
                              (den / "snapshots").iterdir())
        for sub in ("branches", "snapshots", "blobs"):
            (den / sub).rename(den / (sub + ".bak"))
            probs = pawsnap.op_verify(self.repo)
            self.assertEqual(probs.count(f"!den-dir:{sub}"), 1,
                             (sub, repr(probs)))
            with self.assertRaises(PawError, msg=sub) as cm:
                pawsnap.op_commit(self.repo, "two", "tester")
            self.assertEqual(str(cm.exception), f"!den-dir:{sub}")
            with self.assertRaises(PawError, msg=sub):
                pawsnap.op_checkout(self.repo, "main", force=True)
            self.assertEqual((self.root / "a.txt").read_text(),
                             "y\n", sub)
            if sub == "blobs":
                with self.assertRaises(PawError) as cm:
                    pawsnap.op_add(self.repo, ["."])
                self.assertEqual(str(cm.exception), "!den-dir:blobs")
                with self.assertRaises(PawError):
                    self.repo.store_blob(b"new\n")
            if sub == "branches":
                with self.assertRaises(PawError) as cm:
                    self.repo.set_branch_tip("main", "0" * 64)
                self.assertEqual(str(cm.exception),
                                 "!den-dir:branches")
            if sub == "snapshots":
                with self.assertRaises(PawError) as cm:
                    pawsnap.write_json(den / "snapshots" / "x.json",
                                       {})
                self.assertEqual(str(cm.exception),
                                 "!den-dir:snapshots")
                # refused, not silently recreated empty
                self.assertFalse((den / "snapshots").exists())
            (den / (sub + ".bak")).rename(den / sub)
            self.assertEqual(sorted(p.name for p in
                                    (den / "snapshots").iterdir()),
                             snaps_before, sub)
        self.assertEqual(pawsnap.op_verify(self.repo), [])
        # restored den commits normally, nothing was wedged
        snap = pawsnap.op_commit(self.repo, "two", "tester")
        self.assertEqual(self.repo.head_snapshot_id(), snap["id"])
        # empty-tip heal case: fresh den, snapshots/ deleted,
        # first commit must refuse and leave the store missing
        fresh = Repo.init(self.root / "fresh")
        (self.root / "fresh" / "b.txt").write_text("b\n")
        os.chdir(self.root / "fresh")
        try:
            pawsnap.op_add(fresh, ["."])
            (self.root / "fresh/.pawsnap/snapshots").rename(
                self.root / "fresh/.pawsnap/snapshots.bak")
            with self.assertRaises(PawError) as cm:
                pawsnap.op_commit(fresh, "first", "tester")
            self.assertEqual(str(cm.exception), "!den-dir:snapshots")
            self.assertFalse(
                (self.root / "fresh/.pawsnap/snapshots").exists())
            self.assertIsNone(fresh.head_snapshot_id())
        finally:
            os.chdir(self.root)

    def test_unsafe_worktree_name_refuses_in_scan(self):
        # a backslash name no manifest may hold listed as plain
        # untracked, then add-all failed on it after storing the
        # earlier blobs; the scan refuses it like a control name,
        # before anything is stored, and .pawignore skips it
        self.write("ok.txt", "ok\n")
        self.write("z\\bad.txt", "bs\n")
        with self.assertRaises(PawError) as cm:
            pawsnap.status(self.repo)
        self.assertEqual(str(cm.exception), "!path:unsafe")
        with self.assertRaises(PawError):
            pawsnap.op_add(self.repo, ["."])
        self.assertEqual(list((self.root / ".pawsnap/blobs").iterdir()), [])
        self.assertEqual(self.repo.basket(), {})
        self.assertEqual(pawsnap.op_verify(self.repo), [])
        self.write(".pawignore", "*\\*\n")
        self.assertEqual(pawsnap.status(self.repo)["untracked"],
                         [".pawignore", "ok.txt"])
        snap = self.commit_all("ignored backslash name")
        self.assertEqual(sorted(snap["files"]), [".pawignore", "ok.txt"])
        (self.root / "z\\bad.txt").unlink()
        # a rel under the manifest cap that overflows PATH_MAX once
        # this root is prefixed crashed status hashing with
        # ENAMETOOLONG; the scan refuses it the same way
        comp = "d" * 200
        dir_rel_len = 20 * len(comp) + 19
        name_len = 4096 - len(self.root.as_posix()) - dir_rel_len - 1
        self.assertTrue(1 <= name_len <= 255)
        for _ in range(20):
            os.mkdir(comp)
            os.chdir(comp)
        try:
            Path("f" * name_len).write_text("deep\n")
            os.chdir(self.root)
            with self.assertRaises(PawError) as cm:
                pawsnap.status(self.repo)
            self.assertEqual(str(cm.exception), "!path:unsafe")
        finally:
            os.chdir(self.root)
            for _ in range(20):
                os.chdir(comp)
            Path("f" * name_len).unlink()
            for _ in range(20):
                os.chdir("..")
                os.rmdir(comp)
        self.assertEqual(pawsnap.status(self.repo),
                         {"staged": [], "unstaged": [], "untracked": []})

    def test_nested_reserved_component_integrity(self):
        # the scan skips .pawsnap/.git/__pycache__ at any depth, so
        # no op can stage sub/.git/config; a crafted manifest with
        # one verified clean, checkout wrote it (nested .pawsnap
        # even blocks find below it) and status showed it unstaged
        # forever. Refuse on load/basket/checkout, report in verify;
        # near-miss names still stage and commit normally.
        self.write("a.txt", "x\n")
        snap = self.commit_all("one")
        h = snap["files"]["a.txt"]
        for evil in ("sub/.git/config", "sub/.pawsnap/HEAD",
                     "sub/__pycache__/x.pyc", "sub/.git"):
            doc = {"m": "e", "a": "t", "t": 1, "f": {evil: h}}
            sid = pawsnap.sha256_hex(pawsnap.canonical(doc))
            pawsnap.write_json(
                self.root / ".pawsnap/snapshots" / f"{sid}.json", doc)
            with self.assertRaises(PawError, msg=evil):
                self.repo.load_snapshot(sid)
            with self.assertRaises(PawError, msg=evil):
                pawsnap.op_checkout(self.repo, sid, force=True)
            self.assertIn(f"!path:{evil}", pawsnap.op_verify(self.repo))
            self.assertFalse((self.root / evil).exists(), evil)
            (self.root / ".pawsnap/snapshots" / f"{sid}.json").unlink()
        pawsnap.write_json(self.root / ".pawsnap/basket.json",
                           {"sub/.git/config": h})
        with self.assertRaises(PawError) as cm:
            self.repo.basket()
        self.assertEqual(str(cm.exception),
                         "!basket-path:sub/.git/config")
        self.assertIn("!basket-path:sub/.git/config",
                      pawsnap.op_verify(self.repo))
        pawsnap.write_json(self.root / ".pawsnap/basket.json",
                           dict(snap["files"]))
        self.write("sub/.gitx/config", "ok\n")
        self.write("sub/x.git", "ok\n")
        self.write("sub/__pycache__2/x.pyc", "ok\n")
        snap2 = self.commit_all("near misses")
        self.assertEqual(sorted(snap2["files"]),
                         ["a.txt", "sub/.gitx/config",
                          "sub/__pycache__2/x.pyc", "sub/x.git"])
        self.assertEqual(pawsnap.op_verify(self.repo), [])

    def test_cli_end_to_end(self):
        self.write("a.txt", "cli\n")
        self.assertEqual(pawsnap.main(["add", "."]), 0)
        self.assertEqual(pawsnap.main(["commit", "-m", "via cli"]), 0)
        self.assertEqual(pawsnap.main(["log", "--oneline"]), 0)
        self.assertEqual(pawsnap.main(["status"]), 0)
        self.assertEqual(pawsnap.main(["branch", "side"]), 0)
        self.assertEqual(pawsnap.main(["branch"]), 0)
        self.assertEqual(pawsnap.main(["checkout", "side"]), 0)
        self.assertEqual(pawsnap.main(["diff"]), 0)
        self.assertEqual(pawsnap.main(["verify"]), 0)
        self.assertEqual(pawsnap.main(["show"]), 0)


if __name__ == "__main__":
    unittest.main()

class CipherTest(unittest.TestCase):
    setUp = PawSnapTest.setUp; tearDown = PawSnapTest.tearDown
    write = PawSnapTest.write; commit_all = PawSnapTest.commit_all
    def test_v2_doc_short_no_id(self):
        self.write("a.txt", "woof\n"); snap = self.commit_all("first")
        raw = (self.root / ".pawsnap/snapshots" / f"{snap['id']}.json").read_text()
        self.assertNotIn('"id"', raw); self.assertNotIn('"files"', raw)
        self.assertIn('"f":', raw); self.assertLess(len(raw), 190)
        self.assertEqual(self.repo.load_snapshot(snap["id"])["message"], "first")

    def test_aliases_terse(self):
        import contextlib, io
        def run(*a):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf): rc = pawsnap.main(list(a))
            return rc, buf.getvalue()
        self.write("a.txt", "x\n")
        self.assertEqual(run("a", "."), (0, "+a.txt\n"))
        rc, out = run("c", "msg", "here"); self.assertEqual((rc, len(out.strip())), (0, 8))
        self.assertEqual(run("s"), (0, ".\n")); self.assertEqual(run("v"), (0, "ok\n"))
        self.assertEqual(run("?")[1].count("\n"), 1)
        self.assertTrue(run("l")[1].endswith("msg here\n"))

    def test_v1_doc_still_verifies(self):
        self.write("a.txt", "x\n"); snap = self.commit_all("v2")
        doc = {"parents": [], "branch": "main", "message": "v1", "author": "t",
               "time": "2026-01-01T00:00:00Z", "files": snap["files"]}
        sid = pawsnap.sha256_hex(pawsnap.canonical(doc)); doc["id"] = sid
        pawsnap.write_json(self.root / ".pawsnap/snapshots" / f"{sid}.json", doc)
        self.assertEqual(pawsnap.op_verify(self.repo), [])
        self.assertEqual(self.repo.load_snapshot(sid)["message"], "v1")

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import freshness
import migrate


class FreshnessTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.src = self.tmp / "src"
        self.src.mkdir()
        self.git = ["git", "-C", str(self.src)]
        subprocess.run(self.git + ["init", "-q", "-b", "main"], check=True)
        subprocess.run(self.git + ["config", "user.name", "testpuppy"],
                       check=True)
        subprocess.run(self.git + ["config", "user.email",
                                   "secret@example.invalid"], check=True)
        self.commit("first")
        migrate.migrate(self.src, self.tmp / "dens" / "src")

    def commit(self, msg):
        (self.src / "a.txt").write_text(msg + "\n")
        subprocess.run(self.git + ["add", "."], check=True)
        subprocess.run(self.git + ["commit", "-qm", msg], check=True)

    def rows(self):
        return freshness.check_all(self.tmp / "dens", self.tmp)

    def test_fresh_after_migrate(self):
        (row,) = self.rows()
        self.assertEqual(row["state"], "fresh")
        self.assertEqual(row["behind"], 0)
        self.assertEqual(row["den_origin"], row["source_head"])

    def test_stale_counts_behind(self):
        self.commit("second")
        self.commit("third")
        (row,) = self.rows()
        self.assertEqual(row["state"], "stale")
        self.assertEqual(row["behind"], 2)
        self.assertEqual(row["snapshots"], 1)

    def test_missing_source_is_not_fresh(self):
        (row,) = freshness.check_all(self.tmp / "dens", self.tmp / "nope")
        self.assertEqual(row["state"], "source-missing")
        self.assertIsNone(row["behind"])


if __name__ == "__main__":
    unittest.main()

import sqlite3
import json
import tempfile
import unittest
import uuid
from pathlib import Path
from recovery import STATE, inventory, snapshot, recover


class Recovery(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.profile = self.base / "profile"
        self.backup = self.base / "backups" / uuid.uuid4().hex
        state = self.profile / STATE
        (state / "attachments").mkdir(parents=True)
        (state / "attachments/reference.png").write_bytes(b"sample")
        (state / "settings.json").write_text('{"defaultRuntimeMode":"approval-required"}')
        (self.profile / "browser").mkdir()
        (self.profile / "browser/draft").write_bytes(b"unsent")
        db = sqlite3.connect(state / "statev2.sqlite")
        db.executescript("CREATE TABLE effect_sql_migrations(migration_id INTEGER);"
                         "INSERT INTO effect_sql_migrations VALUES(178);"
                         "CREATE TABLE orchestration_v2_projection_runs(status TEXT);"
                         "CREATE VIRTUAL TABLE notes USING fts5(text);"
                         "CREATE TABLE orchestration_v2_projection_runtime_requests(status TEXT,payload_json TEXT);"
                         "INSERT INTO orchestration_v2_projection_runtime_requests VALUES('resolved','{\"deliveryStatus\":\"sending\"}');")
        db.close()

    def test_round_trip(self):
        expected = inventory(self.profile)
        snapshot(self.profile, self.backup, lambda: None)
        (self.profile / "browser/draft").write_text("later")
        restored = recover(self.base, self.backup.name, lambda: None)
        self.assertEqual(inventory(restored/"profile"), expected)
        self.assertEqual(json.loads((restored/"manifest.json").read_text())["unresolvedRequests"],1)
        self.assertEqual((self.profile/"browser/draft").read_text(),"later")

    def test_tamper(self):
        snapshot(self.profile, self.backup, lambda: None)
        (self.backup/"profile/browser/draft").unlink()
        with self.assertRaises(ValueError):
            recover(self.base, self.backup.name, lambda: None)

    def test_in_use(self):
        def busy():
            raise RuntimeError()
        with self.assertRaises(RuntimeError):
            snapshot(self.profile,self.backup,busy)
        self.assertFalse(self.backup.exists())

    def test_invalid(self):
        (self.profile/STATE/"statev2.sqlite").write_bytes(b"broken")
        with self.assertRaises(sqlite3.DatabaseError):
            snapshot(self.profile,self.backup,lambda: None)
        self.assertFalse(self.backup.exists())


    def test_guard_changes(self):
        for fail in [2,3]:
            calls=0
            def guard():
                nonlocal calls
                calls+=1
                if calls==fail: raise RuntimeError()
            with self.assertRaises(RuntimeError):
                snapshot(self.profile,self.backup,guard)
            self.assertFalse(list(self.backup.parent.iterdir()))

    def test_worktree_excluded(self):
        trees=self.profile/STATE.parent/"worktrees"
        trees.mkdir()
        (trees/"untracked").write_text("exclude")
        snapshot(self.profile,self.backup,lambda:None)
        self.assertFalse((self.backup/"profile"/STATE.parent/"worktrees").exists())

    def test_wal(self):
        db=sqlite3.connect(self.profile/STATE/"statev2.sqlite")
        try:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("INSERT INTO orchestration_v2_projection_runs VALUES ('queued')")
            db.commit()
            snapshot(self.profile,self.backup,lambda:None)
            restored=recover(self.base,self.backup.name,lambda:None)
            self.assertEqual(json.loads((restored/"manifest.json").read_text())["openRuns"],1)
        finally:
            db.close()


if __name__ == "__main__":
    unittest.main()

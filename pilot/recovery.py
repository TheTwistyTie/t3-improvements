"""Offline, same-machine backup and verified side-by-side recovery. Never replace live data."""
from contextlib import closing
from datetime import datetime, timezone
import stat
from pathlib import Path
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import uuid

BASE = Path(os.environ["LOCALAPPDATA"]) / "T3CodePilot"
STATE = Path("T3-Improvements/pilot-i/state/userdata")


def closed():
    task = subprocess.run(["tasklist.exe", "/FO", "CSV", "/NH", "/FI",
                           "IMAGENAME eq T3 Code Pilot.exe"], check=True, capture_output=True)
    if b't3 code pilot.exe' in task.stdout.lower():
        raise RuntimeError("Close T3 Code Pilot and its backend before recovery.")


EXCLUDED = STATE.parent / "worktrees"

def inventory(root):
    entries = {}
    def visit(folder):
        if folder.lstat().st_file_attributes & 1024:
            raise ValueError(f"Unexpected reparse point {folder}")
        for item in folder.iterdir():
            if item == root / EXCLUDED: continue
            if item.lstat().st_file_attributes & 1024:
                raise ValueError(f"Linked files are not supported: {item}")
            if item.is_dir():
                entries[item.relative_to(root).as_posix()+"/"] = None
                visit(item)
            else:
                with item.open("rb") as stream:
                    entries[item.relative_to(root).as_posix()] = hashlib.file_digest(stream, "sha256").hexdigest()
    visit(root)
    return entries


def verify_database(root):
    db = root / STATE / "statev2.sqlite"
    with closing(sqlite3.connect(db.as_uri() + "?mode=rw", uri=True)) as connection:
        if connection.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError("Database integrity check failed")
        if connection.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Foreign key violation")
        head=connection.execute("SELECT max(migration_id) FROM effect_sql_migrations").fetchone()[0]
        outstanding=connection.execute("""SELECT count(*) FROM orchestration_v2_projection_runtime_requests
          WHERE status='pending' OR (status='resolved' AND CASE WHEN json_valid(payload_json)
          THEN json_extract(payload_json,'$.deliveryStatus') IN ('pending','sending') ELSE 1 END)""").fetchone()[0]
        runs=connection.execute("""SELECT count(*) FROM orchestration_v2_projection_runs WHERE status NOT IN
           ('completed','cancelled','failed','interrupted','rolled_back')""").fetchone()[0]
        return head,outstanding,runs


def snapshot(source, output, guard=closed, manifest=None):
    guard()
    if output.exists():
        raise FileExistsError(output)
    before = inventory(source)
    if manifest is not None and (manifest["format"] != 1 or before != manifest["files"]):
        raise ValueError("This backup is incomplete or changed")
    work = output.with_name(".incomplete-" + uuid.uuid4().hex)
    work.mkdir(parents=True)
    try:
        candidate = work / "profile"
        def ignore(folder, names):
            return ["worktrees"] if Path(folder)==source/STATE.parent else []
        shutil.copytree(source, candidate, symlinks=True, ignore=ignore)
        if inventory(candidate) != before or inventory(source) != before:
            raise ValueError("Profile changed during copy")
        guard()
        # Run SQLite on a separate copy so recovery never mutates stored WAL sidecars.
        check = work / "probe" / STATE
        check.mkdir(parents=True)
        for leaf in ("statev2.sqlite", "statev2.sqlite-wal", "statev2.sqlite-shm", "statev2.sqlite-journal"):
            item = candidate / STATE / leaf
            if item.exists():
                shutil.copy2(item, check / leaf)
        head, outstanding, runs = verify_database(work / "probe")
        shutil.rmtree(work / "probe")
        if not head or (manifest is not None and manifest["migration"] != head):
            raise ValueError("Unexpected database version")
        (work / "manifest.json").write_text(json.dumps({"format": 1, "migration": head,
                                                       "files": before, "offlineOnly": True, "unresolvedRequests": outstanding, "openRuns": runs,
            "excluded":[EXCLUDED.as_posix()], "createdAt":datetime.now(timezone.utc).isoformat(),
            "restoredFrom": source.parent.name if manifest else None,
            "build":(candidate/"pilot-version.txt").read_text() if (candidate/"pilot-version.txt").exists() else "unknown"}, indent=2), "utf8")
        guard()
        work.rename(output)
    finally:
        if work.exists():
            def retry(func, name, info):
                os.chmod(name,stat.S_IWRITE)
                func(name)
            shutil.rmtree(work,onerror=retry)
    return output


def recover(base, key, guard=closed):
    key = uuid.UUID(key).hex
    backup = base / "backups" / key
    manifest = json.loads((backup / "manifest.json").read_text("utf8"))
    return snapshot(backup / "profile", base / "recovered" / uuid.uuid4().hex, guard, manifest)


if __name__ == "__main__":
    print("Offline profile only. Worktrees and external files are excluded. Protect account data and reconcile outstanding deliveries before reuse.")
    if sys.argv[1:] == ["backup"]:
        print(snapshot(BASE / "profile", BASE / "backups" / uuid.uuid4().hex))
    elif len(sys.argv) == 3 and sys.argv[1] == "restore":
        print(recover(BASE, sys.argv[2]))
    else:
        raise SystemExit("Use backup or restore <backup-id>. Restores stay offline.")

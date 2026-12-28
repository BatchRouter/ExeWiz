"""Check an interrupted native SQLite writer from a separate desktop process."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile
import time


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def verify_recovery(folder):
    """Check the captured evidence without loading or running downloaded programs."""
    result = json.loads((folder / "recovery.json").read_text())
    for name in ("dirty.db", "hot.journal", "recovered.db"):
        require(digest(folder / name) == result["sha256"][name], f"Wrong {name} bytes")
    journal = (folder / "hot.journal").read_bytes()
    require(journal[:8] == bytes.fromhex("d9d505f920a163d7") and len(journal) > 512,
            "Missing hot rollback journal")
    require((folder / "dirty.db").stat().st_size > (folder / "recovered.db").stat().st_size
            and result["writer_exit"] != 0 and result["lock"] == sqlite3.SQLITE_BUSY
            and result["schema"] == 2 and result["rows"] == [[1, 2, "0200FF07"]]
            and result["integrity"] == "ok" and result["retry"] == "0200FF08",
            "Wrong interrupted database result")
    # Replay recovery from private copies. Preserve the interrupted files for review.
    with tempfile.TemporaryDirectory(prefix="Replay Orbit ") as tmp:
        db = Path(tmp) / "media.db"
        shutil.copyfile(folder / "dirty.db", db)
        shutil.copyfile(folder / "hot.journal", Path(tmp) / "media.db-journal")
        with closing(sqlite3.connect(db, timeout=2)) as peer:
            peer.execute("PRAGMA trusted_schema=OFF")
            require(peer.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
                    and peer.execute("PRAGMA user_version").fetchall() == [(2,)]
                    and peer.execute("SELECT id,codec,hex(payload) FROM media").fetchall()
                    == [(1, 2, "0200FF07")], "Rollback replay produced the wrong row")
        require(digest(db) == result["sha256"]["recovered.db"], "Replayed database differs")
    return result


def observe(writer, folder):
    folder.mkdir()
    writer = writer.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="Orbit storage ") as tmp:
        base = Path(tmp) / "orbit-writer"
        db = base / "media.db"
        journal = base / "media.db-journal"
        with (folder / "writer.log").open("wb") as stream, subprocess.Popen(
                [writer, "--hold"], cwd=tmp, stdin=subprocess.PIPE, stdout=stream,
                stderr=subprocess.STDOUT) as child:
            try:
                end = time.monotonic() + 30
                while not (base / "ready").exists():
                    require(child.poll() is None, "Writer exited before the transaction was ready")
                    require(time.monotonic() < end, "Writer startup timed out")
                    time.sleep(.025)
                with closing(sqlite3.connect(db, timeout=0)) as peer:
                    try:
                        peer.execute("BEGIN IMMEDIATE")
                    except sqlite3.OperationalError as error:
                        lock = error.sqlite_errorcode
                        require(lock == sqlite3.SQLITE_BUSY, f"Unexpected lock error {lock}")
                    else:
                        raise ValueError("Second process acquired the writer lock")
                require(child.poll() is None, "Writer did not stay alive through the lock probe")
            finally:
                if child.poll() is None:
                    child.kill()
                child.wait(timeout=10)
        shutil.copyfile(journal, folder / "hot.journal")
        shutil.copyfile(db, folder / "dirty.db")
        with closing(sqlite3.connect(db, timeout=2)) as peer:
            rows = peer.execute("SELECT id,codec,hex(payload) FROM media").fetchall()
            version, = peer.execute("PRAGMA user_version").fetchone()
            integrity = peer.execute("PRAGMA integrity_check").fetchall()
            require(integrity == [("ok",)] and version == 2 and rows == [(1, 2, "0200FF07")]
                    and not journal.exists(), "Interrupted write was visible after recovery")
            shutil.copyfile(db, folder / "recovered.db")
            with peer:
                peer.execute("UPDATE media SET payload=x'0200ff08' WHERE id=1")
        with closing(sqlite3.connect(db)) as reopened:
            retry, = reopened.execute("SELECT hex(payload) FROM media WHERE id=1").fetchone()
        result = dict(writer_sha256=digest(writer), writer_exit=child.returncode,
                      peer_sqlite=sqlite3.sqlite_version, lock=lock, rows=rows, schema=version,
                      integrity=integrity[0][0], retry=retry,
                      sha256={k: digest(folder / k) for k in ("dirty.db", "hot.journal", "recovered.db")})
        (folder / "recovery.json").write_text(json.dumps(result, indent=2) + "\n")
        verify_recovery(folder)

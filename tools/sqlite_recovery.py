#!/usr/bin/env python3
"""DS9 SQLite Recovery Lab: offline integrity checks and verified backup copies."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import sys
import tempfile
import unittest
from contextlib import closing

MAX_BYTES = 8 * 1024**3

def ordinary(path):
    p=Path(path).absolute()
    info=p.lstat()
    if not stat.S_ISREG(info.st_mode) or getattr(info,"st_file_attributes",0)&0x400:
        raise ValueError("Select an ordinary SQLite file, not a link or special file.")
    if info.st_size<100 or info.st_size>MAX_BYTES:
        raise ValueError("File size is outside the supported SQLite range.")
    with p.open("rb") as f:
        if f.read(16)!=b"SQLite format 3\x00":
            raise ValueError("Not a SQLite 3 database.")
    return p.resolve(strict=True)

def idle(path):
    for suffix in ("-wal","-shm","-journal"):
        if os.path.lexists(str(path)+suffix):
            raise ValueError("Database sidecar exists. Stop the application and use its supported shutdown/checkpoint process; never delete sidecars manually.")

def fingerprint(path):
    s=path.stat()
    return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def connect_read(path):
    conn=sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1",uri=True,timeout=5)
    try:
        conn.execute("PRAGMA trusted_schema=OFF")
        conn.execute("PRAGMA query_only=ON")
        conn.execute("PRAGMA cell_size_check=ON")
        return conn
    except BaseException:
        conn.close()
        raise

def inspect_db(path):
    p=ordinary(path)
    idle(p)
    before=fingerprint(p)
    with closing(connect_read(p)) as db:
        checks=db.execute("PRAGMA integrity_check(100)").fetchall()
        # Return counts rather than private table names, row values or errors.
        integrity=checks==[("ok",)]
        violations=0
        if integrity:
            for _ in db.execute("PRAGMA foreign_key_check"):
                violations+=1
                if violations>=1000:
                    break
    idle(p)
    if before!=fingerprint(p):
        raise ValueError("Database changed during verification.")
    return {"status":"PASS" if integrity and not violations else "FAIL",
            "integrity_ok":integrity,"foreign_key_violations_at_least":violations,
            "size_bytes":before[2],
            "scope":"SQLite structural integrity and declared foreign keys; not application-level recovery"}

def file_sha(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):
            h.update(block)
    return h.hexdigest()

def snapshot(source,destination):
    p=ordinary(source)
    idle(p)
    before=fingerprint(p)
    target=Path(destination).absolute()
    parent=target.parent.resolve(strict=True)
    target=parent/target.name
    if os.path.lexists(target):
        raise FileExistsError("Destination already exists.")
    for suffix in ("-wal","-shm","-journal"):
        if os.path.lexists(str(target)+suffix):
            raise ValueError("Destination sidecar exists.")
    if inspect_db(p)["status"]!="PASS":
        raise ValueError("Reference database did not pass integrity checks.")
    # Create a private temporary directory in the destination filesystem.
    with tempfile.TemporaryDirectory(prefix=".ds9-recovery-",dir=parent) as tmp:
        staged=Path(tmp)/"copy.sqlite"
        with closing(connect_read(p)) as src, closing(sqlite3.connect(staged)) as dst:
            src.backup(dst,pages=256)
        if inspect_db(staged)["status"]!="PASS":
            raise ValueError("Staged backup failed verification.")
        idle(p)
        if fingerprint(p)!=before:
            raise ValueError("Reference changed during snapshot.")
        digest=file_sha(staged)
        # Publish the complete file in one no-overwrite operation. Fail closed
        # on filesystems without hard links instead of exposing partial data.
        staged.chmod(0o600)
        with staged.open("r+b") as out:
            os.fsync(out.fileno())
        idle(target)
        os.link(staged,target)
        result=inspect_db(target)
        if result["status"]!="PASS" or file_sha(target)!=digest:
            raise ValueError("Final copy failed verification; do not use it.")
        result["sha256"]=digest
        result["copy_created"]=True
        return result

class Checks(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        self.source=self.root/"source.sqlite"
        with closing(sqlite3.connect(self.source)) as db:
            db.executescript("CREATE TABLE parent(id INTEGER PRIMARY KEY); CREATE TABLE child(id INTEGER PRIMARY KEY,pid INTEGER REFERENCES parent(id)); INSERT INTO parent VALUES(1); INSERT INTO child VALUES(1,1);")
            db.commit()
    def tearDown(self):
        self.temp.cleanup()
    def test_integrity(self):
        self.assertEqual(inspect_db(self.source)["status"],"PASS")
    def test_snapshot(self):
        output=self.root/"backup.sqlite"
        original=file_sha(self.source)
        r=snapshot(self.source,output)
        self.assertEqual(r["status"],"PASS")
        self.assertEqual(file_sha(self.source),original)
        self.assertEqual(file_sha(output),r["sha256"])
        with closing(connect_read(output)) as db:
            self.assertEqual(db.execute("SELECT pid FROM child").fetchone(),(1,))
    def test_failed_flush_leaves_no_output(self):
        from unittest.mock import patch
        output=self.root/"backup.sqlite"
        with patch.object(os,"fsync",side_effect=OSError("flush failed")):
            with self.assertRaisesRegex(OSError,"flush failed"):
                snapshot(self.source,output)
        self.assertEqual(list(self.root.iterdir()),[self.source])

    def test_no_overwrite(self):
        output=self.root/"backup.sqlite";output.write_text("preserve")
        with self.assertRaises(FileExistsError):snapshot(self.source,output)
        self.assertEqual(output.read_text(),"preserve")
    def test_sidecar(self):
        Path(str(self.source)+"-wal").touch()
        with self.assertRaises(ValueError):inspect_db(self.source)
    def test_invalid(self):
        output=self.root/"invalid";output.write_bytes(b"not a database"*100)
        with self.assertRaises(ValueError):inspect_db(output)
    def test_foreign_key(self):
        with closing(sqlite3.connect(self.source)) as db:
            db.execute("INSERT INTO child VALUES(2,999)");db.commit()
        self.assertEqual(inspect_db(self.source)["status"],"FAIL")
        with self.assertRaises(ValueError):snapshot(self.source,self.root/"backup.sqlite")
    def test_missing(self):
        with self.assertRaises(OSError):inspect_db(self.root/"absent")
    def test_link(self):
        p=self.root/"link"
        try:p.symlink_to(self.source)
        except (OSError,NotImplementedError):self.skipTest("Symlinks unavailable")
        with self.assertRaises(ValueError):inspect_db(p)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="cmd",required=True)
    v=sub.add_parser("verify");v.add_argument("database")
    s=sub.add_parser("snapshot");s.add_argument("database");s.add_argument("destination")
    sub.add_parser("self-test")
    a=p.parse_args()
    try:
        if a.cmd=="self-test":
            return 0 if unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Checks)).wasSuccessful() else 2
        r=inspect_db(a.database) if a.cmd=="verify" else snapshot(a.database,a.destination)
        print(json.dumps(r,indent=2))
        return 0 if r["status"]=="PASS" else 1
    except (OSError,ValueError,sqlite3.Error) as e:
        print(json.dumps({"status":"STOPPED","reason":str(e)}),file=sys.stderr)
        return 2
if __name__=="__main__":
    sys.exit(main())

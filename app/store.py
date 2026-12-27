"""SQLite is the queue and the local officer audit store. Run one worker per database."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import sqlite3
import time
from uuid import uuid4


def root():
    return Path(os.getenv("CLAIMS_DIR", "runtime"))


@contextmanager
def database():
    db = sqlite3.connect(root() / "claims.db", timeout=10)
    db.row_factory = sqlite3.Row
    try:
        with db:
            yield db
    finally:
        db.close()


def initialize():
    root().mkdir(parents=True, exist_ok=True)
    with database() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS jobs(
                id TEXT PRIMARY KEY, claim_id TEXT, policy_number TEXT, network INTEGER,
                urls TEXT, status TEXT, progress TEXT, attempts INTEGER DEFAULT 0,
                created REAL, finished REAL, detail TEXT, origin TEXT);
            CREATE TABLE IF NOT EXISTS bills(
                fingerprint TEXT, claim_id TEXT, PRIMARY KEY(fingerprint, claim_id));
            CREATE TABLE IF NOT EXISTS decisions(
                claim_id TEXT PRIMARY KEY, job TEXT, request_id TEXT UNIQUE, verdict TEXT,
                amount REAL, reason TEXT, officer TEXT, created REAL, state TEXT, reference TEXT);
            CREATE TABLE IF NOT EXISTS audit(
                job TEXT, created REAL, actor TEXT, action TEXT, note TEXT);
            UPDATE jobs SET status='queued' WHERE status='processing';
        """)


def audit(db, job, actor, action, note=""):
    db.execute("INSERT INTO audit VALUES(?,?,?,?,?)", (job, time.time(), actor, action, note))


def enqueue(claim_id, number, network, urls=None, job=None, actor="evaluator"):
    job = job or uuid4().hex
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT count(*) FROM jobs WHERE status IN ('queued','processing')").fetchone()[0] >= 30:
            raise OverflowError("Queue full")
        db.execute("""INSERT INTO jobs(id,claim_id,policy_number,network,urls,status,progress,created,origin)
                      VALUES(?,?,?,?,?,'queued','Waiting',?,?)""",
                   (job, claim_id, number, network, json.dumps(urls), time.time(),
                    "url" if urls else "upload"))
        audit(db, job, actor, "queued")
    return job


def get_job(job):
    with database() as db:
        return db.execute("SELECT * FROM jobs WHERE id=?", (job,)).fetchone()


def register_bills(claim_id, keys):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        matched = any(db.execute("SELECT 1 FROM bills WHERE fingerprint=? AND claim_id<>?",
                                 (key, claim_id)).fetchone() for key in keys)
        db.executemany("INSERT OR IGNORE INTO bills VALUES (?,?)", [(key, claim_id) for key in keys])
    return matched

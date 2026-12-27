import json
import threading
import time
from contextlib import asynccontextmanager
from functools import partial

import urllib3

from app import store
from app.downloads import fetch_files
from app.pipeline import process_documents
from app.rules import policy_terms
from app.soap_client import CoreError, core


def process_job(row):
    job = row["id"]
    folder = store.root() / job
    folder.mkdir(exist_ok=True)

    def report(message):
        with store.database() as db:
            db.execute("UPDATE jobs SET progress=? WHERE id=?", (message, job))

    urls = json.loads(row["urls"])
    if urls:
        files = fetch_files(folder, urls, lambda n, total: report(f"Downloaded {n}/{total}"))
    else:
        files = [(f, f.name) for f in sorted(folder.iterdir())]
    report("Fetching policy")
    issue = None
    try:
        metadata = core.get_policy(row["policy_number"])
        terms = policy_terms(metadata, bool(row["network"]))
    except (CoreError, KeyError, ValueError, TypeError) as exc:
        terms = {}
        issue = str(exc) if isinstance(exc, CoreError) else "INCOMPLETE_POLICY"
    detail = process_documents(
        files, terms, explain=False,
        register_bills=partial(store.register_bills, row["claim_id"]),
        progress=lambda n, total: report(f"Processed {n}/{total} documents"))
    if issue:
        detail["reason"] = issue + ". " + detail.get("reason", "Policy review required")
    detail["policy"] = terms
    return detail


def run_one():
    with store.database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT * FROM jobs WHERE status='queued' ORDER BY created LIMIT 1").fetchone()
        if row is None:
            return False
        job = row["id"]
        db.execute("UPDATE jobs SET status='processing', progress='Starting', attempts=attempts+1 WHERE id=?", (job,))
    try:
        detail = json.dumps(process_job(row), allow_nan=False)
        status, message = "ready", "Complete"
    except Exception as exc:
        # Never log signed URLs, clinical data or SOAP credentials.
        detail = None
        retry = isinstance(exc, (OSError, RuntimeError, urllib3.exceptions.HTTPError)) and row["attempts"] < 2
        status = "queued" if retry else "failed"
        message = type(exc).__name__
        if retry:
            time.sleep(2 ** row["attempts"])
    with store.database() as db:
        db.execute("""UPDATE jobs SET status=?,progress=?,detail=?,finished=?,
                      urls=CASE WHEN ?='queued' THEN urls ELSE NULL END WHERE id=?""",
                   (status, message, detail, time.time() if status != "queued" else None, status, job))
        store.audit(db, job, "worker", status, message)
    return True


def worker(stop):
    while not stop.is_set():
        if not run_one():
            stop.wait(0.25)


@asynccontextmanager
async def lifespan(app):
    store.initialize()
    stop = threading.Event()
    thread = threading.Thread(target=worker, args=(stop,), daemon=True)
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join(timeout=5)

"""Authenticated officer actions. Local decisions are separate from opt-in SOAP writes."""
import hmac
import io
import json
import os
from pathlib import Path
import shutil
import time
from typing import Literal
from uuid import uuid4

import pymupdf
from PIL import Image
from fastapi import APIRouter, Depends, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, Response
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel, Field

from app import store
from app.chat import answer
from app.downloads import MAX_CLAIM, MAX_FILE, MAX_FILES, save_document
from app.ocr import PDF_LOCK, check_size
from app.pipeline import evaluator_result, explain_decision
from app.soap_client import core, CoreError


def officer(request: Request, credentials: HTTPBasicCredentials = Depends(HTTPBasic())):
    users = json.loads(os.getenv("OFFICER_USERS") or "{}")
    password = users.get(credentials.username)
    if not password or not hmac.compare_digest(credentials.password.encode(), password.encode()):
        raise HTTPException(401, "Invalid credentials", headers={"WWW-Authenticate": "Basic"})
    if request.method == "POST" and request.headers.get("X-Officer-Action") != "1":
        raise HTTPException(403)
    return credentials.username


router = APIRouter(prefix="/officer", dependencies=[Depends(officer)])


def load_job(job):
    row = store.get_job(job)
    if row is None:
        raise HTTPException(404)
    if row["status"] != "ready":
        raise HTTPException(409, "Processing incomplete")
    return row, json.loads(row["detail"])


def writes_enabled():
    return os.getenv("ENABLE_SOAP_WRITES") == "1"


@router.get("", response_class=HTMLResponse)
def home():
    return Path(__file__).with_name("workbench.html").read_text(encoding="utf-8")


@router.get("/jobs")
def queue(actor: str = Depends(officer)):
    with store.database() as db:
        rows = db.execute("""
            SELECT j.id,j.claim_id,j.status,j.progress,j.created,j.finished,j.attempts,
                   d.verdict,d.state FROM jobs j LEFT JOIN decisions d ON d.job=j.id
            ORDER BY j.created DESC LIMIT 200""")
        jobs = [dict(row) for row in rows]
        metrics = db.execute("""SELECT count(*) AS reviewed, avg(d.created-j.created) AS mean_seconds
                                FROM decisions d JOIN jobs j ON d.job=j.id""").fetchone()
    return dict(actor=actor, jobs=jobs, metrics=dict(metrics), writes=writes_enabled())


@router.post("/jobs")
def upload(files: list[UploadFile], claim_id: str = Form(pattern=r"^[A-Za-z0-9_.-]{1,100}$"),
           policy_number: str = Form(pattern=r"^[A-Za-z0-9_./-]{1,100}$"),
           network: bool = Form(), actor: str = Depends(officer)):
    if not 1 <= len(files) <= MAX_FILES:
        raise HTTPException(422, "Invalid file count")
    job = uuid4().hex
    folder = store.root() / job
    folder.mkdir()
    remaining = MAX_CLAIM
    try:
        for index, file in enumerate(files):
            data = file.file.read(min(MAX_FILE, remaining) + 1)
            save_document(folder, index, data, remaining)
            remaining -= len(data)
        store.enqueue(claim_id, policy_number, network, job=job, actor=actor)
    except (ValueError, OverflowError) as exc:
        shutil.rmtree(folder)
        raise HTTPException(422, str(exc))
    return {"id": job}


@router.get("/jobs/{job}")
def details(job: str):
    row, detail = load_job(job)
    with store.database() as db:
        events = db.execute("SELECT * FROM audit WHERE job=? ORDER BY rowid", (job,))
        audit = [dict(event) for event in events]
        decision = db.execute("SELECT * FROM decisions WHERE claim_id=?", (row["claim_id"],)).fetchone()
    return dict(claim_id=row["claim_id"], policy_number=row["policy_number"], detail=detail,
                result=evaluator_result(detail), audit=audit,
                decision=dict(decision) if decision else None)


@router.get("/jobs/{job}/pages/{index}/{page}")
def source(job: str, index: int, page: int):
    _, detail = load_job(job)
    matches = [doc for doc in detail["documents"] if doc["file_index"] == index and doc["page"] == page]
    if not matches:
        raise HTTPException(404)
    path = store.root() / job / matches[0]["filename"]
    if path.suffix == ".pdf":
        with PDF_LOCK, pymupdf.open(path) as doc:
            image = doc[page - 1]
            check_size(image.rect.width * 2, image.rect.height * 2)
            content = image.get_pixmap(dpi=144).tobytes("png")
    else:
        with PDF_LOCK, Image.open(path) as image:
            check_size(*image.size)
            buffer = io.BytesIO()
            image.convert("RGB").save(buffer, format="PNG")
            content = buffer.getvalue()
    return Response(content, media_type="image/png")


@router.post("/jobs/{job}/explain")
def explain(job: str):
    _, detail = load_job(job)
    if not detail.get("decision"):
        raise HTTPException(409, "No calculation to explain")
    return explain_decision(detail["decision"])


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=300)


@router.post("/jobs/{job}/chat")
def chat(job: str, body: Question):
    _, detail = load_job(job)
    return answer(detail, body.question)


class Review(BaseModel):
    verdict: Literal["approve", "partial", "reject", "query"]
    amount: float = Field(ge=0, allow_inf_nan=False)
    reason: str = Field(min_length=1, max_length=500)


@router.post("/jobs/{job}/decision")
def review(job: str, body: Review, actor: str = Depends(officer)):
    row, detail = load_job(job)
    result = evaluator_result(detail)
    total = result["fields"]["total_billed"]
    if (not body.reason.strip() or body.amount != round(body.amount, 2) or body.amount > total
            or body.verdict == "reject" and body.amount
            or body.verdict == "approve" and (not total or body.amount != total)
            or body.verdict == "partial" and not 0 < body.amount < total):
        raise HTTPException(422, "Check decision, amount and reason")
    action = "accepted" if (body.verdict, body.amount) == (result["decision"], result["payable_amount"]) else "overridden"
    with store.database() as db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM decisions WHERE claim_id=?", (row["claim_id"],)).fetchone():
            raise HTTPException(409, "This claim already has a recorded decision")
        db.execute("INSERT INTO decisions VALUES(?,?,?,?,?,?,?,?,'local',NULL)",
                   (row["claim_id"], job, str(uuid4()), body.verdict, body.amount, body.reason,
                    actor, time.time()))
        store.audit(db, job, actor, action, f"{body.verdict} INR {body.amount:.2f} - {body.reason}")
    return {"status": action}


@router.post("/jobs/{job}/sync")
def sync(job: str, actor: str = Depends(officer)):
    if not writes_enabled():
        raise HTTPException(403, "SOAP writes disabled")
    row, _ = load_job(job)
    with store.database() as db:
        item = db.execute("SELECT * FROM decisions WHERE job=?", (job,)).fetchone()
        if not item:
            raise HTTPException(409, "Record a decision first")
        if item["state"] == "matched":
            return {"status": "matched"}
        store.audit(db, job, actor, "sync_requested", item["request_id"])
    reference, state = item["reference"], "pending"
    try:
        if not reference:
            reply = core.submit_decision(row["policy_number"], item["claim_id"], item["verdict"],
                                         item["amount"], item["reason"], item["request_id"])
            reference = reply.get("ReferenceNumber")
            if not reference:
                raise CoreError("MISSING_REFERENCE")
            with store.database() as db:
                db.execute("UPDATE decisions SET reference=?,state='pending' WHERE job=?", (reference, job))
                store.audit(db, job, actor, "submitted", reply.get("Status", ""))
        status = core.get_status(item["claim_id"])
        matches = (reference == status.get("ReferenceNumber")
                   and round(float(status["PayableAmount"]), 2) == item["amount"])
        remote = status.get("Status", "").upper()
        verdicts = {"APPROVED": "APPROVE", "REJECTED": "REJECT", "QUERIED": "QUERY",
                    "PARTIALLY_APPROVED": "PARTIAL"}
        verdict = verdicts.get(remote, remote)
        if not matches or remote in ("FAILED", "ERROR", "CANCELLED"):
            state = "mismatch"
        elif verdict in ("APPROVE", "PARTIAL", "REJECT", "QUERY"):
            state = "matched" if verdict == item["verdict"].upper() else "mismatch"
        elif remote in ("ACCEPTED", "SUCCESS", "SUBMITTED", "COMPLETED", "PROCESSED", "RECORDED"):
            state = "matched"
        note = remote
    except (CoreError, KeyError, ValueError) as exc:
        note = str(exc) if isinstance(exc, CoreError) else "INVALID_STATUS"
    with store.database() as db:
        db.execute("UPDATE decisions SET state=? WHERE job=?", (state, job))
        store.audit(db, job, actor, state, note)
    return {"status": state}

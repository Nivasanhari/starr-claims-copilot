import json
import os

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, StrictBool

from app import store
from app.downloads import MAX_FILES
from app.pipeline import evaluator_result


def require_enabled():
    if os.getenv("ENABLE_EVAL", "").lower() not in ("true", "1", "yes"):
        raise HTTPException(404)


router = APIRouter(prefix="/api/eval/claims", dependencies=[Depends(require_enabled)])


class EvaluationRequest(BaseModel):
    claim_id: str = Field(pattern=r"^[A-Za-z0-9_.-]{1,100}$")
    policy_number: str = Field(pattern=r"^[A-Za-z0-9_./-]{1,100}$")
    files: list[str] = Field(min_length=1, max_length=MAX_FILES)
    network: StrictBool


@router.post("")
def queue_claim(payload: EvaluationRequest, request: Request):
    if any(len(url) > 4096 for url in payload.files):
        raise HTTPException(422, "File URL too long")
    try:
        job = store.enqueue(payload.claim_id, payload.policy_number, payload.network, payload.files)
    except OverflowError:
        raise HTTPException(429, "Queue full")
    base = (os.getenv("PUBLIC_BASE_URL") or str(request.base_url)).rstrip("/")
    return {"status_url": f"{base}/api/eval/claims/{job}"}


@router.get("/{job}")
def evaluation_status(job: str, response: Response):
    row = store.get_job(job)
    if not row or row["origin"] != "url":
        raise HTTPException(404)
    response.headers["Cache-Control"] = "no-store"
    if row["status"] == "ready":
        return {"status": "ready", "result": evaluator_result(json.loads(row["detail"]))}
    return {"status": row["status"]}

from datetime import date
from tempfile import TemporaryDirectory
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from app.downloads import MAX_FILES, MAX_CLAIM, MAX_FILE, save_document
from app.evaluator import router as evaluator
from app.jobs import lifespan
from app.pipeline import process_documents
from app.workbench import router as workbench

app = FastAPI(title="Starr Claims Copilot", lifespan=lifespan)
app.include_router(evaluator)
app.include_router(workbench)


@app.get("/", include_in_schema=False)
def index():
    return RedirectResponse("/officer")


@app.middleware("http")
async def private_responses(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "Starr Claims Copilot"
    }

class ClaimRequest(BaseModel):
    patient_name: str
    total_billed: float
    network: bool


@app.post("/claims")
def process_claim(claim: ClaimRequest):
    return {
        "patient_name": claim.patient_name,
        "total_billed": claim.total_billed,
        "network": claim.network,
        "status": "received"
    }

def process_upload(files, terms=None):
    if not 1 <= len(files) <= MAX_FILES:
        raise HTTPException(422, "Invalid file count")
    with TemporaryDirectory() as folder:
        saved_files = []
        remaining = MAX_CLAIM
        try:
            for index, file in enumerate(files):
                data = file.file.read(min(MAX_FILE, remaining) + 1)
                path = save_document(folder, index, data, remaining)
                remaining -= len(data)
                saved_files.append((path, file.filename))
            return process_documents(saved_files, terms)
        except (ValueError, OSError, RuntimeError) as error:
            raise HTTPException(422, "Invalid or unreadable claim document") from error


@app.post("/claims/upload")
def upload_claim(files: list[UploadFile] = File(...)):
    return process_upload(files)
    
@app.post("/claims/adjudicate")
def adjudicate(
    files: list[UploadFile] = File(...),
    policy: Literal[
        "Starr Smart Health",
        "Starr Family Floater",
        "Starr Senior Care"
    ] = Form(...),
    age: int = Form(..., ge=0),
    sum_insured: float = Form(..., gt=0),
    actual_room_rent: float = Form(..., ge=0),
    is_icu: bool = Form(False),
    network: bool = Form(...),
    first_policy_start: date | None = Form(None)
):

    policy_details = {
        "policy": policy,
        "age": age,
        "sum_insured": sum_insured,
        "actual_room_rent": actual_room_rent,
        "is_icu": is_icu,
        "network": network,
        "first_policy_start": first_policy_start.isoformat() if first_policy_start else None
    }

    return process_upload(files, policy_details)

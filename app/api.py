from fastapi import FastAPI
from pydantic import BaseModel
from fastapi import UploadFile, File
from pathlib import Path
from tempfile import TemporaryDirectory
from app.ocr import extract_text
from app.classifier import classify_document
from app.extractor import extract_claim
from app.merger import merge_claims
from app.pipeline import process_documents
from fastapi import Form, HTTPException
from typing import Literal

app = FastAPI(title="Starr Claims Copilot")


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

@app.post("/claims/upload")
def upload_claim(files: list[UploadFile] = File(...)):

    with TemporaryDirectory() as folder:

        saved_files = []

        for index, file in enumerate(files):

            extension = Path(file.filename).suffix

            file_path = Path(folder) / f"document_{index}{extension}"

            content = file.file.read()

            file_path.write_bytes(content)

            saved_files.append(
                (file_path, file.filename)
            )

        return process_documents(saved_files)
    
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
    network: bool = Form(...)
):

    policy_details = {
        "policy": policy,
        "age": age,
        "sum_insured": sum_insured,
        "actual_room_rent": actual_room_rent,
        "is_icu": is_icu,
        "network": network
    }

    with TemporaryDirectory() as folder:

        saved_files = []

        for index, file in enumerate(files):

            extension = Path(file.filename).suffix

            file_path = Path(folder) / f"document_{index}{extension}"

            file_path.write_bytes(file.file.read())

            saved_files.append(
                (file_path, file.filename)
            )

        try:
            return process_documents(
                saved_files,
                policy_details
            )

        except ValueError as error:
            raise HTTPException(
                status_code=422,
                detail=str(error)
            )
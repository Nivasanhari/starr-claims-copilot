
import json
from pathlib import Path
from app.merger import merge_claims
from app.ocr import extract_text
from app.classifier import classify_document
from app.extractor import extract_claim


claim_folder = Path("data/claims/CLM001")

results = []

for file in sorted(claim_folder.iterdir()):

    if file.suffix.lower() in [".pdf", ".jpg", ".jpeg", ".png"]:

        text = extract_text(file)

        document_type = classify_document(text)

        claim = extract_claim(text)

        claim["file_name"] = file.name
        claim["document_type"] = document_type

        results.append(claim)

final_claim = merge_claims(results)

print(json.dumps(final_claim, indent=4))

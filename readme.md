# Starr Health Claims Copilot

AI-powered health insurance claim processing application developed for AccioJob India AI Open 2026 — Forward Deployed Engineer, Scale.

## Project Overview

Starr Health Claims Copilot aims to simplify insurance claim processing by combining document intelligence, deterministic insurance rules, fraud detection and policy-grounded Generative AI.

The application processes hospital bills, discharge summaries, prescriptions and identification documents to generate structured, explainable claim recommendations.

The system separates financial calculations from LLM reasoning to improve accuracy, reproducibility and transparency.

## Problem Statement

Traditional insurance claim processing involves manually reviewing multiple documents, extracting patient information, validating policy conditions, calculating eligible amounts and identifying potential anomalies.

This process can be time-consuming, error-prone and difficult to audit.

Starr Health Claims Copilot aims to assist claims officers by automating repetitive processing tasks while retaining human oversight for uncertain or suspicious claims.

## Features

### Document Processing

- [x] PDF and image OCR
- [x] Document classification
- [x] Structured field extraction
- [x] Multi-document claim consolidation
- [x] Field-level source document tracking
- [x] Billing line-item extraction
- [x] Multiple-file upload

### Insurance Rules Engine

- [x] Non-payable item deductions
- [x] Policy-specific co-payment
- [x] Room rent limits
- [x] Proportionate deductions
- [x] Billing total reconciliation
- [x] Admission-date-based policy versioning
- [x] M7 day-care classification
- [x] Non-network hospital co-payment
- [x] Combined co-payment cap
- [x] M7 automated unit tests
- [ ] Waiting-period validation
- [ ] Policy-specific sub-limits

### Artificial Intelligence

- [x] Local LLM integration using Ollama
- [x] Qwen3 4B model integration
- [x] Policy document retrieval
- [x] Policy-grounded explanations
- [x] Policy clause citations
- [x] Insufficient information handling
- [x] Officer review recommendations
- [ ] Policy-year-specific RAG retrieval

### Fraud Detection

- [x] SHA-256 duplicate document detection
- [x] Invalid hospitalization date detection
- [x] Billing total mismatch detection
- [x] Patient name mismatch detection
- [x] Review routing for flagged claims

### Backend and Integration

- [x] FastAPI backend
- [x] Pydantic input validation
- [x] Multi-document upload endpoint
- [x] Claim adjudication endpoint
- [x] Swagger API documentation
- [x] Reusable processing pipeline
- [x] Manual positive and negative API testing
- [ ] Asynchronous ingestion and retries
- [ ] SOAP API integration
- [ ] Officer workbench dashboard
- [ ] Persistent audit logging
- [ ] Gold-standard evaluations
- [ ] Live deployment

## System Architecture

```mermaid
flowchart TD
    A[Claim Documents] --> B[FastAPI Backend]
    B --> C[Duplicate Document Detection]
    C --> D[OCR Processing]
    D --> E[Document Classification]
    E --> F[Structured Field Extraction]
    F --> G[Claim Consolidation]
    G --> H[Fraud and Billing Validation]
    H --> I{Review Required?}
    I -->|Yes| J[Officer Review]
    I -->|No| K[Insurance Rules Engine]
    K --> L[Policy Version Selection]
    L --> M[Payable Amount Calculation]
    M --> N[RAG Policy Explanation]
    N --> O[Structured JSON Response]
```

## Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.11 | Application development |
| Tesseract OCR | Image text recognition |
| PyMuPDF | PDF processing |
| Pillow | Image processing |
| Regular Expressions | Structured field extraction |
| FastAPI | REST API backend |
| Uvicorn | ASGI application server |
| Pydantic | Request validation |
| Ollama | Local LLM execution |
| Qwen3 4B | Policy-based reasoning |
| RAG | Policy-grounded explanations |
| SHA-256 | Duplicate document detection |
| unittest | Automated testing |
| Swagger UI | API documentation and testing |
| Git and GitHub | Version control |

## Project Structure

```text
starr-claims-copilot/
|
|-- app/
|   |-- api.py
|   |-- billing.py
|   |-- classifier.py
|   |-- extractor.py
|   |-- fraud.py
|   |-- llm.py
|   |-- merger.py
|   |-- ocr.py
|   |-- pipeline.py
|   |-- policy_version.py
|   |-- rag.py
|   |-- rules.py
|
|-- data/
|   |-- claims/
|   |-- policies/
|
|-- requirements.txt
|-- CHANGELOG.md
|-- .gitignore
|-- readme.md
```

## Module Responsibilities

| Module | Responsibility |
|---|---|
| api.py | FastAPI endpoints and request handling |
| ocr.py | PDF and image text extraction |
| classifier.py | Document classification |
| extractor.py | Structured claim field extraction |
| merger.py | Multi-document claim consolidation |
| billing.py | Billing line-item extraction |
| rules.py | Deterministic insurance calculations |
| policy_version.py | Admission-date-based rule selection |
| fraud.py | Duplicate and anomaly detection |
| llm.py | Communication with the local Ollama model |
| rag.py | Policy retrieval and explanations |
| pipeline.py | Processing workflow orchestration |

## Document Processing Workflow

1. Receive claim documents through the API.
2. Detect exact duplicate documents using SHA-256.
3. Extract text using PyMuPDF or Tesseract OCR.
4. Classify documents according to their content.
5. Extract structured patient and claim information.
6. Extract individual billing line items.
7. Consolidate information from multiple documents.
8. Preserve field-level source document references.
9. Validate billing totals and identify potential anomalies.
10. Select the applicable policy rule version.
11. Apply deterministic insurance rules.
12. Calculate the eligible and payable amounts.
13. Generate policy-grounded explanations using the local LLM.
14. Return a structured JSON response.

## Supported Document Types

- Hospital bills
- Discharge summaries
- Prescriptions
- Identification documents
- Other supporting documents

Supported file formats:

- PDF
- JPG
- JPEG
- PNG

## Insurance Rules Engine

The rules engine performs deterministic financial calculations independently of the LLM.

Implemented calculations include:

- Non-payable item deductions
- Room rent eligibility
- Proportionate deductions
- Policy-specific co-payment
- Day-care room rent exemptions
- Non-network hospital co-payment
- Combined co-payment limits

The LLM does not determine the final payable amount.

This separation ensures that identical inputs and applicable rules produce reproducible financial calculations.

## M7 Change Request

The revised policy rules apply to claims with an admission date on or after January 1, 2027.

Claims admitted before this date continue to use the previous rules.

### Policy Version Selection

| Admission Date | Rule Version |
|---|---|
| Before January 1, 2027 | 2026 |
| On or after January 1, 2027 | 2027 |

### Change 1: Day-care Claims

Under the revised rules, supported triggers for day-care classification include:

- Admission and discharge on the same date.
- Explicit day-care or day care terminology in the discharge summary.

For day-care claims:

- Room rent capping does not apply.
- Proportionate room rent deductions do not apply.
- Non-payable deductions remain applicable.
- Applicable co-payment remains applicable.

Waiting periods and cataract sub-limits are additional
policy requirements that remain pending implementation.

### Change 2: Non-network Hospital Co-payment

For claims admitted on or after January 1, 2027:

- An additional 15% co-payment applies to non-network hospitals.
- Existing age-based or policy-specific co-payment remains applicable.
- The combined co-payment is capped at 30%.

### Example: Combined Co-payment

For a Senior Care claim at a non-network hospital:

| Description | Value |
|---|---|
| Eligible amount | INR 50,000 |
| Existing co-payment | 20% |
| Additional non-network co-payment | 15% |
| Combined percentage before cap | 35% |
| Applicable co-payment after cap | 30% |
| Co-payment amount | INR 15,000 |
| Calculated payable amount | INR 35,000 |

The implementation uses deterministic rules rather than
modifying LLM prompts to enforce these policy changes.

Five automated M7 unit tests were executed successfully
during development.

## Fraud Detection

The fraud detection module identifies potential claim anomalies.

Implemented checks include:

### Duplicate Documents

SHA-256 fingerprints are calculated from uploaded file contents.

Exact duplicate documents are excluded from repeated processing
to help prevent duplicate billing calculations.

### Invalid Hospitalization Dates

Claims are flagged when the discharge date is earlier than
the admission date or hospitalization dates are invalid.

### Billing Total Mismatch

Extracted billing line items are compared against the declared
hospital bill total.

Inconsistent claims are routed for manual review.

### Patient Name Mismatch

Patient names extracted from bills, discharge summaries and
identification documents are compared for inconsistencies.

Fraud flags indicate potential anomalies and do not establish
that fraud has occurred.

## Generative AI and RAG

Starr Health Claims Copilot uses the following local model:

```text
qwen3:4b-instruct-2507-q4_K_M
```

The model runs locally using Ollama.

The policy explanation workflow retrieves the relevant policy
document and supplies its extracted content to the LLM.

The LLM is instructed to:

- Answer using the supplied policy document.
- Cite relevant policy clauses.
- Avoid inventing policy conditions.
- Distinguish coverage from explicit exclusions.
- Return insufficient information when evidence is unavailable.
- Recommend officer review when uncertain.
- Avoid making final claim approval decisions.

The current retrieval implementation uses complete policy
documents rather than vector-based or chunk-level retrieval.

Policy-year-specific retrieval remains pending. Explanations
for revised 2027 rules are therefore routed for policy review
until the corresponding policy documents are verified.

## Why a Hybrid AI Architecture?

Insurance claim calculations require accuracy, consistency
and traceability.

Using an LLM alone for financial calculations could introduce
non-deterministic results or unsupported conclusions.

The application therefore separates responsibilities:

- OCR for document digitization.
- Regular expressions for structured field extraction.
- Deterministic rules for financial calculations.
- Fraud checks for anomaly detection.
- RAG and LLMs for policy interpretation and explanations.
- Human review for uncertain or suspicious claims.

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | /health | Application health check |
| POST | /claims | Basic claim input validation |
| POST | /claims/upload | Multi-document claim extraction |
| POST | /claims/adjudicate | Claim adjudication, fraud checks and policy explanations |

### Health Check

```http
GET /health
```

Example response:

```json
{
  "status": "healthy",
  "service": "Starr Claims Copilot"
}
```

### Claim Upload

```http
POST /claims/upload
```

The endpoint accepts multiple files using multipart/form-data.

It returns:

- Processed documents
- Document classifications
- Extracted fields
- Consolidated claim
- Field-level source references
- Billing line items
- Fraud flags

### Claim Adjudication

```http
POST /claims/adjudicate
```

Request format: multipart/form-data

| Field | Type | Description |
|---|---|---|
| files | File list | Claim documents |
| policy | String | Supported insurance policy |
| age | Integer | Insured person's age |
| sum_insured | Float | Policy sum insured |
| actual_room_rent | Float | Actual daily room rent |
| is_icu | Boolean | ICU admission indicator |
| network | Boolean | Hospital network status |

Supported policies:

- Starr Smart Health
- Starr Family Floater
- Starr Senior Care

## Local Setup

### Prerequisites

- Python 3.11
- Tesseract OCR 5.x
- Ollama
- Git

### Step 1: Clone the Repository

```bash
git clone https://github.com/Nivasanhari/starr-claims-copilot.git
cd starr-claims-copilot
```

### Step 2: Create a Virtual Environment

```powershell
python -m venv .venv
```

Activate the virtual environment on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

### Step 3: Install Python Dependencies

```powershell
pip install -r requirements.txt
```

### Step 4: Configure Tesseract OCR

Install Tesseract OCR and ensure the English language
recognition data is available.

Set the environment variable using the actual installation path.
For example, on Windows:

```powershell
$env:TESSERACT_CMD = "D:\Tesseract-OCR\tesseract.exe"
```

Verify the Python integration:

```powershell
python -c "from app.ocr import pytesseract; print(pytesseract.get_tesseract_version())"
```

### Step 5: Configure Ollama

Install and start Ollama.

Download the required model:

```powershell
ollama pull qwen3:4b-instruct-2507-q4_K_M
```

Verify the installed model:

```powershell
ollama list
```

Ollama is expected to run locally at:

```text
http://localhost:11434
```

### Step 6: Prepare Claim and Policy Documents

Place authorized sample claim documents in:

```text
data/claims/CLM001/
```

Place the required policy documents in:

```text
data/policies/
```

Expected policy filenames:

```text
smart_policy_wording.pdf
family_policy_wording.pdf
senior_policy_wording.pdf
```

Only authorized or anonymized documents should be used.

### Step 7: Start the Application

```powershell
python -m uvicorn app.api:app --reload
```

Swagger API documentation:

```text
http://127.0.0.1:8000/docs
```

Health check:

```text
http://127.0.0.1:8000/health
```

## Running Individual Modules

### Document Processing Pipeline

```powershell
python -m app.pipeline
```

### Billing Extraction

```powershell
python -m app.billing
```

### Insurance Rules Engine

```powershell
python -m app.rules
```

### Local LLM

```powershell
python -m app.llm
```

### Policy Retrieval and Explanation

```powershell
python -m app.rag
```

### Fraud Detection

```powershell
python -m app.fraud
```

## Sample Claim Evaluation

Claim reference: CLM001

Policy: Starr Smart Health

| Parameter | Value |
|---|---|
| Documents processed | 5 |
| Billing line items | 8 |
| Admission date | November 21, 2026 |
| Discharge date | November 27, 2026 |
| Rule version | 2026 |
| Claim type | Inpatient |
| Network hospital | Yes |
| Sum insured | INR 500,000 |
| Daily room rent | INR 5,000 |
| Total billed | INR 51,950 |
| Total deductions | INR 650 |
| Co-payment | 0% |
| Calculated payable | INR 51,300 |
| Fraud flags detected | 0 |
| RAG explanation | Completed |

### Billing Breakdown

| Billing Item | Original Amount | Eligible Amount |
|---|---:|---:|
| Room rent | 30,000 | 30,000 |
| Nursing charges | 4,800 | 4,800 |
| Doctor visit charges | 7,200 | 7,200 |
| Pharmacy | 5,300 | 5,300 |
| Diagnostics | 2,800 | 2,800 |
| Consumables | 1,200 | 1,200 |
| Diet charges for attendant | 400 | 0 |
| Gloves | 250 | 0 |
| Total | 51,950 | 51,300 |

All amounts are expressed in INR.

### Example Decision Response

```json
{
  "status": "processed",
  "fraud": {
    "flags": [],
    "duplicate_documents": [],
    "review_required": false
  },
  "decision": {
    "policy": "Starr Smart Health",
    "rule_version": "2026",
    "claim_type": "inpatient",
    "network": true,
    "total_billed": 51950,
    "room_limit": 5000,
    "room_ratio": 1.0,
    "eligible_amount": 51300,
    "copay_rate": 0,
    "copay_amount": 0,
    "total_deductions": 650,
    "payable_amount": 51300
  }
}
```

The actual API response also contains extracted documents,
field-level sources, billing line items, deduction reasons
and the generated policy explanation.

## Testing

The application has been tested using automated policy-rule
tests and manual API testing.

### API Test Scenarios

| Test Case | Expected Behaviour |
|---|---|
| Health endpoint | HTTP 200 |
| Valid claim documents | Successful processing |
| Duplicate bill | Duplicate flag and officer review |
| Invalid age | HTTP 422 |
| Missing hospital bill | Officer review required |
| Billing total mismatch | Officer review required |
| Ollama available | Policy explanation generated |
| Ollama unavailable | Calculation preserved and RAG marked unavailable |

### M7 Test Coverage

Five automated M7 tests were executed during development.

The M7 implementation covers admission-date-based rule
selection, day-care handling, hospital network co-payment
and the combined co-payment cap.

Full gold-standard claim evaluation remains pending.

## Error Handling and Human Review

Claims requiring verification are identified using a
review_required status.

Reasons may include:

- Missing required claim information.
- Duplicate documents.
- Billing inconsistencies.
- Invalid hospitalization dates.
- Patient name mismatches.

If the LLM service becomes unavailable, the deterministic
calculation remains available and the policy explanation
is marked for officer review.

## Development Timeline

### Day 1 — December 21, 2026

- Initialized the Python project.
- Created and configured the virtual environment.
- Set up Git and GitHub.
- Configured Tesseract OCR.
- Implemented reusable PDF and image text extraction.

### Day 2 — December 22, 2026

- Implemented document classification.
- Developed regular-expression-based field extraction.
- Built the multi-document processing pipeline.
- Implemented claim consolidation.
- Added field-level source document tracking.
- Successfully processed five CLM001 documents.

### Day 3 — December 23, 2026

- Implemented billing line-item extraction.
- Developed the deterministic insurance rules engine.
- Added non-payable item deductions.
- Implemented policy-specific co-payment.
- Added room rent limits.
- Implemented proportionate deductions.

### Day 4 — December 24, 2026

- Implemented the M7 change request.
- Added admission-date-based policy versioning.
- Implemented day-care claim handling.
- Added non-network hospital co-payment.
- Applied the combined 30% co-payment cap.
- Successfully executed five automated M7 unit tests.
- Integrated Ollama and the local Qwen3 model.
- Implemented policy retrieval and clause-based explanations.
- Added fraud detection and duplicate document checks.

### Day 5 — December 25, 2026

- Developed the FastAPI backend.
- Implemented GET and POST endpoints.
- Added Pydantic request validation.
- Enabled multiple-file uploads.
- Refactored the document processing pipeline.
- Integrated OCR, classification and claim consolidation.
- Integrated billing reconciliation and insurance adjudication.
- Connected fraud detection to the API workflow.
- Integrated policy-grounded LLM explanations.
- Successfully processed the CLM001 sample claim through
  the complete adjudication API.
- Performed positive and negative API testing.

## Current Limitations

- OCR accuracy depends on document quality.
- Regular-expression extraction may require improvements
  for different document layouts.
- Exact-file hashing cannot identify every modified or
  rescanned duplicate.
- Fraud checks indicate anomalies rather than proven fraud.
- Policy retrieval is currently document-level.
- Generated policy citations require source verification.
- Policy-year-specific RAG retrieval remains pending.
- Waiting periods and policy-specific sub-limits remain pending.
- Policy metadata is currently supplied through API form inputs.
- SOAP-based legacy system integration remains pending.
- The officer workbench dashboard is not yet implemented.
- Persistent audit logging and production authentication
  remain pending.
- Full benchmark evaluation and live deployment remain pending.

## Future Enhancements

- Officer review workbench.
- SOAP integration with legacy insurance systems.
- Automated policy metadata retrieval.
- Waiting-period and sub-limit validation.
- Policy-version-aware document retrieval.
- Asynchronous claim ingestion and retry handling.
- Structured audit logging.
- Gold-standard evaluation framework.
- Authentication and authorization.
- Containerization and deployment.

## Data Privacy and Security

The local LLM approach allows policy reasoning to run without
sending claim documents to an external LLM provider.

Claim documents and patient information must be handled
using appropriate security and privacy controls.

The repository should not contain confidential patient data,
credentials, API keys or unauthorized policy documents.

The current implementation is intended for controlled
hackathon demonstration and is not a production-ready
insurance adjudication system.

## Developer

Hari Nivas M

Developed for AccioJob India AI Open 2026 —
Forward Deployed Engineer, Scale.

## Disclaimer

This application is an insurance claims processing prototype
developed for educational and hackathon purposes.

Calculated amounts and AI-generated explanations are
recommendations based on the implemented rules.

Final insurance claim decisions require appropriate
verification and authorized human approval.
# Starr Health Claims Copilot

AccioJob India AI Open 2026 · Forward Deployed Engineer, Scale · Hari Nivas M

A FastAPI copilot for reviewing synthetic health insurance claims. It extracts evidence from scans, applies the policy in effect at admission and gives officers a page-by-page calculation they can check before recording a decision.

**Submission status, 27 December 2026.** The [GitHub repository](https://github.com/Nivasanhari/starr-claims-copilot) is public. The local implementation and 20-claim evaluation are complete. Public deployment and live SOAP decision submission are pending authorisation. See [architecture and pilot plan](ARCHITECTURE.md), [deployment and smoke tests](DEPLOYMENT.md) and [change history](CHANGELOG.md).

## Feature status

| Area | Implementation and verification |
| --- | --- |
| M1 | Discovery assumptions, five-officer pilot, risks, success metrics and India residency plan in ARCHITECTURE.md. |
| M2 | Async multi-file jobs, SQLite restart recovery, progress and bounded transient retries. Page-level PDF text or Tesseract OCR, classification, extraction, consolidation and source links. |
| M3 | Deterministic room and proportional limits, item exclusions, 30-day and 24-month waiting periods, treatment exclusions, cataract limits and cost sharing. Optional clause ranking uses local Qwen in development or verified India Bedrock access on Lightsail. |
| M4 | Cross-claim bill fingerprints, invalid dates, declared total discrepancies, document and core name or age discrepancies. Flags prompt human review. |
| M5 | Authenticated browser queue, new claim form, source pages, calculations, reasoned decisions and overrides, audit trail and mean turnaround. |
| M6 | Live sandbox Login and GetPolicy verified. Submission, retries, stable request IDs and status reconciliation tested with mocks. Writes default off. |
| M7 | Admission-date switch, day-care exemption, capped non-network co-pay and evaluator claim type. Five original tests and five additional comparisons. |
| Bonus | Docker Compose and officer chat over extracted fields and line items. English OCR only. Handwritten Hindi is unverified and unsupported. |

## Run locally on Windows

Use Python 3.11, Tesseract with English data and the supplied synthetic pack. Start at the project root. The existing virtual environment can be reused. For a new checkout, run `py -3.11 -m venv .venv` then `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`. Keep the supplied files outside version control.

```text
data/
  claims/<claim_id>/...
  claims_index.json
  gold_set_20.json
  policies/{smart,family,senior}_policy_wording.pdf
```

### Test login and configuration

Use the sandbox credentials privately supplied in the pack. Run this PowerShell block in one terminal. It prompts for SOAP credentials and a new local test password. For the officer login, enter username `officer1` and the password you just chose. Direct Uvicorn reads process variables. Compose reads a private `.env` copied from [the template](.env.example).

```powershell
$env:TESSERACT_CMD = 'D:\Tesseract-OCR\tesseract.exe'
$env:OMP_THREAD_LIMIT = '1'
$env:SOAP_USERNAME = Read-Host 'Sandbox username'
$env:SOAP_PASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'Sandbox password' -AsSecureString)).Password
$localPassword = [System.Net.NetworkCredential]::new('', (Read-Host 'Choose officer1 password' -AsSecureString)).Password
$env:OFFICER_USERS = @{officer1=$localPassword} | ConvertTo-Json -Compress
$env:ENABLE_EVAL = '1'
$env:ENABLE_SOAP_WRITES = '0'
.\.venv\Scripts\python.exe -m uvicorn app.api:app --host 127.0.0.1 --port 8000 --workers 1 --no-access-log
```

Visit [the officer queue](http://127.0.0.1:8000/officer), [health](http://127.0.0.1:8000/health) or [Swagger](http://127.0.0.1:8000/docs). Choose **New claim**, enter a claim ID and policy number from the index, select network status and upload its files together. Open a ready row, inspect page links and line deductions, then accept or override with a reason. Recording is final locally for that claim ID. Use a dedicated demo database for practice. Mean turnaround runs from enqueue to local decision.

Set `OFFICER_USERS` to a JSON object mapping individual usernames to unique passwords. Empty configuration denies logins. Use HTTPS and distribute credentials privately. The prototype has a shared authenticated queue. Use `CLAIMS_DIR` to select the persistent data folder, default `runtime/`. Store temporary demos separately from evaluation to avoid cross-run fingerprints. Only enable `ENABLE_SOAP_WRITES=1` with explicit authorisation. An officer must separately choose sync and confirm. Check mismatches before trying again.

### Policy evidence

No model installation is required. The workbench displays applicable clauses from the supplied policy PDF and the M7 amendment. The default provider is Bedrock India. Model ranking stays off until the operator verifies both access and credit coverage and supplies a short-lived key. The calculation and verified excerpts remain available on a model outage. An existing native development setup can explicitly opt into its installed local client with `LLM_PROVIDER=ollama`. Neither Compose file requires or starts that client.

**Ask about this claim** searches only the selected claim's extracted fields and bill items. Try “How much was charged for pharmacy?” or “When was the patient admitted?” Responses show extracted values and source-page links. Officer questions and document values stay out of Bedrock.

## API and evaluator

| Route | Purpose |
| --- | --- |
| `GET /health` | Process health |
| `POST /claims` | Validate JSON containing patient_name, total_billed and network |
| `POST /claims/upload` | Synchronous extraction from repeated multipart files |
| `POST /claims/adjudicate` | Existing multipart calculation with policy, age, sum_insured, actual_room_rent, is_icu, network and optional ISO first_policy_start. Missing start makes the calculation provisional. |
| `POST /api/eval/claims` | Queue remote documents when ENABLE_EVAL is 1 or true |
| `GET /api/eval/claims/{job}` | Poll the opaque URL returned on submission |
| `GET /officer` | Authenticated workbench |

The evaluator accepts a JSON request such as the following. Replace example values with a valid synthetic policy and public document URL.

```json
{"claim_id":"demo-01","policy_number":"example","files":["https://example.org/bill.pdf"],"network":true}
```

The POST returns only `{"status_url":"<absolute URL>"}`. Poll until `ready` or `failed`. Earlier states are `queued` and `processing`. A ready result contains `decision` (approve, partial, reject or query), numeric `payable_amount`, `fields` (patient_name, admission_date, discharge_date, diagnosis, total_billed), `fraud_flags` and `claim_type` (inpatient or daycare). The four possible flags are `duplicate_bill`, `impossible_dates`, `total_mismatch` and `name_age_mismatch`. A query may have a provisional amount. Retrieval failures end in failed. Unavailable policy details lead to a query.

Use public HTTP(S) URLs on standard ports with no redirects. Private and mixed DNS answers are rejected. Content is limited to 12 PDF, PNG or JPEG files, 12 MiB per file and 48 MiB total. The test suite exercises the full async contract with real generated PDFs and mocked network boundaries. Public evaluator traffic and hidden claims have not been tested.

## Constrained Linux deployment check

The Lightsail image was tested on local Docker with the deployment limits of 1.5 CPUs, 1,152 MiB RAM, one Tesseract thread and the bill layout recheck enabled. The actual Mumbai VM was not accessed. The offline suite passed 30/30 on Windows and inside this image, including mocked Bedrock calls and the fallback with no credentials. Both evaluator HTTP smoke paths passed locally. The payable smoke used a synthetic PDF and mocked policy lookup.

The first Linux run matched 12/20 decisions. Tesseract skipped a bill line on CLM005 and inserted a space inside a decimal on CLM013. The deployment now checks a second layout only for undercounted scanned bills and accepts it only when all original rows and fields survive and the total reconciles. The parser also tolerates OCR spacing and rejects malformed age tokens. The adjudication rules and evaluator contract are unchanged.

The final 20-case run used fresh OCR and read-only SOAP lookups. It matched 14/20 decisions and 98/100 fields. All 20 payables were within INR 1, with mean absolute error INR 0.1185 and maximum INR 0.57. Mean latency was 6.88 seconds and p95 was 8.49 seconds. The local container's cgroup peak was 440.8 MiB for this sequential scoring run. This excludes concurrent officer traffic, remote document downloads, image builds and model calls. No live Bedrock requests were made. The six decision differences remain the same as on Windows. CLM006 matched the gold amount exactly in Linux.

## Measured gold evaluation on Windows

From a configured shell run `.\.venv\Scripts\python.exe evaluate.py`. Only the offline scorer reads answers. The 27 December run processed **20/20** sequentially using local pack files, fresh Tesseract OCR and live SOAP metadata. All admissions were in 2026. The index has no network value so the runner defaults to network for this set. The 2026 rates ignore that input. The runner uses an isolated set of bill fingerprints.

| Measure | Actual |
| --- | ---: |
| Exact decision matches | 14/20 (70%) |
| Payable mean absolute error | INR 0.1485 |
| Maximum absolute error | INR 0.60 |
| Within INR 1 | 20/20 |
| Patient name, admission date, diagnosis | 20/20 each |
| Discharge date | 19/20 |
| Total billed | 18/20 |
| All field values, exact match | 97/100 |
| Mean latency per completed claim, verification run | 8.51 s |
| p95 latency, nearest rank, verification run | 12.97 s |
| Paid model API spend per claim | INR 0 (zero calls) |

Latency includes policy lookup, extraction and calculation. It excludes application startup, remote downloads, queue wait, manual review and optional Qwen. Host, energy and SOAP costs were unmetered, so all-in cost per claim is unknown. The labels do not support fraud recall or claim-type accuracy.

The initial run averaged 7.68 seconds with p95 of 9.96 seconds. The independent rerun used fresh OCR and fresh read-only GetPolicy requests. Both runs returned the same decision accuracy, field counts and payable errors.

### Evidence for all six decision mismatches

The private pack's `data/README.md` defines approval as full payment and partial as an amount below the bill. In all six rows the gold label is `approve` and its payable is below its own billed amount. The engine returned `partial`. Each label cites clause 5.1. The rerun found a room ratio of 1, zero co-pay and no fraud flags in all six. No threshold or claim-specific exception was added.

| Synthetic case | Clause 5.1 deductions from OCR, INR | Gold billed minus gold payable, INR | Engine payable minus gold payable, INR |
| --- | --- | ---: | ---: |
| CLM001 | Attendant diet 400 + gloves 250 | 650 | 0.00 |
| CLM004 | Documentation 250 | 250 | 0.00 |
| CLM006 | Attendant 1,200 | 1,200 | +0.60 |
| CLM007 | Toiletries 400 + attendant diet 600 | 1,000 | 0.00 |
| CLM011 | Telephone 250 | 250 | 0.00 |
| CLM017 | Documentation 1,200 + admission kit 250 + cosmetic charges 600 | 2,050 | 0.00 |

For CLM006 the extracted consumables amount was INR 2,400.60. The line sum exceeded the printed total by INR 0.60, within the INR 1 reconciliation tolerance. CLM007 had a repeated bill page counted once. The pack also labels CLM002 `partial` for clause 5.1 alone. These examples do not establish a general threshold. Ask the organiser how to classify small deductions before changing the rule.

To reproduce privately, compare the per-case output of `evaluate.py` with `total_billed`, `payable_amount` and `policy_clauses` in the supplied labels. Inspect the bill rows in the officer view against [the line-item rules](app/rules.py). No member identities or source documents are needed in this report.

The three field misses were the inconsistent bill total on CLM008, an OCR discrepancy in the printed total on CLM015 and discharge before admission on CLM016. CLM008 and CLM016 were queried with the original document values retained.

## M7 regression measurements

On December 27 the full suite passed 30/30 on Windows and 30/30 inside the locally built Linux Docker image with networking disabled. Starlette emitted a TestClient dependency deprecation warning. Compose configuration validation passed. A separate HTTPS smoke test downloaded a public sample PDF. The browser script passed a syntax check. Officer workflows were tested through the HTTP API.

Run `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`. The original five tests remain. The additional cases below ran with admissions on December 31, 2026 and January 1, 2027, holding discharge on January 2. The common bill has INR 20,000 room rent, 60,000 surgery, 10,000 pharmacy and 1,000 gloves. The daily room charge is INR 10,000. Sum insured is INR 500,000.

| Additional case | Before INR | After INR |
| --- | ---: | ---: |
| Smart, network, explicit day-care | 50,000 | 90,000 |
| Senior, non-network, explicit daycare | 40,000 | 63,000 |
| Smart, age 61, cataract, non-network | 36,000 | 30,000 |
| Family, inpatient, non-network | 58,000 | 49,300 |
| Smart, age 61, network inpatient | 45,000 | 45,000 |

M7 uses admission date. Same-day or explicitly documented day care skips room and proportional deductions. Non-network adds 15 percentage points for either type, with a 30% combined cap. Before the cutoff, admissions use inpatient rules. The example senior case pays 70% of INR 90,000 after the day-care exemption and glove exclusion.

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
| RAG explanation | Completed in original sample run |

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

## Deployment preparation

On Amazon Linux 2023, transfer the source archive and private policy PDFs, then configure `.env` as described in [the runbook](DEPLOYMENT.md). Docker and Compose are already installed. Validate with `bash deploy/claims.sh config --quiet`, then start with `bash deploy/claims.sh up -d --build --wait --wait-timeout 120 claims`. The service binds to loopback. Keep the named volume on upgrades.

For the existing **2 GB Mumbai Lightsail VM**, follow [DEPLOYMENT.md](DEPLOYMENT.md) and use both Compose files. The production image has no Ollama dependency. It runs one worker with a 1,152 MiB memory limit and 1.5 CPUs. The evaluator bypasses all model calls. Officer chat searches local evidence. Policy ranking can use Claude Haiku 5.5 via the India profile only when access and Marketplace credit coverage have been verified and a short-lived token is present. Otherwise the UI displays the applicable policy clauses directly. Both switches default to zero.

The [AWS model card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-haiku-5-5.html) identifies Marketplace billing. Do not assume [promotional credits](https://aws.amazon.com/awscredits/) cover this model. Account-specific access, credits and live inference have not been verified. Use synthetic records only, keep polling URLs private and complete both external smoke tests before sharing the live link.

## Known limitations and interview notes

- One SQLite worker favours simple recovery and ordered duplicate checks. Multiple API workers sharing the same database are unsupported. Progress is available in the officer queue.
- English OCR and regex extraction target the supplied layouts. Diagnosis and procedure indicate waiting-period conditions. Admission is a proxy for illness onset. First policy start represents continuous coverage. Single cataract treatment uses one cap unless bilateral evidence is present. Unclear cases need manual review.
- Bill-page deduplication avoids double counting. The cross-claim index uses hashes and bill numbers, so modified scans may evade detection and unrelated bills may share numbers. A flag is a review signal. Files, evidence and audit history persist until an operator removes them.
- The officer can explain a calculation by following a source page through the line ledger, plan limits, co-pay and the audit event. The same request ID survives retries so the core can recognise repeat submissions. An uncertain response remains pending until reconciled.
- India-only handling depends on approved storage, network paths and service locations. The public sandbox's residency is unverified. See [architecture](ARCHITECTURE.md) before any use of real records.

## AI usage log

- The developer integrated local Qwen and supplied-PDF retrieval for policy explanations during the original build.
- On December 27, OpenAI Codex inspected the existing code, implemented and tested the remaining workflows, compared outcomes against the supplied gold labels and prepared documentation and container files. The gold labels are used only for scoring.
- Local Qwen was exercised on a synthetic M7 example. After the free-form explanation error, the verified excerpt approach was checked against the supplied policy and amendment. The rules engine owns the numbers. Officers own final decisions.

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

## Disclaimer

This application is an insurance claims processing prototype
developed for educational and hackathon purposes.

Calculated amounts and AI-generated explanations are
recommendations based on the implemented rules.

Final insurance claim decisions require appropriate
verification and authorized human approval.

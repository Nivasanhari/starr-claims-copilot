# Starr Health Claims Copilot

## Discovery and scope

The supplied synthetic pack contains 60 claims with uninformative file names, photographed IDs, clinical records and itemised bills. Only 20 claims have outcome labels. The pack, the three policy wordings and the SOAP contract are discovery inputs. No officer interviews or production baseline measurements have been conducted.

The intended user is a claims officer who must reconcile documents, check cover on the admission date, explain deductions and request missing evidence. The highest risks are paying an inconsistent bill, denying a covered treatment and recording a decision twice after a network timeout.

Before a pilot, shadow each of five officers on two historical claims. Ask how they resolve ambiguous diagnoses, report possible fraud, handle several bills for one stay and round amounts. Ask the product owner to resolve the mismatch between the written full-payment definition of approval and six labelled decisions. Confirm which endpoint is authoritative for age at admission, remaining annual cover and prior payments. Measure elapsed receipt-to-decision time separately from active handling time.

## Request and evidence flow

```mermaid
flowchart TD
  E[Flagged evaluator API] --> Q[(SQLite jobs)]
  W[Authenticated officer uploads] --> Q
  Q --> D[Single worker and bounded download]
  D --> O[Page text or Tesseract]
  O --> X[Classify, extract, consolidate with page references]
  S[SOAP GetPolicy] --> R[Rules and fraud checks]
  X --> R
  R --> B[(Results and bill fingerprints)]
  B --> P[Status endpoint]
  B --> H[Officer review and page images]
  L[Policy PDFs and optional clause ranking] --> H
  H --> A[(Local decision, request ID and audit)]
  A --> C[Explicit submission and reconciliation]
  C --> S2[SOAP core]
```

1. FastAPI validates a request and inserts a job before returning a random status URL. Officer uploads use generated paths. SQLite transactions select queued work, record progress and preserve original receipt time. A restart requeues interrupted processing. One process and one worker keep duplicate checks ordered for sequential evaluation. Transient download and OCR errors retry twice. Permanent input failures end in `failed`.
2. Resolve every URL, reject non-public answers and pin a validated address while preserving hostname verification for TLS. Reject redirects, credentials, custom ports and compressed HTTP bodies. Limit input to 12 files, 12 MiB each, 48 MiB per claim, 20 pages per PDF and 20 megapixels per rendered page. Recognise PDF, JPEG and PNG signatures and parse the content. The worker stores generated local names. Terminal jobs discard request URLs.
3. PyMuPDF reads digital text before Tesseract OCR. Classify each page, preserve source coordinates, prefer the bill for money and discharge summary for diagnosis. Skip exact repeated files and identical OCR bill pages within a claim. Compare file, normalised page and bill-number hashes across claim IDs. A repeated number may need hospital-specific verification. Compare names and ages with the policy and check dates and billing totals. The inherited INR 1 reconciliation tolerance absorbs small OCR or rounding differences.
4. GetPolicy supplies first start, age, plan and sum insured. The engine applies clauses 3.1, 3.2 and 5.2, item exclusions and room rules, cataract limits, co-pay and the sum-insured ceiling. The admission date selects M7. A repeated bill across claims or other anomaly yields a query with a provisional estimate when possible. Missing evidence or failed policy lookup routes to review. Zero is the API placeholder for an unavailable estimate. Missing dates use the required inpatient fallback on a query.
5. The officer inspects page images and the item ledger. In local development Qwen can rank clauses. On Lightsail the optional India Bedrock profile orders applicable policy excerpts on demand. If unavailable, the UI shows the verified citations in rule order. The model has no authority to set payouts. The evaluator omits model inference. A required reason, identity and timestamp accompany each local acceptance or override. The database permits one final decision per claim ID.
6. SOAP writes are independently disabled by default. On explicit sync the adapter checks GetPolicy, refreshes short sessions, retries transient faults with backoff and reuses a persisted request ID. A saved reference means subsequent reconciliation checks status without resubmission. Inspect mismatches, pending results and unknown outcomes manually. The local audit is application-level history and is editable by a database administrator.

## Five-officer pilot

| Phase | Owners and scope | Exit criteria |
| --- | --- | --- |
| Preparation | Operations lead, IT and all five officers. Create distinct credentials, confirm permitted data flows and capture a manual baseline on 50 comparable cases. | Training and data-flow review complete, rollback rehearsed. |
| Shadow week | All five replay ten de-identified cases each with writes disabled. Each officer checks a colleague's exceptions. | Every amount traceable to evidence or explicitly marked unavailable. Review every disagreement. |
| Assisted week | Two officers use recommendations, two independently verify them and one rotates as escalation lead. Review all queries and overrides daily. | No unauthorised writes, zero duplicate payments and agreed targets met. |
| Controlled rollout | Rotate roles across five officers. Enable core sync only after sandbox reconciliation sign-off and owner authorisation. | Check each submitted reference daily. Stop on unresolved discrepancies. |

Disable writes and intake on a serious incident. Preserve the audit and pending request IDs, reconcile outstanding core references, then return to the manual queue. Restore an encrypted snapshot only after reconciling external actions.

## Proposed measures

These are pilot targets. Actual synthetic evaluation results are in README.

- Reduce median active handling time by 25% versus the manual baseline. Record start and stop times in the pilot study. The workbench separately reports mean elapsed time from queued to recorded decision.
- Target at least 95% exact field matches and at least 90% decision agreement on a separately reviewed sample. Measure payable mean absolute error and fraction within INR 1. Report the denominator and failed jobs.
- Target 95th-percentile receipt-to-ready under 60 seconds at pilot load and fewer than 2% failed jobs. Monitor queue depth, retries, per-claim infrastructure spend and OCR time.
- Require a reason on every decision, zero duplicate submissions with different IDs, and reconciliation of every external payment. Track query and override rates by reason and independently sample missed anomalies.

## Deployment, India residency and trade-offs

The [deployment runbook](DEPLOYMENT.md) targets one 2 GB Amazon Linux 2023 Lightsail VM in Mumbai with a single claims container and no local model service. The application uses a 1,152 MiB memory limit, 1.5 CPUs, one OCR or preview operation and one inference slot. Only the production override enables a second Tesseract layout pass on an undercounted scanned bill. A replacement must preserve the page type, structured fields and all existing bill rows, add at least one row and reconcile to the printed total. SOAP writes stay disabled. The HTTPS proxy limits intake and protects the officer UI. The status URL acts as a bearer credential.

The deployment defaults to policy-only mode. With explicit confirmation of both access and credit eligibility, Bedrock receives selected policy wording and clause IDs through the Mumbai Converse endpoint for `in.anthropic.claude-haiku-5-5`. AWS routes inference within Mumbai and Hyderabad. The app does not send raw documents, extraction values or officer questions to Bedrock. Cloud chat uses keyword matching. Inference is bounded to one attempt and 96 output tokens per request. The switches are operator confirmations and cannot verify ongoing billing coverage.

Use an India-hosted private VM or on-premises server with an India-based encrypted persistent volume for SQLite, source files, temporary uploads and backups. Keep OCR, inference, secrets, logs, monitoring and disaster recovery in India. Restrict administration to authorised staff. Use TLS at an India-hosted reverse proxy, block direct container ingress, limit body sizes and request rates, disable access logging of bearer URLs, and restrict egress to approved Indian storage, inference and core services. Keep the evaluator isolated from real claims.

The supplied CloudFront sandbox and externally supplied file URLs provide no assurance of India-only processing. Use synthetic data there. The SOAP client sends policy identifiers and, only on explicit submission, decision data including remarks. Officer questions and field labels can reach local Ollama. Treat questions as sensitive and keep the model endpoint inside the approved network. Before live patient use, obtain residency verification for every processor, replace the sandbox with an approved regional service, review retention and deletion with the data owner, enforce an egress allowlist and test deletion and restore. No claim of regulatory compliance is made.

SQLite and Basic authentication simplify a five-person demo. Use managed identity, role-based access, immutable audit storage, per-tenant isolation, sandboxed document parsing and retention automation before production. More workers require a leased queue and transactional shared database. Public demo traffic can exhaust disk or CPU, so enforce quotas, monitoring and expiry at the deployment boundary. OCR regexes can miss new layouts or negated clinical evidence. Uncertain results require source review. The policy snapshot does not give prior utilisation, so the sum insured is only a per-claim upper bound.

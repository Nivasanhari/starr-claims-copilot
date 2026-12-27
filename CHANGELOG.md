# Changelog

## Mumbai Lightsail production verification

- Enabled Qwen2.5 0.5B Instruct via loopback-only Ollama on the 2 GB AWS Mumbai host. The evaluator remains deterministic and the existing claims volume is retained.
- Recorded 32/32 passing regression tests and a successful public evaluator smoke test. A live LLM request took 6.55 seconds and correctly retrieved Clause 4.1.
- Recorded 494.1 MiB minimum available host memory during stress testing and Ollama memory-limit pressure.
- Bedrock remains inactive pending new-account verification. Live SOAP writes remain unverified and disabled.
- The synthetic gold set still has six `approve` labels where the rules return `partial` after Clause 5.1 deductions. See [the evaluation details](README.md#evidence-for-all-six-decision-mismatches) and [AI usage log](README.md#ai-usage-log).

## 2026-12-27 - Final submission fixes

- Fixed Docker application file permissions for the non-root user.
- Improved duplicate bill detection within individual claims.
- Preserved cross-claim duplicate detection.
- Added a regression test for duplicate bill handling.
- Preserved the automated evaluator API contract.

## 2026-12-27 - Mumbai Lightsail deployment preparation

- Replaced the cloud Ollama container with an explicitly gated Bedrock India profile. Both Compose paths now use the same lightweight image. Native development defaults to Bedrock with policy-only fallback.
- Limited container memory, CPU, thread use, previews, OCR and inference concurrency. Added a smaller runtime dependency list and policy-only fallback.
- Checked Linux OCR differences on the supplied synthetic claims. Added parsing guards for malformed age tokens, decimal spacing and diagnosis formatting, plus a gated bill layout recheck. Adjudication rules and evaluator response fields are unchanged.
- Added Amazon Linux 2023 commands for existing Docker and Compose installations, a deployment wrapper, HTTPS validation, model access and credit checks, short-lived token rotation and offline tests.
- Passed 30 tests on Windows and in the capped Linux image. Bedrock access and billing remain unverified.

## 2026-12-27 - M7 integration and submission preparation

- Preserved the 2027-01-01 admission cutoff and all five original regression tests.
- Added explicit "daycare" alongside "day care" and "day-care". Same-day and explicit day care bypass clauses 4.1 and 4.2 from the cutoff. Non-network adds 15 percentage points up to 30% for both claim types.
- Added five before/after comparisons covering explicit terminology, senior cap, age 61, cataract ordering and Family Floater. See README for measured amounts.
- Exposed claim_type through the gated evaluator. Qwen ranks verified excerpts with M7 included for 2027.
- Added SOAP policy lookup, clinical and waiting-period rules, page provenance, asynchronous ingestion, cross-claim checks, officer review, local audit and explicit decision reconciliation.
- Added a reproducible 20-claim evaluation, architecture, environment template and single-worker deployment files.
- Added officer chat with linked evidence. The earlier 22-test suite passed on Windows and in the local Docker image.
- Rechecked all six decision differences against bill lines, clause 5.1 and the pack definitions. Added an India-region deployment runbook and an evaluator smoke test.

## 2026-12-24 - Policy Rules V2 (M7)

### Added
- Admission-date-based policy versioning.
- Day-care claim classification.
- Day-care exemption from room rent deductions.
- Additional 15% non-network hospital co-payment.
- Maximum combined co-payment of 30%.
- Five automated regression test cases.

### Backward Compatibility
Claims admitted before January 1, 2027
continue using the original rules.

### Reason
Implemented the Starr Health M7 change request.

### Testing
5 tests passed, 0 failures.
Execution time: 0.001 seconds.

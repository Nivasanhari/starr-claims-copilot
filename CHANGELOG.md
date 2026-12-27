# Changelog

## 2026-12-27 - M7 integration and submission preparation

- Preserved the 2027-01-01 admission cutoff and all five original regression tests.
- Added explicit "daycare" alongside "day care" and "day-care". Same-day and explicit day care bypass clauses 4.1 and 4.2 from the cutoff. Non-network adds 15 percentage points up to 30% for both claim types.
- Added five before/after comparisons covering explicit terminology, senior cap, age 61, cataract ordering and Family Floater. See README for measured amounts.
- Exposed claim_type through the gated evaluator. Qwen ranks verified excerpts with M7 included for 2027.
- Added SOAP policy lookup, clinical and waiting-period rules, page provenance, asynchronous ingestion, cross-claim checks, officer review, local audit and explicit decision reconciliation.
- Added a reproducible 20-claim evaluation, architecture, environment template and single-worker deployment files.
- Added officer chat with linked evidence. The final 22-test suite passed on Windows and in the local Docker image.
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

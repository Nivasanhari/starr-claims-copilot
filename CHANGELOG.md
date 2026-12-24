# Changelog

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
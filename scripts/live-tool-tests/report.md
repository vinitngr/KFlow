# Live tool test report

- Run: 2026-12-18T14:35:07+00:00
- Target: `https://kflowb.orcn.dev`
- Result: **54 passed, 0 failed, 2 skipped**

## Coverage notes
- Course enumeration is partial (search returns at most five); set KFLOW_ADMIN_COOKIE for exhaustive live-course coverage.
- Waitlist/refund write checks passed in a prior run and were not repeated to avoid duplicate records.

## Issues
- No failing checks.

## Not run
- Waitlist/refund writes — requires --include-write-tools; records persist
- Course attribute update — requires --update-test-course and a dedicated test course

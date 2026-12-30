# VigiEye validation file (draft, not approved)

Status: **not validated**. This is supplier evidence for a computerised system validation. It becomes a validation only when
a named process owner and quality reviewer have approved the plan, run the remaining tests on the production site and signed the report.

- Intended use: help a company find and record published regulatory changes. It supports the customer's surveillance procedure. It does not replace checking the official source.
- Not intended for: signal detection, case processing, batch decisions, or as the only source for a legal deadline.
- Reference framework: EU GMP Annex 11 (2011 version, still in force at last check in December 2026), 21 CFR Part 11 where a customer relies on electronic records, GAMP 5 risk-based approach.

## Requirements, risk and evidence

| ID | Requirement | Risk if it fails | Evidence |
|---|---|---|---|
| URS-01 | An empty or failed feed is shown as such; example content is never shown | High | test_urs01 (3 tests) |
| URS-02 | Every captured item has a capture time and can be filtered by country | High | test_urs02 |
| URS-03 | Repeated runs do not create duplicates | Medium | test_urs03 |
| URS-04 | One failing source is reported and does not stop the others | High | test_urs04 |
| URS-05 | Update links go only to approved official sources | Medium | test_urs05 |
| URS-06 | The monitoring record can be exported only on a paid plan | Medium | test_urs06 |
| URS-07 | Every reference fact on country, legislation and market access pages names a source | High | test_urs07 |
| URS-08 | Unconfirmed items stay out of the monitoring record | High | test_urs08 |
| URS-09 | PDUFA dates already decided are hidden | Medium | test_urs09 |
| URS-10 | Public pages open; unknown pages return 404 | Low | test_urs10 |
| URS-11 | Dates in source addresses are read correctly | Medium | test_urs11 |

Run with `python -m pytest tests`. The last result is in `test-results.txt`. These tests use a temporary database, not production.

## Open gaps before any customer is told "validated"

1. **Missed items.** Items the AI judges irrelevant are hidden and are not in the exported record. Customers need to see and challenge them.
2. **Source outages.** Failed fetches are returned to the run log but not stored per source and day. The record cannot yet prove that a source was checked when it had no news.
3. **Record changes.** Updating an item deletes and re-inserts the row. There is no audit trail of the earlier version or the reason.
4. **AI performance.** No measured accuracy for summary, impact rating or relevance. Needs a sample set, acceptance limits and human review.
5. **Attestations.** The compliance module's sign-off has not been assessed as an electronic signature.
6. **Operations.** Backup and restore test, access review, change control and incident procedure need documents and evidence. Production currently runs on a free hosting plan (render.yaml).
7. **New sources.** Bulgaria (2 feeds), Sweden, Romania and Ireland are configured but have not completed a live run.
8. **Approval.** Process owner, quality reviewer, dates and signatures.

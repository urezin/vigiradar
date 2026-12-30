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
| URS-12 | Items left out by AI or by a fixed filter are visible with how and why, and can be restored with a name and reason | High | test_urs12 (4 tests) |
| URS-13 | Every attempt to read a source is recorded; failed, empty and missed days are not shown as checked | High | test_urs13 (3 tests) |
| URS-14 | The first capture time is kept; every change keeps the old value, reason and author; evidence rows cannot be edited or deleted through the application or ordinary SQL | High | test_urs14 (5 tests) |
| URS-15 | Paid users can export captured items, excluded items, source checks and changes together | High | test_urs15 (3 tests) |

Run with `python -m pytest tests`. Set `TEST_DATABASE_URL` to a throwaway Postgres database to run the same checks on Postgres. The last result is in `test-results.txt`. These tests use a temporary database, not production.

## Open gaps before any customer is told "validated"

1. **Review of excluded items.** The function exists (URS-12). A procedure is needed: who reviews, how often, and how customer requests are answered.
2. **Source checks.** Logging exists (URS-13) and starts on the day it is deployed. Earlier days have no evidence. Nobody is alerted yet when a source fails. The log covers the official feed, not company news, guidelines or the calendar.
3. **Changes.** Logging exists (URS-14) and starts on the day it is deployed. Earlier changes were not recorded. A database owner could still remove the protection, so database access must be controlled. A change on a source's page is not detected unless its title or address changes.
4. **AI performance.** No measured accuracy for summary, impact rating or relevance. Needs a sample set, acceptance limits and human review.
5. **Attestations.** The compliance module's sign-off has not been assessed as an electronic signature.
6. **Operations.** Backup and restore test, access review, change control and incident procedure need documents and evidence. Production currently runs on a free hosting plan (render.yaml).
7. **New sources.** Bulgaria (2 feeds), Sweden, Romania and Ireland are configured but have not completed a live run.
8. **Approval.** Process owner, quality reviewer, dates and signatures.

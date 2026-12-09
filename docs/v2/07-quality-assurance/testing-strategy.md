# Testing Strategy

[Documentation Home](../README.md) › [Index](../INDEX.md) › Quality Assurance › Testing Strategy

| Field | Value |
|---|---|
| **Title** | Testing Strategy |
| **ID** | DOC-07-001 |
| **Status** | Implemented |
| **Audience** | Developers, QA |
| **Last Reviewed** | 2026-12-01 |
| **Source** | CLAUDE.md §9; docs/v1/fms.md §16; docs/v1/test-cases.md |
| **Related Documents** | [Agent Testing Guide](agent-testing-guide.md) · [CI/CD Guide](../08-ci-cd/ci-cd-guide.md) · [Coding Standards](../06-engineering/coding-standards.md) |

---

## Table of contents

1. [Testing principles](#1-testing-principles)
2. [Test types](#2-test-types)
3. [Test file layout](#3-test-file-layout)
4. [Running tests](#4-running-tests)
5. [Golden-month scenario](#5-golden-month-scenario)
6. [What must be tested](#6-what-must-be-tested)
7. [What not to test](#7-what-not-to-test)

---

## 1. Testing principles

From `CLAUDE.md §9`:

1. **`calc/` has unit tests for every function**, including edge cases: rollover, zero sales, tolerance boundaries, rounding.
2. **Each DocType has an integration test** (`IntegrationTestCase`) built on `forecourt/tests/factories.py`. Tests must not depend on data left by another test.
3. **Posting tests assert balances**, not just document counts: till = counted cash, receivables = credit slips, tank stock = dips, ledger totals = report totals.
4. **A bug fix starts with a failing test** that reproduces the bug.
5. **The golden-month scenario must pass** before any release.

---

## 2. Test types

| Type | Location | Purpose | Runs with |
|---|---|---|---|
| **Unit** | `forecourt/tests/test_calc_*.py` | Test `calc/` functions in isolation; no database, no Frappe | `pytest` or `bench run-tests` |
| **Integration** | `forecourt/<module>/doctype/<name>/test_<name>.py` | Test DocType lifecycle (create, validate, submit, cancel); hits the test database | `bench --site test_fms run-tests` |
| **Scenario** | `forecourt/tests/test_shift_scenarios.py` | End-to-end shift close; asserts all balances | `bench --site test_fms run-tests` |
| **Golden month** | `forecourt/tests/test_shift_scenarios.py::TestGoldenMonth` | Full month of shifts, deliveries and corrections; must pass before any release | `bench --site test_fms run-tests` |

---

## 3. Test file layout

```
forecourt/
  tests/
    factories.py              — test data builders (stations, tanks, nozzles, shifts)
    test_shift_scenarios.py   — golden-month and other end-to-end scenarios
    test_calc_meters.py       — unit tests for calc/meters.py
    test_calc_reconciliation.py — unit tests for calc/reconciliation.py
    test_calc_cashier.py      — unit tests for calc/cashier.py
    test_calc_attribution.py  — unit tests for calc/attribution.py
    test_calc_calibration.py  — unit tests for calc/calibration.py
    test_calc_drift.py        — unit tests for calc/drift.py
  forecourt_shift/
    doctype/
      forecourt_shift/
        test_forecourt_shift.py  — shift lifecycle integration test
  wetstock/
    doctype/
      fuel_tank/
        test_fuel_tank.py
  ...
```

---

## 4. Running tests

```bash
# All forecourt tests
bench --site test_fms run-tests --app forecourt

# One DocType
bench --site test_fms run-tests --app forecourt --doctype "Forecourt Shift"

# One module
bench --site test_fms run-tests --app forecourt --module forecourt.tests.test_shift_scenarios

# Lint
pre-commit run --all-files
```

The test site must have `allow_tests = true` in its site config. Do not run destructive tests on the dev site.

---

## 5. Golden-month scenario

Task K01 defines the golden-month scenario:

- One station with two tanks, four nozzles and three cashiers.
- One full month of daily shifts (two per day: day and night).
- One fuel delivery mid-month.
- One credit customer with two invoices.
- One cashier shortage and one excess.
- One tank variance with reason.
- One shift correction.

The scenario asserts:
- All shift balances (expected = accounted for every cashier every shift).
- All tank variances are within tolerance or explained.
- All ERPNext documents are present and balanced.
- All FMS ledger entries sum to the same totals as the ERPNext documents.
- The golden-month report (SHF-07) produces the expected output.

This test must pass on a clean install before any release is tagged.

---

## 6. What must be tested

| Feature | Test type | What to assert |
|---|---|---|
| Meter delta calculation | Unit | Net litres correct for E-cash, E-vol, M-vol, rollover, all-zero |
| Tank reconciliation formula | Unit | Expected closing stock correct for all variance scenarios |
| Cashier expected/accounted formula | Unit | Correct across all payment types, expense types, float, drops |
| Attribution matching | Unit | Exact match, attributed match, unmatched |
| Close gates | Integration | Each gate raises the correct FMS error when the condition is met |
| Atomic shift close | Integration | All documents present after close; none present if any gate fails |
| Posting balances | Integration | Sales Invoice total = sum of cashier expected; Payment Entry total = sum of collections |
| Ledger entries | Integration | Wetstock LE quantity = dip delta; Cashier LE difference = expected − accounted |
| Cancel guards | Integration | Direct cancellation raises FMS-C502; cancellation with flag succeeds |
| Shift correction | Integration | Superseded entries marked; new entries present; native documents amended |

---

## 7. What not to test

- Do not test ERPNext internal behaviour (GL posting, stock ledger). Trust ERPNext.
- Do not mock the database for integration tests. Use `factories.py` and the test site.
- Do not write tests that depend on data from another test. Each test sets up its own state via `factories.py`.


## Desk UI tests

`ui_tests/test_desk_pages.py` drives Chromium through Playwright against a running test site. It is not part of `bench run-tests`. It skips itself unless `FMS_UI_PASSWORD` and a manager login in `FMS_UI_USERS` are set; the file header lists every variable.

It covers:

- The sidebar sections, and that every sidebar link opens.
- Shift Entry links staying in the tab across reload.
- The Overview sections and its Business Figures view.
- Every Shift Entry view (rows or the empty state), and that entry columns and the Add dialog use fields of the child DocType.
- The cursor starting in the first missing reading.
- Saving a meter reading through the server and putting it back (`FMS_UI_WRITE=1`).
- The accountant's read-only access and the Assistant Station Manager's entry access.
- A closed shift being read-only on every screen (`FMS_UI_CLOSED_SHIFT`).
- Station isolation, through `get_shift_workspace` and `frappe.client.get_list`.
- The list indicator and New Shift dialog, the ten form tabs and buttons.
- Tablet and phone layouts.

Use a disposable site. The write test changes one closing reading and puts it back. Run:

```bash
bench --site test_fms serve --port 8011
FMS_UI_PASSWORD=... FMS_UI_USERS=manager=...,assistant=...,accountant=... \
FMS_UI_CLOSED_SHIFT=SH-... python -m unittest discover -s apps/forecourt/ui_tests -v
```

---

| | |
|---|---|
| **Previous** | [Implementation Guide](../06-engineering/implementation-guide.md) |
| **Next** | [Agent Testing Guide](agent-testing-guide.md) |
| **Home** | [Documentation Home](../README.md) |
| **Related** | [CI/CD Guide](../08-ci-cd/ci-cd-guide.md) · [Coding Standards](../06-engineering/coding-standards.md) |

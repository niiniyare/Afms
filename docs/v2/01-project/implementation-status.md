# Implementation Status

[Documentation Home](../README.md) › [Index](../INDEX.md) › Project › Implementation Status

| Field | Value |
|---|---|
| **Title** | AFMS Implementation Status |
| **ID** | DOC-01-004 |
| **Status** | Implemented |
| **Audience** | Project managers, product owners, developers |
| **Last Reviewed** | 2026-12-02 (counts rechecked against TASKS.md checkboxes) |
| **Source** | TASKS.md (checkboxes and Progress table) |
| **Related Documents** | [Known Gaps](known-gaps.md) · [Decision Register](governance/decision-register.md) |

---

## Summary

| Section | Done | Total | Status |
|---|---|---|---|
| A — Environment setup | 9 | 9 | Complete |
| B — App scaffold | 8 | 9 | B01 open (repository protection) |
| C — Masters and settings | 14 | 14 | Complete |
| D — Calculations | 8 | 8 | Complete |
| E — Station movements | 10 | 10 | Complete |
| F — Shift DocType | 18 | 18 | Complete |
| G — Shift Correction | 6 | 6 | Complete |
| H — Reports and workspaces | 11 | 12 | H12 open (Progress table in TASKS.md says 12) |
| I — Permissions and security | 6 | 6 | Complete |
| J — Integrations | 8 | 8 | Complete |
| K — UAT scenarios | 0 | 7 | Not started |
| L — CI/CD pipeline | 0 | 4 | Not started |
| M — Deployment | 0 | 8 | Not started |
| N — Pilot go-live | 0 | 5 | Not started |
| V — Manual UI verification (US-05) | 0 | 12 | UI-V01 to UI-V12 not yet executed |
| R — Reporting framework | 2 | 18 | R01/R02 marked done in the task table; many report folders exist on disk but are not ticked |
| Q — UI/UX (FMS-U tasks) | 11 | 12 | U01–U11 marked done; U12 usability walk-through open |
| S — Non-fuel | 0 | 22 | Proposed; dry stock parked (Q-12, 2026-12-01) |

**Overall (sections A–N): 98 of 142 boxes ticked; section V: 0 of 12.** The TASKS.md Progress table says 100 of 154 (A–N plus V); see [Known Gaps §2](known-gaps.md#2-status-mismatches-in-tasksmd). Sections K, L, M and N (24 tasks) are not ticked.

---

## Detailed section status

### A — Environment (9/9 complete)
All prerequisite setup tasks complete: MariaDB, Python 3.14, Node 24, bench CLI, Frappe v16, ERPNext v16, dev site (`fms.localhost`), test site (`test_fms`), Claude Code and skill package.

### B — App scaffold (8/9)
App scaffolded at repo root (`forecourt/`). Pre-commit configured (ruff, eslint, prettier). Test scaffolding with `factories.py`. Architecture review passed.
- **Open:** FMS-B01 (protect the app repository) — may require GitHub branch protection settings.

### C — Masters and settings (14/14 complete)
All master DocTypes built: Forecourt Settings, Forecourt Company Settings, Station Group (tree), Station (with accounting dimension), Variance Reason, Expense Type, Own Use Purpose, Payment Provider, Custom fields (Item/Employee/Customer), Fuel Tank, Island, Pump, Nozzle, Tank Calibration Chart, Customer Vehicle, Forecourt Shift Template.

### D — Calculations (8/8 complete)
Pure Python calculation modules in `forecourt/calc/`: calibration interpolation, meter deltas/rollover/basis, meter drift, tank reconciliation and tolerances, cashier balance, payment attribution. Property tests for the calculation core.

### E — Station movements (10/10 complete)
GRN delivery dips on Purchase Receipt, delivery shortage recording, Fuel Own Use stock entry type, Tank Dip (spot dip), Tank Transfer, Meter Change, Fuel Price Change, end-to-end station movement tests.

### F — Shift DocType (18/18 complete)
Forecourt Shift and all child tables: ShiftMeterReading, ShiftTankDip, ShiftCashier, ShiftCollection, ShiftCreditSale, ShiftItemSale, ShiftPrice, ShiftResolution, ShiftCashCount. Shift creation pre-fill, live calculations, meter modes and drift, tank dips, own-use pull-in, price segments, credit sales, POS pull-in, approval workflow, notifications. All verified to task spec.

### G — Shift Correction (6/6 complete)
Shift Correction DocType and director-approval workflow (G01), native document corrections (G02), meter reading corrections (G03), dip, cashier and reclassification corrections (G04), whole-shift cancellation as an exception (G05), correction tests (G06). Close gates, posting, ledgers and background close are section F tasks F12–F16.

### H — Reports batch 1 (11/12)
22 reports across all operational domains. Number cards, dashboard charts, workspaces. FMS Health report with daily email scheduler.
- **Open:** FMS-H12 (query performance check for heavy reports).

### I — Permissions (6/6 complete)
Role permissions on all DocTypes, Station and Station Group User Permissions, shift approval workflow fixture, approval notifications, permission tests, security review.

### J — Integrations (8/8 complete)
Payment Import Batch (Phase 1), Integration Inbox, Payment Feed Entry and shift matching, first mobile money adapter, bank statement import and reconciliation setup, first fiscal adapter (eTIMS), integration tests with mocked providers.

### K — UAT (0/7 not started)
Golden-month scenario (K01), shift close timing test (K02), tablet/small-screen check (K03), code validation pass (K04), user guides (K05), UAT with owner (K06), UAT fixes (K07). Prerequisite: production deployment.

### L — CI/CD (0/4 not started)
GitHub Actions test workflow (L01), lint and security checks in CI (L02), release process (L03), migration and patch discipline (L04).

### M — Deployment (0/8 not started)
Hosting model choice (M01), staging server (M02), production server (M03), backups and restore drill (M04), monitoring and alerts (M05), performance settings (M06), deployment pipeline (M07), upgrade policy (M08).

### N — Pilot (0/5 not started)
Pilot station master data (N01), parallel run (N02), pilot fixes (N03), go-live (N04), rollout playbook (N05). Prerequisite: M-series complete, K06 UAT passed.

### R — Reporting framework (2 done, R04/R05 code exists)
- **R01** (audit of 22 built reports): Done
- **R02** (shared framework: `forecourt/reports/common.py` + `report_filters.js`): Done
- **R03** (migrate built reports onto framework): Open
- **R04** (shift and cash new reports): report folders exist in `forecourt/forecourt_shift/report/` and `forecourt/forecourt_finance/report/`; task not ticked, Verify steps not recorded
- **R05** (meters and wetstock new reports): report folders exist in `forecourt/wetstock/report/`; task not ticked, Verify steps not recorded
- **R06–R18**: Open

### Q — UI/UX improvements, FMS-U tasks (11/12)
Gap audit (U01), Forecourt workspace (U02), tab renames (U03), grid standards (U04), New Shift dialog (U05), close readiness panel (U06), Close Shift primary action (U07), new and extended reports (U08), workspaces (U09), error wrapper (U10), permissions (U11). U09 notes that the owner still has to verify workspaces in the browser. U12 (usability walk-through) is open.

### S — Non-fuel (0 of 22, proposed)
Tasks FMS-S01 to FMS-S22 are proposed. Dry stock is parked by Q-12 (confirmed 2026-12-01: non-fuel POS item sales are excluded from shift totals in the MVP; services use the native Sales Invoice flow). Q-12 is implemented in code on `main` @ `9f9ff55` (no POS item pull; FMS-S126 guard), not yet verified by UAT ([Known Gaps](known-gaps.md) G-03). Design source: [docs/v1/fms-nonfuel.md](../../v1/fms-nonfuel.md).

---

## Known gaps

Gaps and mismatches are tracked, with evidence, in [Known Gaps](known-gaps.md).

---

| | |
|---|---|
| **Previous** | [Open Decisions](governance/open-decisions.md) |
| **Next** | [Known Gaps](known-gaps.md) |
| **Home** | [Documentation Home](../README.md) |
| **Related** | [Known Gaps](known-gaps.md) |

# Implementation Status

| Field | Value |
|---|---|
| **Title** | AFMS Implementation Status |
| **ID** | DOC-01-004 |
| **Status** | Implemented |
| **Audience** | Project managers, product owners, developers |
| **Last Reviewed** | 2026-12-01 |
| **Source** | TASKS.md; audit 2026-12-01 |
| **Related Documents** | [Known Gaps](../15-project-tracking/known-gaps.md) · [Decision Register](governance/decision-register.md) |

---

## Summary

| Section | Done | Total | Status |
|---|---|---|---|
| A — Environment setup | 9 | 9 | Complete |
| B — App scaffold | 7 | 8 | Complete (B01 not started — repo protection) |
| C — Masters and settings | 14 | 14 | Complete |
| D — Calculations | 8 | 8 | Complete |
| E — Station movements | 10 | 10 | Complete |
| F — Shift DocType | 15 | 15 | Complete |
| G — Shift close and posting | 6 | 6 | Complete |
| H — Reports batch 1 | 11 | 12 | H12 (query performance check) open |
| I — Permissions and security | 6 | 6 | Complete |
| J — Integrations | 8 | 8 | Complete |
| K — UAT scenarios | 0 | 7 | Not started |
| L — CI/CD pipeline | 0 | 4 | Not started |
| M — Deployment | 0 | 8 | Not started |
| N — Pilot go-live | 0 | 5 | Not started |
| R — Reporting framework | 2 | 18 | R01/R02 done; R04/R05 code exists (see note) |
| U — UX improvements | 8 | 8 | Complete (U01–U08) |
| S — Non-fuel | 0 | TBD | Proposed — awaiting owner acceptance |

**Overall: 104 tasks complete, 37 open (of which 25 are K–N series not yet scheduled).**

---

## Detailed section status

### A — Environment (9/9 complete)
All prerequisite setup tasks complete: MariaDB, Python 3.14, Node 24, bench CLI, Frappe v16, ERPNext v16, dev site (`fms.localhost`), test site (`test_fms`), Claude Code and skill package.

### B — App scaffold (7/8)
App scaffolded at repo root (`forecourt/`). Pre-commit configured (ruff, eslint, prettier). Test scaffolding with `factories.py`. Architecture review passed.
- **Open:** FMS-B01 (protect the app repository) — may require GitHub branch protection settings.

### C — Masters and settings (14/14 complete)
All master DocTypes built: Forecourt Settings, Forecourt Company Settings, Station Group (tree), Station (with accounting dimension), Variance Reason, Expense Type, Own Use Purpose, Payment Provider, Custom fields (Item/Employee/Customer), Fuel Tank, Island, Pump, Nozzle, Tank Calibration Chart, Customer Vehicle, Forecourt Shift Template.

### D — Calculations (8/8 complete)
Pure Python calculation modules in `forecourt/calc/`: calibration interpolation, meter deltas/rollover/basis, meter drift, tank reconciliation and tolerances, cashier balance, payment attribution. Property tests for the calculation core.

### E — Station movements (10/10 complete)
GRN delivery dips on Purchase Receipt, delivery shortage recording, Fuel Own Use stock entry type, Tank Dip (spot dip), Tank Transfer, Meter Change, Fuel Price Change, end-to-end station movement tests.

### F — Shift DocType (15/15 complete)
Forecourt Shift and all child tables: ShiftMeterReading, ShiftTankDip, ShiftCashier, ShiftCollection, ShiftCreditSale, ShiftItemSale, ShiftPrice, ShiftResolution, ShiftCashCount. Shift creation pre-fill, live calculations, meter modes and drift, tank dips, own-use pull-in, price segments, credit sales, POS pull-in, approval workflow, notifications. All verified to task spec.

### G — Shift close and posting (6/6 complete)
Shift close gate (`before_submit`), atomic posting of Sales Invoices, Payment Entries, Journal Entries, Stock Reconciliations, all four FMS ledgers (Wetstock, Nozzle, Sales, Cashier). Cancel guards on shift-generated documents. Golden-month scenario infrastructure (FMS-K01 uses this).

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
- **R04** (shift and cash new reports): **Code exists** in `forecourt/forecourt_shift/report/` and `forecourt/forecourt_finance/report/` — TASKS.md row not yet marked done
- **R05** (meters and wetstock new reports): **Code exists** in `forecourt/wetstock/report/` — TASKS.md row not yet marked done
- **R06–R18**: Open

### U — UX improvements (8/8 complete)
Gap audit (U01), Forecourt workspace redesign (U02), tab renames (U03), grid standards (U04), New Shift dialog (U05), close readiness panel (U06), Close Shift primary action (U07), 5 new reports + 2 extended reports (U08). All verified.

### S — Non-fuel (0 tasks, proposed)
All FMS-Q series tasks are proposed, pending formal owner acceptance of [docs/v1/fms-nonfuel.md](../v1/fms-nonfuel.md).

---

## Known gaps from the 2026-12-01 audit

| Gap | Priority | Detail |
|---|---|---|
| Dry Stock Ledger Entry not built | P1 | D51 decided 2026-11-06; no DocType, no code |
| Station Stock Location not built | P1 | D52 decided 2026-11-06; no DocType, no code |
| Purchase Receipt cancel guard missing | P1 | Architecture rule 7: all shift-generated documents must refuse direct cancellation |
| R04/R05 TASKS.md rows not marked done | P2 | Code exists and passes CI |
| Duplicate report files | P2 | `leak_indicator/` and `leak_loss_indicators/`; `water_in_tank/` and `water_in_tanks/`; `inventory_value/` and `wetstock_valuation/` |
| CHANGELOG.md stale | P2 | No entry since v0.1.0 (2026-10-27) |

See [Known Gaps](../15-project-tracking/known-gaps.md) for the full remediation backlog.

---

| | |
|---|---|
| **Previous** | [Open Decisions](governance/open-decisions.md) |
| **Home** | [Documentation Home](../README.md) |
| **Related** | [Known Gaps](../15-project-tracking/known-gaps.md) |

# Scope and Roadmap

[Documentation Home](../README.md) › [Index](../INDEX.md) › Product › Scope and Roadmap

| Field | Value |
|---|---|
| **Title** | AFMS Scope and Roadmap |
| **ID** | DOC-02-002 |
| **Status** | Implemented |
| **Audience** | Stakeholders, project managers, product owners |
| **Last Reviewed** | 2026-12-01 |
| **Source** | docs/v1/fms.md §18; docs/v1/fms-nonfuel.md §4; TASKS.md |

---

## Table of contents

1. [Phased roadmap](#1-phased-roadmap)
2. [Current pilot readiness requirements](#2-current-pilot-readiness-requirements)
3. [Deferred scope](#3-deferred-scope)

---

## 1. Phased roadmap

### Phase 0 — Setup and masters (complete)

Environment, bench, Frappe/ERPNext installation, all master DocTypes (Station, Fuel Tank, Pump, Nozzle, Calibration Charts, Shift Templates, Payment Providers), roles and permissions.

### Phase 1 — Shift close core (complete)

Forecourt Shift DocType, shift creation pre-fill (meters, dips, prices, roster), shift close gate, atomic posting (Sales Invoices, Payment Entries, Journal Entries, Stock Reconciliations, four FMS ledgers), approval workflow, shift correction.

### Phase 2 — Finance and reports (complete)

Cashier accountability (expected/accounted formula, all payment types), bank statement import, payment attribution, exception register, 60+ Script Reports, workspaces and dashboards.

### Phase 3 — Integrations (complete)

Mobile money adapter (Payment Feed Entry via Integration Inbox), fiscal adapter (eTIMS), payment import batch, integration Inbox, first fiscal adapter.

### Phase 3.5 — UX improvements (complete)

Forecourt workspace redesign, New Shift dialog, Close Shift primary action with readiness panel, grid standards, new reports (R04/R05 batches: shift/cash + meters/wetstock reports).

### Phase 4 — Mode B: app and API (Proposed)

PDQ/POS app on Android payment terminals (Sunmi, PAX, Telpo), REST API endpoints for per-sale posting (`sale.post`, `pump.unpaid`, `payment.stk_push`), FCC Transaction log DocType, real-time fiscal receipt delivery, offline queue. Requires confirmation of D53–D62.

### Phase 5 — Mode B: controller integration (Proposed)

Pump controller (FCC) HTTPS upload integration, ATG (tank gauge) integration, edge bridge for controllers that cannot connect to the cloud directly. Requires Phase 4 and confirmed controller procurement.

### Phase 6 — Non-fuel module (Proposed)

Dry stock count management (Mode A), Services module (car wash, tyre work), LPG cylinder exchange, Dry Stock Ledger Entry (D51 decided but not yet built). Requires formal owner acceptance of [docs/v1/fms-nonfuel.md](../../v1/fms-nonfuel.md).

---

## 2. Current pilot readiness requirements

Before going live at the first pilot station, the following must be completed:

| Requirement | Task | Status |
|---|---|---|
| Remaining report migrations (R03) | FMS-R03 | Open |
| Golden-month scenario passes | FMS-K01 | Not started |
| Shift close timing test | FMS-K02 | Not started |
| Tablet / small-screen check | FMS-K03 | Not started |
| Code validation pass | FMS-K04 | Not started |
| User guides written | FMS-K05 | Not started |
| UAT with owner | FMS-K06 | Not started |
| UAT fixes | FMS-K07 | Not started |
| GitHub Actions CI pipeline | FMS-L01–L04 | Not started |
| Staging server | FMS-M02 | Not started (D1 open) |
| Production server | FMS-M03 | Not started (D1 open) |
| Backups and restore drill | FMS-M04 | Not started |
| Deployment decision (D1) | — | **Owner sign-off required** |

---

## 3. Deferred scope

The following are explicitly outside the current build scope:

| Feature | Reason deferred | Resumption trigger |
|---|---|---|
| Non-fuel / dry stock module | Decisions D38–D62 not confirmed | Owner confirms fms-nonfuel.md |
| Services module (car wash, tyre) | Same as above | Same |
| LPG cylinder exchange | Same | Same |
| Mode B (PDQ/POS app) | Requires Phase 3 stable + hardware procurement + D53 | — |
| Loyalty, promotions, commissions | No formal design decision | Owner initiates |
| HRMS salary deduction shortages | D2 not decided | Owner decides D2 |
| Forecourt Incident DocType | Needs owner approval (catalogue 8.7) | Owner confirms |
| Advanced batch/serial tracking on dry stock | Proposed in fms-nonfuel.md | Non-fuel acceptance |

---

| | |
|---|---|
| **Previous** | [Product Overview](product-overview.md) |
| **Next** | [Glossary](glossary.md) |
| **Home** | [Documentation Home](../README.md) |

# Architecture Overview

[Documentation Home](../README.md) › [Index](../INDEX.md) › Architecture › Architecture Overview

| Field | Value |
|---|---|
| **Title** | Architecture Overview |
| **ID** | DOC-04-001 |
| **Status** | Implemented |
| **Audience** | Developers, architects |
| **Last Reviewed** | 2026-12-01 |
| **Source** | CLAUDE.md §3–§5; forecourt/hooks.py |
| **Related Documents** | [Data Model](data-model.md) · [Security and Permissions](security-and-permissions.md) · [Business Rules](../03-domain/business-rules.md) |

---

## Table of contents

1. [Technology stack](#1-technology-stack)
2. [Module structure](#2-module-structure)
3. [Layer diagram](#3-layer-diagram)
4. [Pure calculation layer](#4-pure-calculation-layer)
5. [Posting layer](#5-posting-layer)
6. [Corrections layer](#6-corrections-layer)
7. [Atomic close principle](#7-atomic-close-principle)
8. [Append-only ledgers](#8-append-only-ledgers)
9. [Cancel guards](#9-cancel-guards)

---

## 1. Technology stack

| Component | Version / Requirement |
|---|---|
| Frappe Framework | v16 (version-16 branch) |
| ERPNext | v16 (version-16 branch) |
| HRMS | v16, optional (salary deductions — open decision D2) |
| Python | 3.14+ |
| Node.js | 24+ |
| Database | MariaDB (required by Frappe v16) |
| Dev site | `fms.localhost` |
| Test site | `test_fms` |

AFMS is the `forecourt` app — a standard Frappe custom app that extends ERPNext using fixtures, `doc_events` hooks, and `has_permission` hooks. It never modifies ERPNext source code (architecture rule 1).

---

## 2. Module structure

The app is split into five modules, each owning its own DocTypes, reports and workspace:

| Module | Directory | Responsibility |
|---|---|---|
| Forecourt Setup | `forecourt/forecourt_setup/` | Masters: Station, Fuel Tank, Pump, Nozzle, Island, Forecourt Shift Template, Forecourt Company Settings, Fuel Price Change |
| Wetstock | `forecourt/wetstock/` | GRN delivery dip validation, Wetstock Ledger Entry, own use and tank transfer hooks |
| Forecourt Shift | `forecourt/forecourt_shift/` | Forecourt Shift DocType, shift create/close/readiness, cancel guards, price change hooks |
| Forecourt Finance | `forecourt/forecourt_finance/` | Cashier finance DocTypes, clearing account reports |
| Forecourt Integrations | `forecourt/forecourt_integrations/` | Payment Feed Entry, integration inbox processor, payment and fiscal adapters |
| **Forecourt Services** *(proposed)* | `forecourt/forecourt_services/` | Non-fuel inventory (Mode A/B), service job sheet (decision D52, 2026-11-06) |

Shared code lives at the app root:

| Path | Purpose |
|---|---|
| `forecourt/calc/` | Pure arithmetic — no `frappe` imports |
| `forecourt/posting/` | Builds ERPNext documents |
| `forecourt/corrections/` | Corrects closed shifts |
| `forecourt/hooks.py` | Wires all doc_events, fixtures, permissions |
| `forecourt/errors.py` | All FMS error codes and messages |
| `forecourt/permissions.py` | `has_permission` and `permission_query_conditions` helpers |
| `forecourt/api/` | Whitelisted endpoints |
| `forecourt/setup/` | Install helpers (walk-in customer, default accounts) |

---

## 3. Layer diagram

```mermaid
flowchart TD
    A["Browser / Frappe Desk\n(forms, list views, reports, workspaces)"]
    B["Frappe Client Scripts\n(form JS in forecourt_shift/doctype/)"]
    C["Whitelisted API\n(forecourt/api/)"]
    D["Frappe doc_events & hooks\n(forecourt/hooks.py)"]
    E["Shift Close Orchestrator\n(forecourt_shift/close.py)"]
    F["Posting Layer\n(forecourt/posting/)\njournals · ledgers · payments · sales · stock"]
    G["Pure Calculation Layer\n(forecourt/calc/)\nno frappe imports"]
    H["ERPNext Native Documents\nSales Invoice · Payment Entry\nJournal Entry · Stock Reconciliation\nStock Entry · Purchase Receipt"]
    I["FMS Ledger Entries\nWetstock · Nozzle · Sales · Cashier"]
    J["MariaDB\n(GL entries, stock ledger, custom tables)"]

    A --> B
    A --> C
    B --> D
    C --> D
    D --> E
    E --> G
    E --> F
    F --> G
    F --> H
    F --> I
    H --> J
    I --> J
```

The key constraint is that `calc/` has no `frappe` imports and can run offline in unit tests. `posting/` calls `calc/` for all arithmetic, then writes ERPNext documents.

---

## 4. Pure calculation layer

**Directory:** `forecourt/calc/`

| File | Responsibility |
|---|---|
| `calibration.py` | Convert dip depth (mm) to litres via Tank Calibration Chart |
| `meters.py` | Compute net litres per nozzle from E-cash / E-vol / M-vol readings; handle rollover |
| `drift.py` | Compute drift between meters on the same nozzle |
| `reconciliation.py` | Tank reconciliation formula: opening + GRNs − sales − own use ± transfers = expected closing |
| `cashier.py` | Cashier expected/accounted formula |
| `attribution.py` | Match mobile money and card payments to cashiers (Exact / Attributed) |

**Rules:**
- Zero `frappe` imports in any `calc/` file.
- Every function has unit tests in `forecourt/tests/`.
- Controllers and posting code call `calc/`; they never re-implement formulas.

---

## 5. Posting layer

**Directory:** `forecourt/posting/`

| File | Documents it builds |
|---|---|
| `sales.py` | Sales Invoice per credit customer; walk-in Sales Invoice |
| `payments.py` | Payment Entry per mobile money transaction; Payment Entry per card batch; Cash Payment Entry |
| `journals.py` | Journal Entry for expenses, cashier shortages and excesses |
| `stock.py` | Stock Reconciliation for tank variance |
| `ledgers.py` | All five FMS Ledger Entry types |

**Rules:**
- One function per generated document type.
- No posting logic outside `posting/` (not in controllers, hooks or reports).
- Uses `ignore_permissions` only here (system-generated documents on behalf of the shift).
- Never calls `frappe.db.commit()`.

---

## 6. Corrections layer

**Directory:** `forecourt/corrections/`

| File | Covers |
|---|---|
| `cashier.py` | Corrections to cashier collections and credit slips |
| `dip.py` | Corrections to tank dip readings |
| `meter.py` | Corrections to nozzle meter readings |
| `native.py` | Cancels and re-posts ERPNext documents (sets `frappe.flags.fms_correction`) |
| `reclassify.py` | Reclassifies a resolution type on a closed shift |
| `whole_shift.py` | Orchestrates a full shift correction |

A correction cancels the specific ERPNext documents affected and posts amended versions. Original FMS Ledger Entries are marked `superseded_by`; new rows are written. The Shift Correction DocType requires director approval before any correction code runs.

---

## 7. Atomic close principle

The entire shift close posts in one database transaction (or one background job transaction for large shifts):

1. All gates run in `before_submit` via `forecourt_shift/readiness.py`.
2. If every gate passes, `close.py` calls `posting/` functions in order (see [Shift Operations § What posts at close](../03-domain/shift-operations.md#5-what-posts-at-close)).
3. If any post fails, the transaction rolls back — no partial state is committed.
4. `frappe.db.commit()` is never called in controllers, hooks or posting code. Frappe v16 forbids commits in document hooks.

---

## 8. Append-only ledgers

The five FMS Ledger Entry DocTypes (Wetstock, Nozzle, Sales, Cashier, Dry Stock) are append-only:

| Operation | Mechanism |
|---|---|
| Write | `posting/ledgers.py` only (and correction code) |
| Cancellation | Sets `is_cancelled = 1` on the row; original row preserved |
| Correction | Sets `superseded_by = <new entry name>` on the old row; writes a new row |
| Edit | Never — no direct edits to ledger rows |

This makes ledger entries the tamper-evident audit log. Any change leaves a traceable chain.

---

## 9. Cancel guards

Cancel guards prevent direct cancellation of ERPNext documents generated by a closed shift. They are wired via `doc_events` in `hooks.py`:

| Document | Guard wired |
|---|---|
| Sales Invoice | Yes |
| Payment Entry | Yes |
| Delivery Note | Yes |
| Journal Entry | Yes |
| Stock Reconciliation | Yes |
| Purchase Receipt | **No — audit gap REM-01** |

When correction code needs to cancel a document, it sets `frappe.flags.fms_correction = True` before cancelling. The guard allows the cancellation only when this flag is set (error FMS-C502 otherwise).

---

| | |
|---|---|
| **Previous** | [Business Rules and Architecture Constraints](../03-domain/business-rules.md) |
| **Next** | [Data Model](data-model.md) |
| **Home** | [Documentation Home](../README.md) |
| **Related** | [Data Model](data-model.md) · [Security and Permissions](security-and-permissions.md) · [Business Rules](../03-domain/business-rules.md) |

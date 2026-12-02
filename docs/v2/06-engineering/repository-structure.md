# Repository Structure

[Documentation Home](../README.md) › [Index](../INDEX.md) › Engineering › Repository Structure

| Field | Value |
|---|---|
| **Title** | Repository Structure |
| **ID** | DOC-06-002 |
| **Status** | Implemented |
| **Audience** | Developers |
| **Last Reviewed** | 2026-12-01 |
| **Source** | forecourt/ (filesystem); CLAUDE.md §2–§4 |
| **Related Documents** | [Development Setup](development-setup.md) · [Architecture Overview](../04-architecture/architecture-overview.md) · [DocType Catalogue](../05-functional-specifications/doctype-catalogue.md) |

---

## Table of contents

1. [Repository overview](#1-repository-overview)
2. [App-level files](#2-app-level-files)
3. [Shared code](#3-shared-code)
4. [Module structure](#4-module-structure)
5. [Tests layout](#5-tests-layout)
6. [Fixtures](#6-fixtures)
7. [Patches](#7-patches)

---

## 1. Repository overview

The `forecourt` app repo root is at `/home/niini/afms/forecourt/` (in-place inside the bench). It is also the working directory for this project.

```
forecourt/
  __init__.py           — app metadata (version)
  hooks.py              — app wiring: doc_events, fixtures, permissions, scheduler
  errors.py             — all FMS error codes and messages
  permissions.py        — has_permission and permission_query_conditions
  boot.py               — boot data injected into the Frappe client
  notifications.py      — Frappe notification definitions
  install.py            — bench install hook (called on new-site install)
  modules.txt           — list of modules
  patches.txt           — ordered list of migration patches
  pyproject.toml        — Python project metadata

  calc/                 — pure Python arithmetic (no frappe imports)
  posting/              — builds ERPNext documents at shift close
  corrections/          — corrects closed shifts
  setup/                — install helpers (walk-in customer, default accounts)
  api/                  — whitelisted API endpoints
  fixtures/             — exported Frappe fixtures (JSON)
  patches/              — Python patch scripts
  tests/                — integration and unit tests
  public/               — static assets (JS, CSS)

  forecourt_setup/      — Forecourt Setup module
  forecourt_shift/      — Forecourt Shift module
  forecourt_finance/    — Forecourt Finance module
  forecourt_integrations/ — Forecourt Integrations module
  wetstock/             — Wetstock module
```

---

## 2. App-level files

| File | Purpose |
|---|---|
| `hooks.py` | The central wiring file. Registers `doc_events`, fixtures, `permission_query_conditions`, `has_permission`, scheduler events, app info. Read this file first when debugging unexplained behaviour. |
| `errors.py` | All FMS error codes (`FMS-S101` to `FMS-M630`). Every `FMSValidationError` raised anywhere in the app comes from here. Add new codes here AND in the error catalogue in `docs/v1/fms.md §15.3`. |
| `permissions.py` | Station-scoped permission helpers called by `hooks.py`. |
| `install.py` | Runs on `bench --site ... install-app forecourt`. Creates walk-in customer, tank warehouses, default accounts. |

---

## 3. Shared code

| Directory | Contents | Rule |
|---|---|---|
| `calc/` | `calibration.py`, `meters.py`, `drift.py`, `reconciliation.py`, `cashier.py`, `attribution.py` | Zero `frappe` imports. Every function has unit tests. |
| `posting/` | `journals.py`, `ledgers.py`, `payments.py`, `sales.py`, `stock.py` | One function per generated document type. Uses `ignore_permissions`. Never calls `frappe.db.commit()`. |
| `corrections/` | `cashier.py`, `dip.py`, `meter.py`, `native.py`, `reclassify.py`, `whole_shift.py` | Sets `frappe.flags.fms_correction` before cancelling documents. Uses `ignore_permissions`. |
| `api/` | Whitelisted endpoint functions | Decorated with `@frappe.whitelist()`. Input validation at this boundary. |
| `setup/` | `accounts.py`, `customer.py`, etc. | Uses `ignore_permissions` for system-created masters. |

---

## 4. Module structure

Each module follows the standard Frappe module layout:

```
<module>/
  __init__.py
  doctype/
    <doctype_name>/
      <doctype_name>.json     — DocType definition
      <doctype_name>.py       — Python controller
      <doctype_name>.js       — Form client script
      test_<doctype_name>.py  — Integration test
  report/
    <report_name>/
      <report_name>.json
      <report_name>.py
      <report_name>.js
  workspace/
    <workspace_name>/
      <workspace_name>.json
  <module_specific>.py        — e.g. close.py, create.py, grn_hooks.py
```

Key module-specific files:

| File | Module | Purpose |
|---|---|---|
| `forecourt_shift/close.py` | Forecourt Shift | Orchestrates atomic shift close |
| `forecourt_shift/create.py` | Forecourt Shift | Pre-fills a new shift from template |
| `forecourt_shift/readiness.py` | Forecourt Shift | Runs all `before_submit` gates |
| `forecourt_shift/cancel_guards.py` | Forecourt Shift | Cancel guards on ERPNext documents |
| `forecourt_shift/price_hooks.py` | Forecourt Shift | Handles Fuel Price Change events |
| `wetstock/grn_hooks.py` | Wetstock | Hooks on Purchase Receipt submit/cancel |
| `wetstock/delivery_shortage.py` | Wetstock | GRN delivery dip validation |
| `wetstock/stock_entry_hooks.py` | Wetstock | Hooks on Stock Entry (own use, transfers) |
| `forecourt_integrations/inbox_processor.py` | Integrations | Processes raw integration payloads |
| `forecourt_integrations/feed_matcher.py` | Integrations | Matches Payment Feed Entries to cashiers |

---

## 5. Tests layout

```
tests/
  factories.py            — test data builders (integration tests use these)
  test_shift_scenarios.py — golden-month scenario (must pass before any release)
  test_calc_*.py          — unit tests for calc/ functions
  test_*.py               — integration tests per DocType
```

Rules (from `CLAUDE.md §9`):
- Every `calc/` function has unit tests covering edge cases (rollover, zero sales, tolerance boundaries, rounding).
- Each DocType has an integration test built on `factories.py`. Tests must not depend on data left by another test.
- Posting tests assert balances (till = counted cash, receivables = credit slips, tank stock = dips).
- A bug fix starts with a failing test.

---

## 6. Fixtures

```
fixtures/
  Custom Field-*.json     — custom fields on ERPNext DocTypes (fms_ prefix)
  Property Setter-*.json  — DocType property overrides
  Role-*.json             — FMS roles
  Workflow-*.json         — approval workflows
  Workflow State-*.json
  Workflow Action-*.json
```

Export fixtures after changing custom fields, roles, or workflows:

```bash
bench --site fms.localhost export-fixtures --app forecourt
```

Fixtures are filtered by FMS module so other apps' custom fields are not accidentally overwritten.

---

## 7. Patches

```
patches.txt             — ordered list (one patch module per line)
patches/
  v0_0/
    <patch_name>.py     — migration script
```

Each patch is a Python module with an `execute()` function. Patches run once per site during `bench migrate`. Add new patches to `patches.txt` and to `patches/v<major>_<minor>/`.

---

| | |
|---|---|
| **Previous** | [Development Setup](development-setup.md) |
| **Next** | [Coding Standards](coding-standards.md) |
| **Home** | [Documentation Home](../README.md) |
| **Related** | [Architecture Overview](../04-architecture/architecture-overview.md) · [DocType Catalogue](../05-functional-specifications/doctype-catalogue.md) |

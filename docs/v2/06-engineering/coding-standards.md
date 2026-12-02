# Coding Standards

[Documentation Home](../README.md) › [Index](../INDEX.md) › Engineering › Coding Standards

| Field | Value |
|---|---|
| **Title** | Coding Standards |
| **ID** | DOC-06-003 |
| **Status** | Implemented |
| **Audience** | Developers, AI coding agents |
| **Last Reviewed** | 2026-12-01 |
| **Source** | CLAUDE.md §5–§6; docs/v1/fms.md §15 |
| **Related Documents** | [Architecture Overview](../04-architecture/architecture-overview.md) · [Business Rules](../03-domain/business-rules.md) · [Implementation Guide](implementation-guide.md) |

---

## Table of contents

1. [Architecture rules](#1-architecture-rules)
2. [Python conventions](#2-python-conventions)
3. [JavaScript conventions](#3-javascript-conventions)
4. [Database and queries](#4-database-and-queries)
5. [Error handling](#5-error-handling)
6. [Naming](#6-naming)
7. [Testing requirements](#7-testing-requirements)
8. [What never to do](#8-what-never-to-do)

---

## 1. Architecture rules

These are non-negotiable. Full rationale in [Business Rules](../03-domain/business-rules.md#1-non-negotiable-architecture-rules).

| Rule | Requirement |
|---|---|
| No core overrides | Never `override_doctype_class`, `extend_doctype_class`, or patch ERPNext files |
| Standard documents | Every money/stock movement is a native ERPNext document |
| Pure calculations | All arithmetic in `calc/` with zero `frappe` imports |
| One place for posting | Native documents built only in `posting/`; corrections in `corrections/` |
| Atomic close | Never `frappe.db.commit()` in controllers, hooks or posting code |
| Append-only ledgers | Ledger rows written only by `posting/ledgers.py`; never edited directly |
| Closed shifts corrected | All changes go through Shift Correction; generated documents refuse direct cancel |
| Variance cleared before close | No "close anyway"; gates raise coded errors from `errors.py` |

---

## 2. Python conventions

| Topic | Rule |
|---|---|
| **Type annotations** | All new Python functions must have type annotations (Frappe v16 practice) |
| **Money** | `flt(value, precision)` with the field's precision; never compare floats without rounding |
| **Time** | Shift windows in the station's time zone; store datetimes in system time zone as Frappe does |
| **`ignore_permissions`** | Only in `posting/`, `corrections/`, and `setup/` (see [Security](../04-architecture/security-and-permissions.md#5-ignore_permissions-usage)) |
| **`frappe.db.commit()`** | Never in controllers, hooks or posting code |
| **`has_permission`** | Returns explicit `True` or `False`; no `None` fall-through |
| **Translations** | Wrap every user-facing string with `_()` |
| **Sorting** | v16 lists sort by `creation desc` by default; set `sort_field` explicitly where the catalogue specifies otherwise |

---

## 3. JavaScript conventions

| Topic | Rule |
|---|---|
| **Translations** | Wrap every user-facing string with `__()` |
| **No Server Scripts** | All code lives in the app (form JS files), not in Server Scripts or Client Scripts stored in the database |
| **Form scripts** | In `<module>/doctype/<doctype_name>/<doctype_name>.js` |

---

## 4. Database and queries

| Topic | Rule |
|---|---|
| **SQL** | Prefer `frappe.qb` or `frappe.get_all`; never format user input into SQL strings |
| **User input** | Validate at system boundaries (API layer, form `validate`); trust internal data |
| **Permissions** | `permission_query_conditions` enforce station filtering; `has_permission` enforces document-level access |

```python
# Good
frappe.get_all("Forecourt Shift", filters={"station": station, "status": "Draft"})

# Never — SQL injection risk
frappe.db.sql(f"SELECT * FROM `tabForecourt Shift` WHERE station = '{station}'")
```

---

## 5. Error handling

All FMS validation errors use coded messages:

```python
from forecourt.errors import FMSValidationError

# In before_submit gates:
raise FMSValidationError("FMS-S105", cashier=cashier_name)
```

| Rule | Requirement |
|---|---|
| **Error codes** | Use codes from `forecourt/errors.py`; add new codes there AND in `docs/v1/fms.md §15.3` |
| **Code ranges** | S: shift gates; T: tank/wetstock; P: posting; C: corrections; M: mobile money; W: warnings; I: integration |
| **Plain language** | Every coded error has a human-readable message and a "how to fix" hint |
| **Gates in `before_submit`** | All close gates live in `readiness.py`, called from `before_submit`. Never in `validate`. |

---

## 6. Naming

| Item | Convention |
|---|---|
| DocType names | Singular, Title Case; prefix only when clashing (e.g. `Forecourt Shift` to avoid HRMS clash) |
| Field names | `snake_case`; unit in name where useful (`capacity_l`, `dip_mm`) |
| Custom fields on ERPNext DocTypes | `fms_` prefix (`fms_forecourt_shift`, `fms_is_fuel`) |
| Document names | Include station code (`SH-KE-NBO-WSTL-2026-00042`) |
| Function names | `snake_case`; verb-first for actions (`post_sales_invoice`, `get_expected_litres`) |
| Error codes | `FMS-X000` where X is the domain letter and 000 is a 3-digit number |

---

## 7. Testing requirements

| Requirement | Detail |
|---|---|
| **`calc/` unit tests** | Every function has unit tests, including edge cases: rollover, zero sales, tolerance boundaries, rounding |
| **DocType integration tests** | Each DocType has an `IntegrationTestCase` built on `forecourt/tests/factories.py` |
| **Test isolation** | Tests must not depend on data left by another test |
| **Posting tests assert balances** | Till = counted cash; receivables = credit slips; tank stock = dips; ledger totals = report totals |
| **Bug fix test first** | A bug fix starts with a failing test that reproduces the bug |
| **Golden-month scenario** | `forecourt/tests/test_shift_scenarios.py` must pass before any release (task K01) |

---

## 8. What never to do

These are hard rules, not guidelines:

- Do not modify files under `apps/frappe/`, `apps/erpnext/` or `apps/hrms/`.
- Do not create DocTypes, fields or reports not in the catalogue without updating the catalogue first and getting owner approval.
- Do not store secrets in the repository or in fixtures. Provider credentials go in site config or encrypted Password fields.
- Do not use `frappe.db.sql` with string formatting.
- Do not call `frappe.db.commit()` in request code.
- Do not use `ignore_permissions` outside `posting/`, `corrections/` and `setup/`.
- Do not use Server Scripts or Client Scripts stored in the database — all code is in the app.
- Do not tick a task in `TASKS.md` whose Verify steps have not been run.

---

| | |
|---|---|
| **Previous** | [Repository Structure](repository-structure.md) |
| **Next** | [Implementation Guide](implementation-guide.md) |
| **Home** | [Documentation Home](../README.md) |
| **Related** | [Architecture Overview](../04-architecture/architecture-overview.md) · [Business Rules](../03-domain/business-rules.md) |

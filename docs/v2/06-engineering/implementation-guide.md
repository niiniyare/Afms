# Implementation Guide

[Documentation Home](../README.md) › [Index](../INDEX.md) › Engineering › Implementation Guide

| Field | Value |
|---|---|
| **Title** | Implementation Guide |
| **ID** | DOC-06-004 |
| **Status** | Implemented |
| **Audience** | Developers, AI coding agents |
| **Last Reviewed** | 2026-12-01 |
| **Source** | CLAUDE.md §4–§7; docs/v1/fms.md §15 |
| **Related Documents** | [Coding Standards](coding-standards.md) · [Repository Structure](repository-structure.md) · [Architecture Overview](../04-architecture/architecture-overview.md) |

---

## Table of contents

1. [Task workflow](#1-task-workflow)
2. [Skill selection](#2-skill-selection)
3. [Adding a DocType](#3-adding-a-doctype)
4. [Adding a posting function](#4-adding-a-posting-function)
5. [Adding a close gate](#5-adding-a-close-gate)
6. [Adding a custom field on an ERPNext DocType](#6-adding-a-custom-field-on-an-erpnext-doctype)
7. [Adding a report](#7-adding-a-report-frappe-script-report)
8. [Adding a patch](#8-adding-a-patch)
9. [Verify before tick](#9-verify-before-tick)

---

## 1. Task workflow

Before starting any task (from `CLAUDE.md §7`):

1. Pick the next unticked task from `TASKS.md` whose dependencies are ticked, or the one the owner names.
2. Create branch `task/FMS-X00-short-name` unless the owner names another branch.
3. Load the listed skills. Re-read the relevant design guide and catalogue sections.
4. Implement the **smallest change that meets the task's Expectation**. Do not widen the task.
5. Write or update tests in the same change.
6. Run the checks (see section 9).
7. Run a `frappe-agent-validator` skill review and fix errors.
8. Tick the task checkbox and update the Progress table in the same commit.
9. Commit, push, open a pull request with the Verify steps and their results.

If a task needs something not covered by the design guide or catalogue, **stop and ask the owner**. Do not invent behaviour.

---

## 2. Skill selection

Load the skills a task lists. When a task lists none, pick from this table (from `CLAUDE.md §4`):

| Work | Skills |
|---|---|
| Unclear requirement | `frappe-agent-interpreter` |
| App structure, modules, fixtures, patches | `frappe-impl-customapp`, `frappe-syntax-customapp` |
| DocType JSON | `frappe-syntax-doctypes` |
| Python controllers | `frappe-syntax-controllers`, `frappe-impl-controllers`, `frappe-errors-controllers` |
| `hooks.py`, `doc_events` | `frappe-syntax-hooks`, `frappe-syntax-hooks-events`, `frappe-impl-hooks`, `frappe-errors-hooks` |
| Form JavaScript | `frappe-syntax-clientscripts`, `frappe-impl-clientscripts`, `frappe-errors-clientscripts` |
| Whitelisted methods | `frappe-syntax-whitelisted`, `frappe-impl-whitelisted`, `frappe-core-api`, `frappe-errors-api` |
| Database and queries | `frappe-core-database`, `frappe-syntax-query-builder`, `frappe-errors-database` |
| Permissions | `frappe-core-permissions`, `frappe-errors-permissions` |
| Workflows | `frappe-core-workflow`, `frappe-impl-workflow` |
| Reports, number cards, charts | `frappe-syntax-reports`, `frappe-impl-reports` |
| Workspaces | `frappe-impl-workspace` |
| Print formats | `frappe-syntax-print`, `frappe-syntax-jinja`, `frappe-impl-jinja` |
| Background jobs, scheduler | `frappe-syntax-scheduler`, `frappe-impl-scheduler` |
| Integrations | `frappe-impl-integrations`, `frappe-core-api` |
| Tests | `frappe-testing-unit`; CI: `frappe-testing-cicd` |
| Debugging | `frappe-agent-debugger`, then matching `frappe-errors-*` |
| Review before commit | `frappe-agent-validator` |
| Deployment | `frappe-ops-*` |

---

## 3. Adding a DocType

1. Load `frappe-syntax-doctypes` skill.
2. Check `docs/v1/catalogue.md` for the DocType's exact name, fields, attributes and permissions.
3. Create the JSON in `forecourt/<module>/doctype/<name>/`.
4. Create the Python controller in the same directory.
5. Create the form JS file (even if empty).
6. Create an integration test in `tests/test_<name>.py`.
7. If the DocType is new and not in the catalogue, update the catalogue before proceeding (requires owner approval).
8. Run `bench --site fms.localhost migrate`.

---

## 4. Adding a posting function

1. Add the function to the appropriate file in `forecourt/posting/`.
2. The function must accept a Frappe document (the shift or related doc) and return the created ERPNext document.
3. Set all required custom fields (`fms_forecourt_shift`, `fms_station`, `company`).
4. Use `ignore_permissions=True` when creating the ERPNext document.
5. Never call `frappe.db.commit()`.
6. Call `calc/` functions for all arithmetic — never re-implement formulas.
7. Write a posting test that asserts the resulting balance (not just document count).

---

## 5. Adding a close gate

1. Add the gate function to `forecourt/forecourt_shift/readiness.py`.
2. Raise `FMSValidationError` from `forecourt/errors.py` with the appropriate code.
3. Register the error code in `errors.py` AND in `docs/v1/fms.md §15.3`.
4. Write a unit test for the gate: one test where the gate passes, one where it fails.
5. The gate must live in `before_submit`. It must never be in `validate` (which runs on every save).

---

## 6. Adding a custom field on an ERPNext DocType

1. Add the field in the Frappe Desk (Customize Form or Custom Field).
2. Set the Module to the appropriate FMS module (e.g. "Forecourt Shift") — this ensures the field is included in the fixtures export filter.
3. Use the `fms_` prefix.
4. Run `bench --site fms.localhost export-fixtures --app forecourt`.
5. Commit the updated fixture JSON.
6. Add the field to `docs/v1/catalogue.md §12`.

---

## 7. Adding a report (Frappe Script Report)

1. Load `frappe-syntax-reports` and `frappe-impl-reports` skills.
2. Check `docs/v1/reporting-catalogue.md` for the full specification (filters, columns, calculation, totals profile).
3. Create the report directory in `forecourt/<module>/report/<name>/`.
4. Use `forecourt/reports/common.py` for shared filter and permission helpers.
5. Use `forecourt/calc/` for calculations shared with the shift.
6. Set the Module to the appropriate FMS module.
7. The totals profile determines how the total row and rates are computed — see [Outputs and Listings § Totals profiles](../05-functional-specifications/outputs-and-listings.md#5-totals-profiles).
8. Run `bench --site fms.localhost migrate` to register the report.

---

## 8. Adding a patch

1. Create the patch file: `forecourt/patches/v<major>_<minor>/<patch_name>.py`.
2. The file must have an `execute()` function.
3. Add the patch path to `forecourt/patches.txt` (the last line, so it runs after all existing patches).
4. Test the patch on `test_fms` before merging.
5. Patches run once per site during `bench migrate`; they must be idempotent.

---

## 9. Verify before tick

Before ticking a task checkbox (from `CLAUDE.md §7`):

```bash
# 1. Run all tests
bench --site test_fms run-tests --app forecourt

# 2. Run lint
pre-commit run --all-files

# 3. Apply to dev site
bench --site fms.localhost migrate
bench --site fms.localhost clear-cache

# 4. Run frappe-agent-validator review
# (load the skill, review changed files, fix errors)
```

For tasks with UI verification steps, list them in the pull request and leave the box unticked until the owner confirms them.

---

| | |
|---|---|
| **Previous** | [Coding Standards](coding-standards.md) |
| **Next** | [Testing Strategy](../07-quality-assurance/testing-strategy.md) |
| **Home** | [Documentation Home](../README.md) |
| **Related** | [Architecture Overview](../04-architecture/architecture-overview.md) · [Coding Standards](coding-standards.md) |

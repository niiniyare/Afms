# Known Gaps

[Documentation Home](../README.md) › [Index](../INDEX.md) › Project › Known Gaps

| Field | Value |
|---|---|
| **Title** | Known Gaps and Inconsistencies |
| **ID** | DOC-01-005 |
| **Version** | 0.1 |
| **Status** | Draft |
| **Audience** | Owner, developers, QA |
| **Last Reviewed** | 2026-12-02 (checked against `main` @ `f912e30`; G-01 to G-07, G-09 and section 2 rechecked against `main` @ `9f9ff55`) |
| **Source** | Repository inspection 2026-12-02; [archived audit 2026-11-17](../archive/audits/AUDIT-2026-11-17.md); TASKS.md Bug log |
| **Related Decisions** | Q-12, R21, D1 |
| **Related Documents** | [Implementation Status](implementation-status.md) · [Error Codes](../12-reference/error-codes.md) · [Open Decisions](governance/open-decisions.md) |

> **What this page is.** A list of differences found between documentation, `TASKS.md` and code. Each row says how it was checked. It is not a task list: work happens only on tasks in `TASKS.md`. Nothing here changes a decision. "Code exists" never means a task is accepted.

---

## Table of contents

1. [Open gaps](#1-open-gaps)
2. [Status mismatches in TASKS.md](#2-status-mismatches-in-tasksmd)
3. [Audit 2026-11-17 findings revalidated](#3-audit-2026-11-17-findings-revalidated)
4. [Documentation gaps](#4-documentation-gaps)
5. [UI checks awaiting the owner](#5-ui-checks-awaiting-the-owner)

---

## 1. Open gaps

| # | Gap | Evidence (2026-12-02) |
|---|---|---|
| G-01 | FMS-S116 has two meanings: "another draft shift is open" and the close gate for a pending or rejected approval. (S117–S119 are now consistent: S117 reserved, S118 no price, S119 no template.) | [Error Codes §5](../12-reference/error-codes.md#5-differences-between-code-and-documentation); rechecked on `main` @ `9f9ff55` |
| G-02 | 15 codes in `errors.py` are missing from the design guide catalogue (S117, S120, W104, P303–P306, P399, C504, C505, M608–M610, M630). S125 and S126 are now in both. | Same |
| G-03 | **Resolved in code on `main` @ `9f9ff55` (not verified by tests or UAT here).** Decision Q-12 (2026-12-01) is now implemented: `_pull_pos_items` only drops previously pulled POS rows, and `_guard_item_sales` raises FMS-S126 for fuel or stock items typed into *Item Sales* (`forecourt/forecourt_shift/doctype/forecourt_shift/forecourt_shift.py`). | Read from code 2026-12-02 |
| G-04 | Role names differ between catalogue §2.2, design guide §14.1 and DocType JSON; no role fixture | [User Management §6](../10-administration/user-management.md#6-known-inconsistency-in-role-names); review item R21 open |
| G-05 | Report folders `inventory_value` and `wetstock_valuation` in `forecourt/wetstock/report/` may duplicate each other. The leak and water pairs were consolidated on `main` @ `9f9ff55` (`leak_and_loss_indicators`, `water_in_tanks`). | Directory listing. Duplication not verified. |
| G-06 | `ignore_permissions` used outside `posting/`, `corrections/` and `setup/` (rule in `CLAUDE.md` §6) | Non-test files: `install.py`, `forecourt_shift.py` (`add_resolution`), `fuel_price_change.py`, `tank_transfer.py`, `delivery_shortage.py`, `fiscal_hooks.py`, `mpesa.py`. Some may be justified; not reviewed. |
| G-07 | Two workspaces in the catalogue (*My Shift*, *Devices and Integrations*) are not built | 7 workspace JSON files on disk; catalogue §14.2 lists 10 including one parked |
| G-08 | Bug ID collision: commit `8e97e2a` names fixes BUG-02 to BUG-06, while the TASKS.md Bug log uses FMS-BUG-002 to FMS-BUG-004 for different bugs | `git log`; TASKS.md Bug log |
| G-09 | Q-11 approval roles are not reflected in code. Q-11: write-offs approved by Station Manager and Forecourt Director only. Code: the *Forecourt Shift Approval* workflow allows only *Area Manager* to Approve or Reject; no other write-off approver check found. Submit permission on Forecourt Shift also includes Area Manager and Forecourt Administrator, beyond the Q-11 close list. | `forecourt/fixtures/workflow.json`; `forecourt_shift.json` permissions; `grep` for approver checks in `forecourt/` (only the preparer-is-approver checks found). Not tested in the UI. |
| G-10 | **Possible duplicate Resolve buttons on shift rows — not confirmed in the browser.** Two scripts register `form_render` handlers on *Shift Cashier* and *Shift Tank Dip*: the form script `forecourt/forecourt_shift/doctype/forecourt_shift/forecourt_shift.js` (button "Resolve (amount)" / "Resolve Variance (L)", opens a dialog that requires a reason, draft shifts only) and `forecourt/public/js/forecourt_shift.js`, loaded through `doctype_js` in `hooks.py` (button "Resolve" / "Resolve Variance", calls `add_resolution` directly with no reason and no draft check; the server method saves with `ignore_permissions`). Each script checks only for its own button class. | Read from code 2026-12-02. Needs the UI check in [section 5](#5-ui-checks-awaiting-the-owner). |

## 2. Status mismatches in TASKS.md

Reported only. `TASKS.md` is not edited by documentation work.

| Item | Finding |
|---|---|
| Progress table, section H | Table says 12 of 12 done; 11 boxes ticked (FMS-H12 open) |
| Progress table total | Table says 100 of 154 (sections A–N plus V), but its own *Done* column sums to 99, and ticked boxes count 98 (A–N) plus 0 (V) |
| Section R | Table says 0 of 18. FMS-R01 and FMS-R02 are struck through as done, and report folders for many R04–R13 reports exist on disk. Rows are not ticked. |
| Section L (CI/CD) | 0 of 4 ticked, but `.github/workflows/ci.yml` and `linter.yml` exist, including the upgrade migration job |
| Bug log | Rechecked on `main` @ `9f9ff55`. FMS-BUG-001 says "awaiting merge"; commit `84e42f5` (2026-11-23) on `main` completes the meter correction. FMS-BUG-002 says "Open"; the same commit mentions the G02 dip rebase. Not re-tested here. |

## 3. Audit 2026-11-17 findings revalidated

The [archived audit](../archive/audits/AUDIT-2026-11-17.md) was taken at `dcc19d2`. Its roadmap items, checked again:

| Audit item | Status on 2026-12-02 | Evidence |
|---|---|---|
| RM-001 meter correction fix not merged | Appears resolved | Commit `84e42f5`; CHANGELOG *Unreleased* lists FMS-BUG-001 |
| RM-002 `patches.txt` references a missing patch; register the v0_2 `retire_old_workspaces` patch | Partly resolved | The missing patch is restored and listed in `forecourt/patches.txt` (commit `223a352`). The audit also asked to register `retire_old_workspaces`; that commit removed the patch instead ("would fight fixture sync"). TASKS.md FMS-U02 still describes the patch as created but not registered. Upgrade from a pre-v0_2 backup not tested here. |
| RM-003 upgrade migration CI job skipped | Partly resolved | Commit `a395b5d` fixed the always-false condition. The job now runs only on pull requests (`.github/workflows/ci.yml:156`, `if: github.event_name == 'pull_request'`); the audit's check was "runs and passes on the next main push". No CI run result was checked. |
| RM-004 dip correction parity | Possibly resolved; not re-tested | `forecourt/corrections/dip.py` supersedes Wetstock Ledger rows |
| RM-005 C504 check before ledger writes | Not checked | — |
| RM-006 repo hygiene | Partly resolved | No tracked `.pyc`; `txt.txt` gone; Bug log still stale (section 2) |
| "CHANGELOG stale" | Not accurate now | `CHANGELOG.md` has an *Unreleased* section; no release since 0.1.0 |

"Appears resolved" and "Partly resolved" describe what is on `main`. Tests and CI were not run in this documentation session.

An earlier version of [Implementation Status](implementation-status.md) listed gaps from an "audit 2026-12-01" (no file in the repository). Rechecked:

| Earlier claim | Status on 2026-12-02 |
|---|---|
| Dry Stock Ledger Entry (D51) and Station Stock Location (D52) not built, priority P1 | Not built, as stated. No longer a pilot gap: dry stock is parked by Q-12 (2026-12-01) and section S tasks are proposed. |
| Purchase Receipt cancel guard missing (rule 7) | Unverified as a defect; the hook is a stub. `hooks.py:357` registers `on_cancel_purchase_receipt`, but the function (`forecourt/wetstock/grn_hooks.py:130`) is an empty placeholder ("cancel/block wired in FMS-F15"), so cancelling a GRN is not blocked by FMS code. Whether it should be is open: GRNs are posted by hand (rule 12), so rule 7 may not apply, but a shift that read the GRN could be affected. Needs owner decision. |
| R04/R05 code exists and passes CI | Folders exist. "Passes CI" not verified here. |
| Duplicate report folders | Confirmed on disk (G-05) |
| CHANGELOG stale | Not accurate; see the table above |

## 4. Documentation gaps

| Gap | Where |
|---|---|
| Stale `docs/fms.md`, `docs/catalogue.md` and other pre-move paths in `CLAUDE.md`, `TASKS.md` and the root `README.md` | Updated to `docs/v1/` paths on 2026-12-02 (documentation-only change, not yet committed). |
| Golden-month scenario, UAT, deployment and pilot (K, M, N) not done | [Implementation Status](implementation-status.md) |
| No release process document | Task FMS-L03 open |


## 5. UI checks awaiting the owner

These need a browser. They are not tasks in `TASKS.md` and nothing here marks a task done.

### UI-01 · Resolve buttons on shift rows (G-10)

1. Open a **draft** shift with an unbalanced cashier row (difference not zero, not resolved). Open the row form.
2. Open a **draft** shift with a tank row outside tolerance. Open the row form.
3. On each row, count the Resolve buttons. Record their labels and positions.
4. Use each button in turn and check:
   - whether it asks for a **reason** before creating the resolution;
   - whether it is offered only on a **draft** shift (repeat on a closed shift);
   - whether a user without write permission on the shift can still create a resolution with it;
   - what resolution row is created (action, amount or litres).
5. Record the result here (confirmed or not, with date) and in the TASKS.md Bug log if confirmed.

This check fits naturally into TASKS.md UI-V07 (resolution entry), but is not part of that task.

---

| | |
|---|---|
| **Previous** | [Implementation Status](implementation-status.md) |
| **Next** | [Product Overview](../02-product/product-overview.md) |
| **Parent** | [Project Overview](project-overview.md) |
| **Home** | [Documentation Home](../README.md) |

# Decision Register

| Field | Value |
|---|---|
| **Title** | AFMS Decision Register |
| **ID** | DOC-01-002 |
| **Status** | Implemented |
| **Audience** | Project managers, product owners, developers |
| **Last Reviewed** | 2026-12-01 |
| **Source** | docs/v1/decisions.md; TASKS.md notes; docs/v1/ui-ux-design-guide.md §25; docs/v1/fms-nonfuel.md §22 |

This is the **single authoritative register** for all AFMS architecture, product and UX decisions. The partial decision tables in `docs/v1/decisions.md`, `docs/v1/fms.md §19`, and `docs/v1/ui-ux-design-guide.md §25` are superseded by this register.

**Status values:** OPEN (needs sign-off) · DECIDED (confirmed with date) · DEFERRED (postponed) · PROPOSED (proposed, not yet formally accepted)

---

## Table of contents

1. [Architecture decisions (D-series)](#1-architecture-decisions-d-series)
2. [Operational decisions (Q-series)](#2-operational-decisions-q-series)
3. [UX decisions (UX-series)](#3-ux-decisions-ux-series)
4. [Non-fuel decisions (D37–D62)](#4-non-fuel-decisions-d37d62)

---

## 1. Architecture decisions (D-series)

| ID | Topic | Status | Date | Decision Summary | Blocking | Source |
|---|---|---|---|---|---|---|
| D1 | Deployment model | **OPEN** | — | *Options: shared site / separate sites + group site / mix. Recommendation: shared site for pilot, migrate to separate if independent dealers join.* | FMS-M01 | v1/decisions.md |
| D2 | HRMS installation | **OPEN** | — | *Options: Yes / No. Without HRMS, cashier shortage recovery via cash Payment Entry only.* | Payroll integration | v1/decisions.md |
| D16 | Cashier shortage recovery method | **OPEN** | — | *Options: HRMS salary deduction / cash repayment / both. Depends on D2.* | — | v1/decisions.md |
| D17 | Account type for Staff Shortage Receivable | **OPEN** | — | *Exact account type that permits Employee as party type depends on chart of accounts. Confirm during site setup (C03).* | FMS-C03 | v1/decisions.md |
| D19 | Shift approval state field | **DECIDED** | 2026-10-20 | Controller sets `status` from data on every save. A Frappe Workflow drives only the approval step on a separate `approval_state` field (Not Required / Pending Approval / Approved / Rejected). The approver cannot be the user who prepared the shift. | — | v1/decisions.md |
| D37 | Dry stock count model | **DECIDED** | 2026-11-06 | Mode A: count-based. At shift handover the cashier declares quantity in hand for each counted item. System computes variance as `(opening + receipts − posted outflows) − declared in-hand`. Handover counts are mandatory. | — | v1/decisions.md; TASKS.md |
| D39 | Service Job auto-fill | **DECIDED** | 2026-11-06 | When a user opens a new Service Job, the system auto-fills: `station` (from User Permission or current open shift), `company` (from station), `shift` (current open Forecourt Shift), `attendant` (Employee linked to `frappe.session.user`). Error shown if no open shift exists. | — | v1/decisions.md; TASKS.md |
| D51 | Fifth FMS ledger (Dry Stock Ledger Entry) | **DECIDED** | 2026-11-06 | Dry Stock Ledger Entry is the fifth FMS ledger. Append-only, written only by `posting/ledgers.py` and correction code. **Note: not yet built.** | FMS-Q series | v1/decisions.md; TASKS.md |
| D52 | Station Stock Location | **DECIDED** | 2026-11-06 | Multiple warehouses per station by purpose (shop shelf, service bay, LPG cage, etc.) through a *Station Stock Location* master. Existing `shop_warehouse` on Station remains the default. No existing code changed. **Note: not yet built.** | FMS-Q series | v1/decisions.md; TASKS.md |

---

## 2. Operational decisions (Q-series)

| ID | Topic | Status | Date | Decision Summary | Blocking | Source |
|---|---|---|---|---|---|---|
| Q-11 | Shift close roles and write-off authority | **DECIDED** | 2026-11-06 | **Who can close a shift:** Supervisor, Station Manager, Assistant Station Manager, Forecourt Director. **Who can approve write-offs:** Station Manager and Forecourt Director only. Supervisors and ASMs cannot approve a write-off; shift stays Pending Approval until a manager or director approves. Write-off approval for ASM: default No until confirmed. | — | v1/decisions.md; TASKS.md |
| Q-12 | Shop and dry-stock sales outside MVP shift totals | **DECIDED** | 2026-12-01 | The Forecourt Shift does not pull POS item sales. `_pull_pos_items` only removes POS rows an earlier version pulled in; item rows typed by hand are kept, but a draft shift refuses fuel and stock items in them (FMS-S126); non-stock service rows stay allowed and existing rows are never deleted. No F09 setting is added. | — | v1/decisions.md |

---

## 3. UX decisions (UX-series)

| ID | Topic | Status | Date | Decision Summary | Blocking | Source |
|---|---|---|---|---|---|---|
| UX-01 | Single Forecourt workspace | **DECIDED** | 2026-11-06 | One *Forecourt* workspace replaces the seven built. The seven existing workspaces stay in place until the new workspace design is validated and the owner is satisfied with it, then FMS-U02 removes them. | — | v1/decisions.md; TASKS.md |
| UX-23 | Status colour scheme | **DEFERRED** | — | Colour scheme for status badges deferred. Add a review task when workspace redesign is complete. | Future UX task | v1/decisions.md |
| UX-02–UX-22 | Various UX questions | **OPEN** | — | Questions Q-01 through Q-18 from docs/v1/ui-ux-design-guide.md §25.2 have not been formally decided. See [Open Decisions](open-decisions.md) for the list. | Various UX tasks | v1/ui-ux-design-guide.md §25 |
| UX-24–UX-30 | Additional UX questions | **OPEN** | — | Further open UX questions from docs/v1/ui-ux-design-guide.md §25. See [Open Decisions](open-decisions.md). | Various UX tasks | v1/ui-ux-design-guide.md §25 |

---

## 4. Non-fuel decisions (D37–D62)

Decisions D38–D62 come from [docs/v1/fms-nonfuel.md](../../v1/fms-nonfuel.md) §22. All are **PROPOSED** — meaning they are designed and documented but not formally accepted by the owner. No implementation tasks start until the owner formally accepts them.

D37 and D39 have been confirmed (see section 1 above). The remaining decisions in the D38–D62 range are listed below by category.

| ID range | Topic | Status | Source |
|---|---|---|---|
| D38 | Shop warehouse per station (Mode A) | PROPOSED | v1/fms-nonfuel.md §14.4 |
| D40–D44 | Dry stock count policies, classes, tolerances, blind count, item assignment | PROPOSED | v1/fms-nonfuel.md §7 |
| D45 | Non-fuel price change effective date | PROPOSED | v1/fms-nonfuel.md §7.14 |
| D46–D48 | Handover counts, full stock takes, spot audits | PROPOSED | v1/fms-nonfuel.md §7.11, 7.16 |
| D49–D50 | Back-dating protection for non-fuel documents | PROPOSED | v1/fms-nonfuel.md §10.8 |
| D53 | Capture mode per station per stream (fuel/dry stock/services) | PROPOSED | v1/fms-nonfuel.md §4.2 |
| D54 | Use Sales Invoice with is_pos rather than POS Invoice for Mode B | PROPOSED | v1/fms-nonfuel.md §11.5 |
| D55–D62 | Mode B: FCC Transaction, PDQ/POS app, offline queue, service job payment, daily count, cash balance, fiscal, correction model | PROPOSED | v1/fms-nonfuel.md §11 |

For the full text of each proposed decision, see [docs/v1/fms-nonfuel.md](../../v1/fms-nonfuel.md) §22.

---

[← Project Overview](../project-overview.md) | [Open Decisions →](open-decisions.md)

| | |
|---|---|
| **Next** | [Open Decisions](open-decisions.md) |
| **Parent** | [Project](../project-overview.md) |
| **Home** | [Documentation Home](../../README.md) |

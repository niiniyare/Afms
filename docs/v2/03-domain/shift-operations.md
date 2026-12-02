# Shift Operations

[Documentation Home](../README.md) › [Index](../INDEX.md) › Domain › Shift Operations

| Field | Value |
|---|---|
| **Title** | Shift Operations |
| **ID** | DOC-03-003 |
| **Status** | Implemented |
| **Audience** | Developers, station managers, QA |
| **Last Reviewed** | 2026-12-01 |
| **Source** | docs/v1/fms.md §6 |
| **Related Decisions** | D19 (approval_state field), Q-11 (close roles), Q-12 (POS items) |
| **Related Documents** | [Wetstock Management](wetstock-management.md) · [Cashier and Financial](cashier-and-financial.md) · [Error Codes](../12-reference/error-codes.md) |

---

## Table of contents

1. [Shift lifecycle](#1-shift-lifecycle)
2. [Status vs approval_state](#2-status-vs-approval_state)
3. [Shift creation pre-fill](#3-shift-creation-pre-fill)
4. [Shift close gates](#4-shift-close-gates)
5. [What posts at close](#5-what-posts-at-close)
6. [Price segments](#6-price-segments)
7. [Credit sales](#7-credit-sales)
8. [Shift correction](#8-shift-correction)
9. [One-draft-per-station rule](#9-one-draft-per-station-rule)

---

## 1. Shift lifecycle

```
Draft
  │  (manager records readings, cashier records collections)
  │
  ▼
[Submit → Shift Close]
  │
  ├── Gates pass → Atomic posting → status = Closed
  │
  └── Gate fails → FMS error code shown → Fix and retry
                        │
                        ▼
                   Closed
                        │
                   [Approval Workflow]
                        │
                        ├── approval_state = Not Required → done
                        ├── approval_state = Pending Approval → waiting
                        └── approval_state = Approved → fully complete
```

A submitted shift cannot be edited. Any change goes through **Shift Correction** (section 8).

---

## 2. Status vs approval_state

Decision D19 (confirmed 2026-10-20) established two separate fields:

| Field | Set by | Values |
|---|---|---|
| `status` | Controller (`forecourt_shift.py`) on every save | Draft, Closed |
| `approval_state` | Frappe Workflow (`Forecourt Shift Approval`) | Not Required, Pending Approval, Approved, Rejected |

The controller derives `status` from data: a submitted shift is *Closed*. A Draft is any shift not yet submitted. These are immutable data-derived states.

The approval workflow acts only on `approval_state`. An approver cannot approve their own shift (FMS-S116).

---

## 3. Shift creation pre-fill

When a new shift is created (`create.py`), the system pre-fills:

| Field | Source |
|---|---|
| Opening meter readings | Previous submitted shift's closing readings |
| Opening tank dips | Previous submitted shift's closing dips |
| Cashier roster | Active Forecourt Shift Template for the station |
| Fuel prices | Latest submitted Fuel Price Change for each product |
| Station, company | From the user's default station (User Permission) |

If no previous shift exists, the system uses the nozzle's opening readings. If no shift template is active, the manager creates the shift manually and must add cashiers.

FMS-S117: a new shift is blocked if a draft shift already exists at the station (one-draft-per-station rule).
FMS-S118: blocked if no shift template is active.
FMS-S119: blocked if the previous shift is not closed.
FMS-W104: warning (not a block) if the previous shift is a draft — opening values may be provisional.

---

## 4. Shift close gates

All gates run in `before_submit`. A gate failure raises a coded `FMSValidationError` and the shift does not post.

| Code | Condition |
|---|---|
| FMS-S101 | Closing meter below opening and rollover not ticked |
| FMS-S102 | Opening meter does not match previous closing |
| FMS-S103 | A tank has no closing dip |
| FMS-S104 | A meter reading row has no cashier assigned |
| FMS-S105 | A cashier has an unclassified difference (not all differences resolved) |
| FMS-S106 | Tank variance outside tolerance without a reason or approval |
| FMS-S107 | A credit customer is over their credit limit without an approver |
| FMS-S108 | Credit litres exceed metered litres for a product |
| FMS-S109 | Expense line missing type or above limit without approval |
| FMS-S110 | Shift window overlaps another submitted shift |
| FMS-S111 | Payment feed entries not assigned to a cashier |
| FMS-S112 | A price segment has no meter readings |
| FMS-S113 | A draft Fuel Own Use entry exists in the shift window |
| FMS-S114 | Duplicate mobile money / card reference in the shift |
| FMS-T203 | A tank rose without a submitted GRN explaining the rise |
| FMS-T204 | A draft GRN is in the shift window |
| FMS-P301 | A Mode of Payment has no account for the company |
| FMS-P302 | Negative stock in a tank warehouse |

For the full error message text and resolution steps, see [Error Codes](../12-reference/error-codes.md).

---

## 5. What posts at close

All documents are created in a single database transaction (or background job for large shifts). `frappe.db.commit()` is never called in controller, hook or posting code.

**Order of posting:**

| Order | Document | Purpose |
|---|---|---|
| 1 | Sales Invoice per credit customer | Credit sales: fuel, items, services |
| 2 | Shift walk-in Sales Invoice | All remaining walk-in fuel sales |
| 3 | Payment Entry per mobile money transaction | One PE per provider reference |
| 4 | Payment Entry per card batch | Card settlement |
| 5 | Cash Payment Entry | Residual cash (balancing figure) |
| 6 | Journal Entry | Expenses paid out + cashier shortage/excess |
| 7 | Stock Reconciliation | Tank variance to Fuel Stock Variance |
| 8 | Wetstock Ledger Entry | One per tank |
| 9 | Nozzle Ledger Entry | One per nozzle reading |
| 10 | Sales Ledger Entry | One per cashier × payment type |
| 11 | Cashier Ledger Entry | One per cashier |

All generated documents carry `fms_forecourt_shift`, `station`, and `company`.

---

## 6. Price segments

When the fuel price changes mid-shift, the shift carries multiple price segments. Each segment has its own opening and closing meter readings and its own price.

The cashier records a handover reading when the price changes (or the system detects a submitted Fuel Price Change during the shift window). The sales invoice carries multiple lines: one per product × price segment.

---

## 7. Credit sales

A credit sale is a fuel or item sale on account to a named credit customer or fleet.

The cashier records the slip: customer, vehicle (optional), product, quantity and amount. At shift close, the system creates a Sales Invoice to that customer for all their credit slips in the shift.

Gates:
- FMS-S107: customer over credit limit
- FMS-S108: credit litres exceed metered litres for the product

The credit invoice posts `update_stock` for items; fuel reduces the tank warehouse via the main tank reconciliation, not via a separate invoice line.

---

## 8. Shift correction

A submitted shift cannot be edited. All corrections go through **Shift Correction** (Shift Correction DocType, Forecourt Shift module).

Process:
1. Director creates a Shift Correction linked to the shift.
2. Specifies what changed (meter reading, dip, collection, credit slip).
3. Submits for director approval (Shift Correction Approval workflow).
4. On approval, the correction code (`corrections/`) cancels the specific ERPNext documents affected and posts amended versions.
5. New FMS ledger entries are written; original entries are marked `superseded_by`.

ERPNext documents generated by the shift refuse direct cancellation unless `frappe.flags.fms_correction` is set by correction code (FMS-C502).

For the full correction model, see [docs/v1/fms.md §6.8](../../v1/fms.md).

---

## 9. One-draft-per-station rule

Only one draft Forecourt Shift may exist at a station at any time. The rule is enforced in `before_insert` (server-side) to prevent two users creating shifts simultaneously via the + button. FMS-S117 is raised if a draft already exists.

---

| | |
|---|---|
| **Previous** | [Wetstock Management](wetstock-management.md) |
| **Next** | [Cashier and Financial](cashier-and-financial.md) |
| **Home** | [Documentation Home](../README.md) |
| **Related** | [Error Codes](../12-reference/error-codes.md) · [Shift Management User Guide](../09-user-guides/shift-management.md) |

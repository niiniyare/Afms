# Workflows

[Documentation Home](../README.md) › [Index](../INDEX.md) › Functional Specifications › Workflows

| Field | Value |
|---|---|
| **Title** | Workflows |
| **ID** | DOC-05-003 |
| **Status** | Implemented |
| **Audience** | Developers, administrators, QA |
| **Last Reviewed** | 2026-12-01 |
| **Source** | docs/v1/fms.md §6.2; docs/v1/decisions.md D19; forecourt/fixtures/ |
| **Related Documents** | [Shift Operations](../03-domain/shift-operations.md) · [Security and Permissions](../04-architecture/security-and-permissions.md) |

---

## Table of contents

1. [Workflow design principles](#1-workflow-design-principles)
2. [Forecourt Shift Approval](#2-forecourt-shift-approval)
3. [Shift Correction Approval](#3-shift-correction-approval)
4. [Fuel Price Change Approval](#4-fuel-price-change-approval)
5. [How workflows ship](#5-how-workflows-ship)

---

## 1. Workflow design principles

**Decision D19 (confirmed 2026-10-20):** `status` and `approval_state` are separate fields with separate purposes.

| Field | Set by | Values |
|---|---|---|
| `status` | Controller (`forecourt_shift.py`) on every save | Draft, Closed |
| `approval_state` | Frappe Workflow (`Forecourt Shift Approval`) | Not Required, Pending Approval, Approved, Rejected |

The controller derives `status` from data — a submitted shift is *Closed*, a draft is any shift not yet submitted. These are immutable data-derived states.

Frappe Workflows are used only for the **approval step**, on the separate `approval_state` field. They never change `status`.

**Approver ≠ preparer (FMS-S116):** The user who submits a shift cannot be the approver. This is enforced by the workflow's role assignment: approval transitions are available only to users with the approver role, and the submitter's User Permission on the shift is checked at approval time.

---

## 2. Forecourt Shift Approval

**Purpose:** After a shift is submitted (status = Closed), require a manager or director to review and approve it.

**Applies to:** Forecourt Shift

**States:**

| State | Meaning |
|---|---|
| Not Required | Shift approved automatically; no manual review needed |
| Pending Approval | Shift submitted; waiting for approver |
| Approved | Approver accepted the shift |
| Rejected | Approver rejected; shift needs investigation |

**Transitions:**

| From | To | Actor | Condition |
|---|---|---|---|
| Draft | Pending Approval | Submitter | On submit (if workflow is active for the station) |
| Draft | Not Required | System | If the station's workflow is set to auto-approve |
| Pending Approval | Approved | Approver (Station Manager or above) | Approver ≠ submitter (FMS-S116) |
| Pending Approval | Rejected | Approver | With a rejection reason |

The workflow is optional per station — it is activated in Forecourt Company Settings. Stations where the manager is also the only user may set auto-approve.

---

## 3. Shift Correction Approval

**Purpose:** Ensure a director reviews and approves every correction to a closed shift before correction code runs.

**Applies to:** Shift Correction

**States:**

| State | Meaning |
|---|---|
| Draft | Correction being prepared |
| Pending Director Approval | Submitted for director review |
| Approved | Director approved; correction code may run |
| Rejected | Director rejected; correction is cancelled |

**Transitions:**

| From | To | Actor |
|---|---|---|
| Draft | Pending Director Approval | Station Manager / preparer (submits the Shift Correction) |
| Pending Director Approval | Approved | Forecourt Director |
| Pending Director Approval | Rejected | Forecourt Director |

On approval, the correction code in `corrections/` runs and sets `frappe.flags.fms_correction` before cancelling affected documents.

---

## 4. Fuel Price Change Approval

**Purpose:** Ensure price changes are reviewed before they take effect.

**Applies to:** Fuel Price Change

**States:** Draft · Pending Approval · Approved · Rejected

The price takes effect for new shifts after the Fuel Price Change is submitted (Approved). Open shifts that span the price change carry multiple price segments (see [Shift Operations § Price segments](../03-domain/shift-operations.md#6-price-segments)).

---

## 5. How workflows ship

Workflows are shipped as fixtures in the `forecourt` app:

```python
# forecourt/hooks.py
fixtures = [
    {"dt": "Workflow", "filters": [["name", "in", [
        "Forecourt Shift Approval",
        "Shift Correction Approval",
        "Fuel Price Change Approval",
    ]]]},
    {"dt": "Workflow State", ...},
    {"dt": "Workflow Action", ...},
]
```

After modifying a workflow in the site, export fixtures before committing:

```bash
bench --site fms.localhost export-fixtures --app forecourt
```

---

| | |
|---|---|
| **Previous** | [Outputs and Listings](outputs-and-listings.md) |
| **Next** | [Development Setup](../06-engineering/development-setup.md) |
| **Home** | [Documentation Home](../README.md) |
| **Related** | [Shift Operations](../03-domain/shift-operations.md) · [Security and Permissions](../04-architecture/security-and-permissions.md) |

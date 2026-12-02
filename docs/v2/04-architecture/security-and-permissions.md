# Security and Permissions

[Documentation Home](../README.md) › [Index](../INDEX.md) › Architecture › Security and Permissions

| Field | Value |
|---|---|
| **Title** | Security and Permissions |
| **ID** | DOC-04-004 |
| **Status** | Implemented |
| **Audience** | Developers, administrators |
| **Last Reviewed** | 2026-12-01 |
| **Source** | forecourt/hooks.py; forecourt/permissions.py; CLAUDE.md §5–§6; docs/v1/decisions.md Q-11 |
| **Related Documents** | [Architecture Overview](architecture-overview.md) · [Business Rules](../03-domain/business-rules.md) · [Setup Guide](../10-administration/setup-guide.md) |

---

## Table of contents

1. [Tenancy model](#1-tenancy-model)
2. [Roles](#2-roles)
3. [Permission query conditions](#3-permission-query-conditions)
4. [has_permission hooks](#4-has_permission-hooks)
5. [ignore_permissions usage](#5-ignore_permissions-usage)
6. [Cancel guards](#6-cancel-guards)
7. [Approval and segregation rules](#7-approval-and-segregation-rules)

---

## 1. Tenancy model

| Level | Mechanism |
|---|---|
| **Company** | ERPNext Company DocType. Every record carries `company`. Company is the tenant — no separate tenant field. |
| **Station** | AFMS Station DocType; an ERPNext Accounting Dimension. Every record carries `station`. |
| **Row-level** | Frappe User Permissions on Station. `permission_query_conditions` enforce station filtering on 18 DocTypes. |

A user permitted to Station A cannot list or open records belonging to Station B, even within the same Company.

---

## 2. Roles

The roles below appear in DocType and workspace permission rows. There is no `role.json` fixture; Frappe creates the roles from those permission rows. Role names are not yet consistent across the catalogue, design guide and code (review item R21, open); see [User Management §6](../10-administration/user-management.md#6-known-inconsistency-in-role-names).

| Role | Category | Typical access |
|---|---|---|
| **Forecourt Director** | Management | Full access across all stations; approves write-offs and shift corrections |
| **Forecourt Administrator** | Management | System configuration; user management |
| **Forecourt Accountant** | Management | Financial reports across stations; no shift editing |
| **Forecourt Investor** | Management | Read-only across assigned companies |
| **Area Manager** | Operations | Multi-station oversight; read + approve |
| **Business Executive** | Operations | Station-level executive oversight |
| **Station Manager** | Operations | Full access to assigned station; approves write-offs (Q-11) |
| **Assistant Station Manager** | Operations | Can close shifts with variance; cannot approve write-offs |
| **Forecourt Supervisor** | Operations | Can close shifts with variance; cannot approve write-offs |
| **Forecourt Sales Operator** | Operations | Shift data entry; no close |
| **Site Cashier** | Operations | Collections entry only |
| **Station Accountant** | Finance | Cashier reconciliation; banking reports |
| **Integration Service Account** | System | API access for payment feeds; no UI |

Write-off authority by role (decision Q-11, confirmed 2026-11-06):
- Supervisors and ASMs: may close a shift with a variance but **cannot** approve a write-off.
- Station Manager and Forecourt Director: may approve write-offs.

---

## 3. Permission query conditions

`permission_query_conditions` are defined in `forecourt/permissions.py` and registered in `hooks.py` for 18 DocTypes. They append a station filter to every list query so that users see only records for their permitted stations.

```python
# Pattern used for all 18 DocTypes:
def get_permission_query_conditions(user):
    stations = get_permitted_stations(user)
    if not stations:
        return "1=0"
    return f"`tabDocType`.station in ({frappe.db.escape(stations)})"
```

This runs for every list view, report, and `get_all` call — it cannot be bypassed from the client.

---

## 4. has_permission hooks

`has_permission` hooks return explicit `True` or `False` for every read/write/submit/cancel operation. They are registered in `hooks.py` and implemented in `forecourt/permissions.py`.

The v16 convention is explicit boolean returns — no `None` fall-through:

```python
def has_permission(doc, ptype, user):
    if ptype in ("read", "write"):
        return doc.station in get_permitted_stations(user)
    if ptype == "submit":
        return frappe.has_role("Station Manager", user)
    return False
```

---

## 5. ignore_permissions usage

`ignore_permissions=True` is used only in three places (CLAUDE.md §6):

| Location | Reason |
|---|---|
| `forecourt/posting/` | System-generated documents (Sales Invoice, Payment Entry, JE, Stock Reconciliation) posted on behalf of the shift; the user submitting the shift has no direct permission to create these in accounting modules |
| `forecourt/corrections/` | Director-approved corrections cancel and re-post documents; same rationale |
| `forecourt/setup/` | Records created as side effects of master creation (walk-in customer, tank warehouse, default accounts); governed by decision D34 (proposed) |

It is never used in controllers, hooks or report code.

---

## 6. Cancel guards

Cancel guards prevent direct cancellation of ERPNext documents generated by a closed shift. They are wired via `doc_events` in `hooks.py` on the `before_cancel` event:

| Document | Guard file | Status |
|---|---|---|
| Sales Invoice | `forecourt_shift/cancel_guards.py` | Wired |
| Payment Entry | `forecourt_shift/cancel_guards.py` | Wired |
| Delivery Note | `forecourt_shift/cancel_guards.py` | Wired |
| Journal Entry | `forecourt_shift/cancel_guards.py` | Wired |
| Stock Reconciliation | `forecourt_shift/cancel_guards.py` | Wired |
| Purchase Receipt | — | **Missing — audit gap REM-01 (P0)** |

When the guard fires, it checks for `frappe.flags.fms_correction`. If the flag is not set, it raises `FMS-C502`. Correction code in `corrections/native.py` sets the flag before cancelling.

---

## 7. Approval and segregation rules

| Rule | Code | Detail |
|---|---|---|
| Approver ≠ preparer | FMS-S116 | The user who submits a shift cannot be the approver in the Forecourt Shift Approval workflow |
| Write-off authority | Q-11 | Supervisors/ASMs close but cannot approve write-offs; only Station Manager / Forecourt Director can |
| Shift Correction requires director | FMS-C502 | No correction without Forecourt Director approval |
| Credit limit override requires approver | FMS-S107 | Credit sale over limit needs an approver override |

The approval workflow (`Forecourt Shift Approval`) manages `approval_state` only. It is separate from `status`, which is a data-derived field set by the controller (decision D19, confirmed 2026-10-20). See [Shift Operations § Status vs approval_state](../03-domain/shift-operations.md#2-status-vs-approval_state).

---

| | |
|---|---|
| **Previous** | [Integrations](integrations.md) |
| **Next** | [Deployment](deployment.md) |
| **Home** | [Documentation Home](../README.md) |
| **Related** | [Business Rules](../03-domain/business-rules.md) · [Setup Guide](../10-administration/setup-guide.md) |

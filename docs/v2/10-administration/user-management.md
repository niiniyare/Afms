# User Management

[Documentation Home](../README.md) › [Index](../INDEX.md) › Administration › User Management

| Field | Value |
|---|---|
| **Title** | User Management: Roles, Station Access and Workspaces |
| **ID** | DOC-10-002 |
| **Version** | 0.1 |
| **Status** | Draft |
| **Audience** | Forecourt administrators, system managers |
| **Last Reviewed** | Not yet reviewed |
| **Source** | docs/v1/catalogue.md §2.2, §2.5, §14.2; docs/v1/fms.md §14; role and workspace JSON in `forecourt/` (checked 2026-12-02) |
| **Related Decisions** | Q-11 (confirmed 2026-11-06); R21 (open) |
| **Related Documents** | [Security and Permissions](../04-architecture/security-and-permissions.md) · [Setup Guide](setup-guide.md) |

---

## Table of contents

1. [Creating a station user](#1-creating-a-station-user)
2. [Roles](#2-roles)
3. [Station and company access](#3-station-and-company-access)
4. [Approval rules](#4-approval-rules)
5. [Integration users](#5-integration-users)
6. [Known inconsistency in role names](#6-known-inconsistency-in-role-names)

---

## 1. Creating a station user

1. Create the **User** in Frappe.
2. Give the user the FMS role(s) for their job (section 2) and any standard ERPNext roles they need.
3. Add a **User Permission** on *Station* for each station they work at. Tick *Is Default* on their main station; the *New Shift* dialog uses it.
4. For cashiers, link the user to their **Employee** record (`user_id`). The Employee must have *Is Forecourt Cashier* set.
5. Turn on two-factor authentication for managers and above (design guide §14.3).

## 2. Roles

Persona-to-role mapping as planned in the catalogue (§2.5):

| Persona | Role(s) | Home workspace |
|---|---|---|
| Station manager | Station Manager, Assistant Station Manager | Forecourt |
| Shift supervisor | Forecourt Supervisor | Shifts |
| Cashier, sales operator | Site Cashier, Forecourt Sales Operator | My Shift (not built) |
| Accountant | Station Accountant | Forecourt Finance |
| Area manager | Area Manager | Forecourt Operations |
| Director, investor | Business Executive (catalogue); Forecourt Director, Forecourt Investor (design guide and code) | Forecourt Group |
| Administrator | Forecourt Administrator, System Manager | Forecourt Setup |
| Integration | Integration Service Account | none (API only) |

What each role can do on each DocType is set in the DocType permissions. See [Security and Permissions §2](../04-architecture/security-and-permissions.md#2-roles).

## 3. Station and company access

- **Station:** User Permissions on Station restrict managers and cashiers. Shifts, deliveries and invoices with the station dimension follow.
- **Company:** User Permissions on Company restrict directors and accountants.
- **Station Group:** area managers get permission on a Station Group; a permission hook expands it to every station under it.

## 4. Approval rules

| Action | Decided (Q-11, confirmed 2026-11-06) | Current code (checked 2026-12-02) |
|---|---|---|
| Close a shift | Supervisor, Station Manager, Assistant Station Manager, Forecourt Director | Submit permission: Supervisor, Assistant Station Manager, Station Manager, Area Manager, Forecourt Director, Forecourt Administrator |
| Approve write-offs (shift approval) | Station Manager, Forecourt Director | Workflow *Forecourt Shift Approval*: Area Manager only |
| Approve a Shift Correction | Director | Workflow *Shift Correction Approval*: Forecourt Director |
| Approve a shift or correction you prepared | Nobody: approver and preparer must differ | Checked in code (FMS-S116 gate; FMS-C501 on corrections) |

The differences between the decided rules and the code are recorded in [Known Gaps](../01-project/known-gaps.md) G-09.

Open point: whether the Assistant Station Manager may approve write-offs. Default is *No* until the owner confirms.

## 5. Integration users

Create one service user per integration (for example a mobile money callback, a fiscal adapter), with the *Integration Service Account* role. Do not share one privileged account. Provider credentials go in site config or encrypted Password fields, never in fixtures.

## 6. Known inconsistency in role names

The role names are not yet consistent across sources (review item **R21** from `fms-nonfuel.md`, open):

| Source | Names used |
|---|---|
| Catalogue §2.2 | Business Executive, Station Accountant, Forecourt Supervisor, Site Cashier, … |
| Design guide §14.1 | Forecourt Director, Forecourt Investor, Area Manager, Forecourt Administrator, Forecourt Cashier |
| Code (DocType and workspace JSON, checked 2026-12-02) | Both sets, plus *Forecourt Accountant* and one *Supervisor* row |

There is no `role.json` fixture; roles come from the permission rows in DocType JSON. Until R21 is settled, give users the role names their workspace and DocTypes actually check. See [Known Gaps](../01-project/known-gaps.md).

---

| | |
|---|---|
| **Previous** | [Setup Guide](setup-guide.md) |
| **Next** | [Operations Runbooks](../11-operations/runbooks.md) |
| **Parent** | [Documentation Index](../INDEX.md) |
| **Home** | [Documentation Home](../README.md) |
| **Related** | [Security and Permissions](../04-architecture/security-and-permissions.md) · [Open Decisions](../01-project/governance/open-decisions.md) |

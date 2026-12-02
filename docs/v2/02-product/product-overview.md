# Product Overview

[Documentation Home](../README.md) › [Index](../INDEX.md) › Product › Product Overview

| Field | Value |
|---|---|
| **Title** | AFMS Product Overview |
| **ID** | DOC-02-001 |
| **Status** | Implemented |
| **Audience** | Company owners, directors, stakeholders, product owners, business analysts |
| **Last Reviewed** | 2026-12-01 |
| **Source** | docs/v1/fms.md §1–§3; CLAUDE.md §1–§2 |
| **Related Documents** | [Scope and Roadmap](scope-and-roadmap.md) · [Glossary](glossary.md) · [Forecourt Operations](../03-domain/forecourt-operations.md) |

---

## Table of contents

1. [What AFMS does](#1-what-afms-does)
2. [Who uses AFMS](#2-who-uses-afms)
3. [What it integrates with](#3-what-it-integrates-with)
4. [Design principles](#4-design-principles)
5. [Operating modes](#5-operating-modes)
6. [MVP scope](#6-mvp-scope)
7. [Deferred and proposed scope](#7-deferred-and-proposed-scope)

---

## 1. What AFMS does

AFMS is a forecourt (fuel station) management application that answers three questions at every shift close:

1. **Is the fuel all there?** The system compares meter readings, tank dips and delivery records. Any discrepancy (tank variance or meter drift) is flagged, explained and approved before the shift can close.

2. **Is the money all there?** Every cashier's expected income (from fuel sold at posted prices) is compared against their accounted income (cash counted, mobile money received, card slips, credit slips). Any difference is a shortage or excess that must be resolved before close.

3. **What did we earn, owe and are owed?** At shift close, the system automatically posts Sales Invoices (fuel sold, credit customers), Payment Entries (mobile money, card, cash), Journal Entries (expenses, shortages) and Stock Reconciliations (tank variance). Directors see accurate group financial statements without any manual journal entry.

AFMS is built on **Frappe Framework v16** and **ERPNext v16**. It extends ERPNext through custom fields and event hooks — it never modifies ERPNext core code. All accounting and stock is handled by native ERPNext documents.

---

## 2. Who uses AFMS

| Role | What they do in AFMS |
|---|---|
| **Forecourt Director** | Monitors all stations; approves write-offs and shift corrections; reviews group reports |
| **Station Manager** | Closes shifts; reviews cashier balances; approves normal variances |
| **Supervisor** | Assists with shift close; can close shifts below the write-off threshold |
| **Cashier / attendant** | Records meter readings during the shift; counts cash at shift end |
| **Station Accountant** | Posts GRNs (fuel deliveries), bank reconciliation, period close |
| **Business Executive / Investor** | Read-only view of group dashboards and reports across companies |
| **System administrator** | Installs and configures the system; manages users and permissions |

---

## 3. What it integrates with

| System | Integration type | Status |
|---|---|---|
| ERPNext | Core platform (accounting, stock, purchasing) | Built |
| Mobile money (M-Pesa, etc.) | Payment Feed Entry via Integration Inbox; jurisdiction-neutral adapter | Built |
| Bank statements | CSV/file import; statement reconciliation | Built |
| Fiscal device (eTIMS and others) | Fiscal adapter hooked on Sales Invoice submit | Built |
| Pump controllers (FCC, PTS-2, DOMS) | Mode B: FCC Transaction via edge bridge (Proposed) | Proposed |
| PDQ / POS terminal app | Mode B: REST API for per-sale posting (Proposed) | Proposed |

---

## 4. Design principles

From [docs/v1/fms.md §2](../../v1/fms.md). These principles govern every feature decision.

| ID | Principle | Key implication |
|---|---|---|
| P1 | **The meter is the authority** | Metered volume is the source of truth for fuel sold. Neither the cashier nor the manager can override it. |
| P2 | **Payments are never split by product** | One mobile money payment for diesel and an oil bottle is never split. The cashier's total balance is what is reconciled. |
| P3 | **Exactness, then attribution** | Mobile money and card payments are matched exactly to the cashier's invoices. Cash is the residual. |
| P4 | **The shift is the unit of accountability** | All reconciliation, variance and financial documents belong to one shift. |
| P5 | **Enter once** | Anything the system knows (openings, roster, prices, GRNs, POS sales, imported payments) is pulled in automatically. The manager types only what the system cannot derive. |
| P6 | **Every variance is cleared before close** | No shift can close with an unresolved variance. All differences have a resolution line. |
| P7 | **Closed shifts are corrected, never edited** | A submitted shift cannot be edited. All corrections go through Shift Correction with director approval. |
| P8 | **The numbers must be explainable** | Every figure on the form shows its formula. Managers can trace any number to its source. |
| P9 | **The system does the posting** | Managers type counts and readings. The system builds all ERPNext documents. No accountant builds shift invoices by hand. |

---

## 5. Operating modes

### Mode A — Count-based (manual forecourt, current)

This is the default mode for all stations. The cashier or manager types meter readings, tank dips, cash counts and credit slips. The system derives:
- **Fuel sold** from closing meters minus opening meters, times the price per litre.
- **Cash expected** from fuel sold (and other sales) at the stated prices.
- **Tank variance** from the closing dip minus the expected book balance.

Posting happens at shift close, one transaction per shift.

### Mode B — Transaction-based (automated forecourt, Proposed)

Mode B is designed for stations with a pump controller (FCC) and a PDQ/POS app on an Android payment terminal. Each sale is posted in real time as the customer pays. The shift close only posts what the sales records do not explain.

**Mode B is Proposed** — not built. It depends on decisions D53–D62 being confirmed by the owner.

See [docs/v1/fms-nonfuel.md §4](../../v1/fms-nonfuel.md) for the full two-mode design.

---

## 6. MVP scope

The minimum viable product covers:

- Full fuel shift management (meter readings, tank dips, deliveries, own use, tank transfers)
- Cashier accountability for fuel sales with all payment types (cash, mobile money, card, credit)
- Atomic shift close posting all required ERPNext documents
- Approval workflow and shift correction
- Mobile money and bank statement import
- Fiscal adapter integration
- Group reporting (60+ Script Reports)
- Multi-company, multi-station with station-level row filtering
- Workspaces and dashboards for all roles

---

## 7. Deferred and proposed scope

| Feature | Status | Decision required |
|---|---|---|
| Non-fuel / dry stock (Mode A) | Proposed | D37–D50 formal acceptance |
| Services module (car wash, tyre work) | Proposed | D53–D54 |
| LPG cylinder exchange | Proposed | From fms-nonfuel.md §12 |
| Mode B transaction-based operations | Proposed | D53–D62 |
| Loyalty, promotions, commissions | Proposed | No decision number yet |
| HRMS salary deduction for shortages | Proposed | D2 (HRMS installation) |
| CI/CD pipeline | Not started | No decision required |
| Staging/production deployment | Not started | D1 (deployment model) |

---

| | |
|---|---|
| **Previous** | [Known Gaps](../01-project/known-gaps.md) |
| **Next** | [Scope and Roadmap](scope-and-roadmap.md) |
| **Home** | [Documentation Home](../README.md) |
| **Related** | [Forecourt Operations](../03-domain/forecourt-operations.md) · [Glossary](glossary.md) |

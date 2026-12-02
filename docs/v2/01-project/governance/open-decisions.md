# Open Decisions

[Documentation Home](../../README.md) › [Index](../../INDEX.md) › Project › Open Decisions

| Field | Value |
|---|---|
| **Title** | AFMS Open Decisions |
| **ID** | DOC-01-003 |
| **Status** | Implemented |
| **Audience** | Owner, project managers |
| **Last Reviewed** | 2026-12-01 |
| **Related Documents** | [Decision Register](decision-register.md) |

Decisions in this list require explicit owner sign-off before the related work can proceed. When a decision is made, move it to the [Decision Register](decision-register.md) with status DECIDED and the date.

---

## Table of contents

1. [Architecture decisions (open)](#1-architecture-decisions-open)
2. [UX decisions (open)](#2-ux-decisions-open)
3. [Non-fuel proposals (pending formal acceptance)](#3-non-fuel-proposals-pending-formal-acceptance)

---

## 1. Architecture decisions (open)

### D1 · Deployment model

**Blocking:** FMS-M01 (staging server), FMS-M03 (production server)

**Options:**

| Option | Description | Best for |
|---|---|---|
| A — Shared site | All companies and stations in one Frappe site | Company-owned networks; lowest cost |
| B — Separate sites + group site | One site per company/dealer; group site holds summaries | Independent dealers; different jurisdictions |
| Mix | Company-owned stations on one site; each dealer on their own | Phased growth |

**Recommendation:** Frappe Cloud, shared site (Option A), single company for pilot. Migrate to Option B later if independent dealers join.

**To decide:** Which option? Which hosting platform (Frappe Cloud / VPS / Docker)?

---

### D2 · HRMS installation

**Blocking:** Payroll-related shortage recovery; any HR integration

**Options:**
- **Yes** — Install HRMS v16. Cashier shortages can be recovered via HRMS Additional Salary (salary deduction in next pay run).
- **No** — Do not install HRMS. Shortages recovered via cash Payment Entry against Staff Shortage Receivable account.

**To decide:** Install HRMS? Yes / No.

---

### D16 · Cashier shortage recovery method

**Depends on:** D2

**Options:**
- **Via HRMS Additional Salary** — requires HRMS installed (D2 = Yes)
- **Via cash repayment** — cashier pays back by Payment Entry against Staff Shortage Receivable
- **Both** — manager chooses per case

**Current code:** Cash repayment only. HRMS deduction not built.

---

### D17 · Account type for Staff Shortage Receivable

**Blocking:** FMS-C03 (site setup)

The account used for cashier shortages must accept party type *Employee*. The exact account type that permits this in ERPNext depends on the chart of accounts installed.

**To decide:** Confirm during site setup in C03. No code action required; purely a configuration decision.

---

## 2. UX decisions (open)

The following questions from [docs/v1/ui-ux-design-guide.md](../../../v1/ui-ux-design-guide.md) §25.2 require owner decisions before the related UI work can proceed. These are listed as Q-01 through Q-18 in that document.

| Question | Topic | Blocking |
|---|---|---|
| Q-01 | Shift list: show or hide closing readings column by default | Shift list view UX |
| Q-02 | Mobile optimisation priority: tablet first vs phone first | Responsive layout |
| Q-03 | Dark mode support: include or defer | Theme work |
| Q-04 | Station switcher: global header vs workspace-level | Navigation |
| Q-05 | Cash count grid: denomination breakdown visible by default or collapsed | Cash count UX |
| Q-06 | Approval email: format and depth of shift summary | Notification templates |
| Q-07 | Leak/loss signal thresholds (default tolerance for WET-04) | Wetstock report |
| Q-08 | Price variance gate: block or warn on price discrepancy above X% | PRC-05 report |
| Q-09 | Shift correction: free-text reason or structured reason code | Correction form |
| Q-10 | Handover dip: mandatory or optional mid-shift | Shift form |
| Q-14 | Print format for the shift summary | Print format |
| Q-15 | Cashier statement: show running total or totals only | Cashier report |
| Q-16 | Credit customer monthly invoice mode vs per-shift | Credit flow (D26) |
| Q-17 | Forecourt Investor role: read-only across companies or per company | Permissions |
| Q-18 | Station comparison report: stations as columns or rows | SAL-06 report |
| UX-23 | Status colour scheme | DEFERRED — add review task after workspace redesign |

For the full question text and options, see [docs/v1/ui-ux-design-guide.md](../../../v1/ui-ux-design-guide.md) §25.2.

---

## 3. Non-fuel proposals (pending formal acceptance)

[docs/v1/fms-nonfuel.md](../../../v1/fms-nonfuel.md) is a comprehensive design proposal (v0.2, 2026-11-06) for non-fuel sales, dry stock management, services (car wash, tyre work), LPG and Mode B transaction-based operations.

**D37** (dry stock count model), **D39** (service job auto-fill), **D51** (Dry Stock Ledger Entry) and **D52** (Station Stock Location) were confirmed on 2026-11-06 ([docs/v1/decisions.md](../../../v1/decisions.md)). The other 22 decisions in D38–D62 are PROPOSED and not formally accepted.

**To formally accept the non-fuel proposal:** the owner must review fms-nonfuel.md and sign off on the following decision groups:

| Group | Decisions | Key questions |
|---|---|---|
| Dry stock management | D38, D40–D50 | Count classes, frequencies, tolerances, blind count, back-dating protection |
| Service jobs (Mode A) | D53 | Capture mode per stream per station |
| Station Stock Locations | — (D52 decided 2026-11-06) | Not built; task FMS-S02 is proposed |
| Mode B (transaction-based) | D53–D62 | PDQ/POS app, FCC Transaction, offline queue, fiscal per sale |
| LPG cylinder exchange | D56 (from §12) | Deposit model, empty return flow |
| Services module | D53–D54 | Full Forecourt Services module (car wash, tyre) |

Until formally accepted, **no FMS-Q series tasks start.**

---


| | |
|---|---|
| **Previous** | [Decision Register](decision-register.md) |
| **Next** | [Implementation Status](../implementation-status.md) |
| **Parent** | [Project Overview](../project-overview.md) |
| **Home** | [Documentation Home](../../README.md) |

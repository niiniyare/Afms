# Cashier Guide

[Documentation Home](../README.md) › [Index](../INDEX.md) › User Guides › Cashier Guide

| Field | Value |
|---|---|
| **Title** | Cashier Guide: Accounting for Your Shift |
| **ID** | DOC-09-003 |
| **Version** | 0.1 |
| **Status** | Draft |
| **Audience** | Cashiers, attendants, station managers who count cash |
| **Last Reviewed** | Not yet reviewed |
| **Source** | docs/v1/fms.md §7; docs/v1/ui-ux-design-guide.md §10.6, §12.6 |
| **Related Decisions** | D16, D17, D21, D27 (all proposed) |
| **Related Documents** | [Shift Management](shift-management.md) · [Cashier and Financial](../03-domain/cashier-and-financial.md) |

> **Draft.** In the current build cashiers do not have their own workspace. The planned **My Shift** workspace and the handheld cashier app (backlog epic P3) are not built. Today the station manager enters the cash count on the shift.

---

## Table of contents

1. [What you are accountable for](#1-what-you-are-accountable-for)
2. [How your balance is worked out](#2-how-your-balance-is-worked-out)
3. [At the end of your shift](#3-at-the-end-of-your-shift)
4. [If you are short or over](#4-if-you-are-short-or-over)
5. [Things that count against you](#5-things-that-count-against-you)

---

## 1. What you are accountable for

You are accountable for the money from every nozzle assigned to you in the shift. If you collect for several attendants, all their nozzles are assigned to you; the attendants carry no balance.

Your company may call this role *Salesperson* instead of *Cashier*.

## 2. How your balance is worked out

```
EXPECTED  = fuel sold on your nozzles × price
          + items you sold (not already paid on a POS invoice)
          + old debts customers paid to you

ACCOUNTED = cash counted − your opening float
          + mobile money received
          + card payments
          + credit slips
          + vouchers
          + expenses paid out (with receipts)
          + cash drops to the safe

DIFFERENCE = ACCOUNTED − EXPECTED
             below zero = short, above zero = over
```

The full rules are in [Cashier and Financial §2](../03-domain/cashier-and-financial.md#2-expected-vs-accounted-formula).

## 3. At the end of your shift

1. Count your cash **per currency**, including your float. AFMS subtracts the float.
2. Hand over credit slips, voucher slips and expense receipts.
3. Your mobile money and card payments are imported from the provider statements. Check that none are missing.
4. If an old debt was paid to you by mobile money or card, tell the manager so the row is marked *Debt Receipt*. It is then not counted twice.

## 4. If you are short or over

| Result | What happens |
|---|---|
| **Balanced** | Nothing to do. |
| **Short** | The manager adds a resolution: *Charge to cashier* or *Write off*. A write-off above the small-difference limit needs approval. A charge is posted to your staff receivable account and recovered by cash repayment or, where HRMS is used, a salary deduction (D16, proposed). |
| **Over** | The excess is recorded as *Cash Over* income. Repeated excesses are flagged for review. |

The shift cannot close until every difference has a resolution. If the cause is found later, it is fixed with a Shift Correction, never by editing the closed shift.

The **Cashier Statement** report shows your running balance.

## 5. Things that count against you

Reports flag patterns for the area manager: frequent shortages, much less mobile money than colleagues, high pump test volumes, and tank losses on shifts you worked. See [docs/v1/fms.md §7.4](../../v1/fms.md#74-cashier-performance-and-fraud-signals).

---

| | |
|---|---|
| **Previous** | [Shift Management](shift-management.md) |
| **Next** | [Accountant Guide](accountant-guide.md) |
| **Parent** | [Documentation Index](../INDEX.md) |
| **Home** | [Documentation Home](../README.md) |
| **Related** | [Cashier and Financial](../03-domain/cashier-and-financial.md) |

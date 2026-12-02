# Forecourt Operations

[Documentation Home](../README.md) › [Index](../INDEX.md) › Domain › Forecourt Operations

| Field | Value |
|---|---|
| **Title** | Forecourt Operations Domain |
| **ID** | DOC-03-001 |
| **Status** | Implemented |
| **Audience** | Business analysts, developers, station managers, trainers |
| **Last Reviewed** | 2026-12-01 |
| **Source** | docs/v1/fms.md §1–§2 |
| **Related Documents** | [Wetstock Management](wetstock-management.md) · [Shift Operations](shift-operations.md) · [Cashier and Financial](cashier-and-financial.md) |

---

## Table of contents

1. [What happens at a fuel station](#1-what-happens-at-a-fuel-station)
2. [The accountability chain](#2-the-accountability-chain)
3. [The three questions](#3-the-three-questions)
4. [The shift lifecycle](#4-the-shift-lifecycle)
5. [What goes wrong and how AFMS prevents it](#5-what-goes-wrong-and-how-afms-prevents-it)

---

## 1. What happens at a fuel station

A busy fuel station serves hundreds of customers per hour. The core daily cycle:

1. **Shift opens.** The incoming cashier records the opening meter reading on each nozzle they will work. The opening dip in each tank is confirmed. The price in force is recorded.

2. **Customers are served.** The attendant or pump operator selects the product, dispenses fuel, and collects payment. Mobile money, cash or card.

3. **Deliveries arrive.** A supplier lorry delivers fuel. The station manager measures the tank before and after delivery (delivery dips), posts the GRN (Purchase Receipt) in ERPNext.

4. **Shift closes.** The closing cashier records closing meter readings and tank dips, counts the cash, confirms mobile money received and credit slips issued, then submits the shift. The system validates everything, posts all ERPNext documents, and writes the five FMS ledger entries.

5. **Manager reviews and approves.** The supervisor or manager reviews the shift totals, confirms any variances are explained, and approves the shift if the approval workflow is active.

---

## 2. The accountability chain

```
Company
  └── Station (Accounting Dimension)
        ├── Fuel Tank → Tank Dip → Wetstock Ledger Entry
        ├── Island → Pump → Nozzle → Meter Readings → Nozzle Ledger Entry
        └── Forecourt Shift
              ├── Shift Cashier (one per cashier on duty)
              │     ├── Shift Collection (each payment)
              │     ├── Shift Credit Sale (each credit slip)
              │     └── Cashier Ledger Entry
              ├── Shift Tank Dip (one per tank)
              └── Sales Ledger Entry
```

Each shift carries `company`, `station` and all generated documents carry `fms_forecourt_shift`. This chain makes every litre and every shilling traceable.

---

## 3. The three questions

**Q1: Is the fuel all there?**

For each tank, compare:
- Opening dip (what the tank had at shift start)
- Plus deliveries (from submitted GRNs)
- Minus fuel dispensed (from meter readings × calibration)
- Minus own use (Fuel Own Use stock entries)
- Plus or minus tank transfers

The result is the **expected closing stock**. The actual **closing dip** must match it within the tolerance. Any difference is a **tank variance** that requires a reason before the shift can close.

**Q2: Is the money all there?**

For each cashier, compare:
- **Expected**: litres sold × price on their nozzles, plus service sales, credit recovered
- **Accounted**: cash counted (less float), mobile money, card, credit slips, expense receipts, cash drops

The difference is the cashier's **shortage** (negative) or **excess** (positive). It must be resolved before close.

**Q3: What did we earn, owe and are owed?**

The system posts:
- Sales Invoices (one per credit customer + one walk-in invoice for cash/mobile/card customers)
- Payment Entries (one per mobile money transaction, one per card batch, one for cash)
- Journal Entries (expenses paid out, cashier shortages to Staff Shortage Receivable)
- Stock Reconciliation (tank variance to Fuel Stock Variance account)

The station manager never builds these by hand.

---

## 4. The shift lifecycle

```
NEW SHIFT
  │
  ├── [create.py] Pre-fill from template: opening meters, dips, roster, prices
  │
  ├── During shift: cashier types closing meters, adds collections, credit slips
  │
  ├── [close.py] Close Shift:
  │     ├── Run gates (before_submit): check all variances resolved
  │     ├── Post atomic transaction:
  │     │     ├── Sales Invoices (credit customers + walk-in)
  │     │     ├── Payment Entries (mobile money, card, cash)
  │     │     ├── Journal Entries (expenses, shortages)
  │     │     ├── Stock Reconciliation (tank variance)
  │     │     └── Write FMS ledger rows (Wetstock, Nozzle, Sales, Cashier)
  │     └── Set status = Closed
  │
  └── [workflow] Approval:
        ├── approval_state = Not Required → done
        ├── approval_state = Pending Approval → waiting for manager/director
        └── approval_state = Approved → shift fully complete
```

After submission, the shift and all its generated documents are **immutable**. Changes go through Shift Correction with director approval (see [Shift Operations](shift-operations.md)).

---

## 5. What goes wrong and how AFMS prevents it

| Risk | AFMS control |
|---|---|
| Cashier omits mobile money receipts | Mobile money imported from provider; unassigned feed entries block close (FMS-S111) |
| Dip reading entered incorrectly | Calibration chart validates depth; a tank rise with no GRN blocks close (FMS-T203) |
| Fuel dispensed but not recorded (nozzle reading missing) | Opening readings pre-filled; shift cannot close if any nozzle has no closing reading |
| Cashier shortage hidden by writing off a tank | Write-offs require a resolution type and an approver above the tolerance |
| Credit sale for more litres than the nozzle dispensed | FMS-S108 blocks the close if credit litres exceed metered litres for the product |
| Closed shift edited | ERPNext documents refuse cancellation unless `frappe.flags.fms_correction` is set by correction code |
| Duplicate mobile money reference | FMS-S114 blocks the shift if the same payment reference appears twice |

For the full gate list, see [Shift Operations](shift-operations.md) and [Error Codes](../12-reference/error-codes.md).

---

| | |
|---|---|
| **Previous** | [Glossary](../02-product/glossary.md) |
| **Next** | [Wetstock Management](wetstock-management.md) |
| **Home** | [Documentation Home](../README.md) |
| **Related** | [Shift Operations](shift-operations.md) · [Business Rules](business-rules.md) |

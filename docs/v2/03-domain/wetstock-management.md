# Wetstock Management

[Documentation Home](../README.md) › [Index](../INDEX.md) › Domain › Wetstock Management

| Field | Value |
|---|---|
| **Title** | Wetstock Management |
| **ID** | DOC-03-002 |
| **Status** | Implemented |
| **Audience** | Developers, station managers, QA |
| **Last Reviewed** | 2026-12-01 |
| **Source** | docs/v1/fms.md §5 |
| **Related Decisions** | None specific |
| **Related Documents** | [Shift Operations](shift-operations.md) · [Error Codes](../12-reference/error-codes.md) |

---

## Table of contents

1. [Tank reconciliation formula](#1-tank-reconciliation-formula)
2. [Meter types and sales basis](#2-meter-types-and-sales-basis)
3. [Tank dip types](#3-tank-dip-types)
4. [Fuel GRN flow](#4-fuel-grn-flow)
5. [Variance types and tolerances](#5-variance-types-and-tolerances)
6. [Own use recording](#6-own-use-recording)
7. [Tank transfers](#7-tank-transfers)
8. [Reconciliation flow diagram](#8-reconciliation-flow-diagram)

---

## 1. Tank reconciliation formula

For each tank at shift close:

```
Opening stock (litres)
+ Receipts (from submitted GRNs in the shift window)
− Sales (metered litres on nozzles drawing from this tank)
− Own use (Fuel Own Use Stock Entries in the window)
± Transfers (Material Transfer Stock Entries: in positive, out negative)
= Expected closing stock

Variance = Closing dip − Expected closing stock
```

A **positive variance** (more in the tank than expected) means fuel appeared from somewhere — typically an unposted GRN. The gate FMS-T203 blocks the shift.

A **negative variance** (less fuel than expected) means a loss — meter fault, spillage, theft or temperature. Must be explained with a Variance Reason before close (FMS-S106).

The system posts a **Stock Reconciliation** at shift close to bring the ERPNext tank warehouse balance to the dip level, posting the variance to the Fuel Stock Variance account.

**Source:** `calc/reconciliation.py` — no `frappe` imports; pure Python, fully unit-tested.

---

## 2. Meter types and sales basis

Each nozzle can carry up to three meter readings per shift:

| Meter type | Field prefix | Description |
|---|---|---|
| E-cash | `ecash_` | Electronic cash totaliser — counts currency units |
| E-vol | `evol_` | Electronic volume totaliser — counts litres |
| M-vol | `mvol_` | Mechanical volume totaliser — physical counter on the dispenser |

**Sales basis** determines which meter drives the fuel sold calculation:

| Basis | Meaning |
|---|---|
| `E-cash` (default) | Use E-cash delta × price |
| `E-vol` | Use E-vol delta × price |
| `M-vol` | Use M-vol delta × price |
| `Highest` | Use whichever of E-cash and E-vol gives the higher result |

Set per station in Forecourt Company Settings; can be overridden per nozzle. Computed by `calc/meters.py`.

**Rollover:** When a totaliser wraps from its maximum back to zero (e.g. 999999.99 → 0.00), the cashier ticks the Rollover flag on the meter reading row. The system computes: `delta = (max_value − opening) + closing`.

**Drift:** Difference between E-cash and E-vol (or M-vol) on the same nozzle. Beyond tolerance triggers FMS-W103. Computed by `calc/drift.py`.

---

## 3. Tank dip types

| Dip type | When | DocType |
|---|---|---|
| Opening dip | First dip of a shift (pre-filled from previous closing or manually entered) | Shift Tank Dip child table |
| Closing dip | End of shift | Shift Tank Dip child table |
| Spot dip | Manager or area manager, unannounced, any time | Tank Dip (standalone, submittable) |
| Handover dip | When a tank is handed over between cashiers mid-shift | Shift Tank Dip, type *Handover* |
| Delivery dip | Before and after a fuel delivery | GRN Delivery Dip (child table on Purchase Receipt) |

Dip entry mode per tank and station:
- **Chart mode** — depth in millimetres, converted to litres via the Tank Calibration Chart.
- **Direct mode** — litres entered directly (no chart required).

---

## 4. Fuel GRN flow

The FMS never creates Purchase Receipts. It adds delivery dips to the GRN form and reads submitted GRNs.

```
1. Lorry arrives at station
2. Manager takes a "before delivery" dip for each tank receiving fuel
3. Delivery happens
4. Manager takes an "after delivery" dip
5. Manager opens the Purchase Receipt (GRN) in ERPNext
6. FMS adds a GRN Delivery Dip child table to the GRN
7. Manager enters: before dip, after dip, delivery volume (from bill of lading)
8. AFMS validates: delivery dip difference must equal ± tolerance of billed quantity (FMS-T205, FMS-T206)
9. Manager submits the GRN
10. FMS on_submit hook writes a Wetstock Ledger Entry (entry_type = Delivery)
11. The delivered quantity appears in the shift's Receipts (B) for the affected tanks
```

A **draft GRN** in the shift window blocks the shift close (FMS-T204). The GRN must be submitted or cancelled first.

---

## 5. Variance types and tolerances

Tolerances are set in Forecourt Company Settings or per product. The design guide §5.6 describes the tolerance model.

| Situation | Error code | Action required |
|---|---|---|
| Closing variance within tolerance | None | Auto-cleared; no action |
| Closing variance outside tolerance, no reason | FMS-S106 | Add a Variance Reason on the resolution row |
| Tank rose with no submitted GRN | FMS-T203 | Post or submit the GRN, or record a count gain |
| Draft GRN in window | FMS-T204 | Submit or cancel the GRN |
| Delivery shortage beyond tolerance | FMS-T205 | Record reason or raise supplier claim |
| GRN missing delivery dip for required tank | FMS-T206 | Add the dip to the GRN |

Variance reasons (seeded as fixtures): Dip error, Suspected leak, Suspected theft, Meter fault, Temperature, Delivery, Counting error, Drive-off (cashier), Spillage (tank), Unknown.

---

## 6. Own use recording

The station uses its own fuel for the company vehicle, generators or the forecourt itself. This reduces the tank balance without being a customer sale.

**Document:** Fuel Own Use Stock Entry (ERPNext Stock Entry, type *Fuel Own Use*).

Required fields: Station, Fuel Tank, nozzle (optional), purpose (from Own Use Purpose master), shift reference, narration, quantity.

A **draft Fuel Own Use** entry in the shift window blocks the shift close (FMS-S113).

---

## 7. Tank transfers

Fuel moved between tanks at the same station, or from one station to another, is an ERPNext Stock Entry (Material Transfer) tagged with `fms_station`.

The transfer appears in the shift's reconciliation as:
- A **positive receipt** for the destination tank.
- A **negative outflow** for the source tank.

---

## 8. Reconciliation flow diagram

```mermaid
flowchart TD
    A[Shift opens\nOpening dip = last closing dip] --> B[Fuel dispensed\nMeter readings recorded]
    B --> C{GRN received?}
    C -- Yes --> D[Post GRN\nDelivery dips entered]
    C -- No --> E[Continue]
    D --> E
    E --> F[Own use / transfers\nStock Entries posted]
    F --> G[Shift close\nClosing dip entered]
    G --> H["calc/reconciliation.py\nExpected = Opening + GRN − Sales − OwnUse ± Transfers"]
    H --> I{Variance?}
    I -- Within tolerance --> J[Auto-clear]
    I -- Outside tolerance --> K[Manager adds Variance Reason\nApproval if large]
    J --> L[Post Stock Reconciliation\nSet tank warehouse = closing dip]
    K --> L
    L --> M[Write Wetstock Ledger Entry]
```

---

| | |
|---|---|
| **Previous** | [Forecourt Operations](forecourt-operations.md) |
| **Next** | [Shift Operations](shift-operations.md) |
| **Home** | [Documentation Home](../README.md) |
| **Related** | [Error Codes](../12-reference/error-codes.md) |

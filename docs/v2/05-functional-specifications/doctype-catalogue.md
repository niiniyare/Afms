# DocType Catalogue

[Documentation Home](../README.md) › [Index](../INDEX.md) › Functional Specifications › DocType Catalogue

| Field | Value |
|---|---|
| **Title** | DocType Catalogue |
| **ID** | DOC-05-001 |
| **Status** | Implemented |
| **Audience** | Developers, QA, AI coding agents |
| **Last Reviewed** | 2026-12-01 |
| **Source** | docs/v1/catalogue.md v1.2 |
| **Related Documents** | [Architecture Overview](../04-architecture/architecture-overview.md) · [Data Model](../04-architecture/data-model.md) · [Outputs and Listings](outputs-and-listings.md) |

---

> **Authoritative source:** `docs/v1/catalogue.md` is the canonical DocType catalogue (v1.2, 2026-11-06). It contains exact field names, attribute flags, permission tables, naming rules, child table definitions, and workspace layouts.
>
> This document is a **navigational summary** — module overview, dependency order, and quick reference. For exact field definitions, always consult `docs/v1/catalogue.md`.
>
> If this document and `docs/v1/catalogue.md` disagree on a **name**, the catalogue wins.

---

## Table of contents

1. [Naming conventions](#1-naming-conventions)
2. [Module summary](#2-module-summary)
3. [Dependency order](#3-dependency-order)
4. [DocType quick reference](#4-doctype-quick-reference)
5. [Custom fields on ERPNext DocTypes](#5-custom-fields-on-erpnext-doctypes)
6. [ERPNext DocTypes used by AFMS](#6-erpnext-doctypes-used-by-afms)

---

## 1. Naming conventions

| Rule | Example |
|---|---|
| DocType names: singular, Title Case, prefix only when clashing with ERPNext | `Forecourt Shift` (avoids clash with HRMS `Shift Type`), `Fuel Tank`, `Nozzle` |
| Child tables: start with parent's short name | `Shift Meter Reading`, `Tank Calibration Row` |
| Field names: `snake_case`, unit in name where useful | `capacity_l`, `dip_mm`, `variance_pct` |
| Custom fields on ERPNext DocTypes: `fms_` prefix | `fms_forecourt_shift`, `fms_is_fuel` |
| Document names: include globally unique station code | `SH-KE-NBO-WSTL-2026-00042` |

---

## 2. Module summary

| Module | Folder | DocTypes |
|---|---|---|
| Forecourt Setup | `forecourt/forecourt_setup/` | Settings, Station, Station Group, Variance Reason, Expense Type, Own Use Purpose |
| Wetstock | `forecourt/wetstock/` | Fuel Tank, Tank Calibration Chart, Island, Pump, Nozzle, Meter Change, Tank Dip, Tank Transfer, GRN Delivery Dip, Wetstock Ledger Entry |
| Forecourt Shift | `forecourt/forecourt_shift/` | Forecourt Shift Template, Fuel Price Change, Forecourt Shift (+ all child tables), Shift Correction |
| Forecourt Finance | `forecourt/forecourt_finance/` | Customer Vehicle, Nozzle Ledger Entry, Sales Ledger Entry, Cashier Ledger Entry |
| Forecourt Integrations | `forecourt/forecourt_integrations/` | Payment Provider, Integration Inbox, Payment Feed Entry, Payment Import Batch |
| **(P) Forecourt Services** | `forecourt/forecourt_services/` | Service Type, Service Job (not yet built — decision D52) |

**(P)** = Proposed, awaiting confirmation.

---

## 3. Dependency order

DocTypes are built from least to most dependent. The order is also the task build order.

```
Level 0  Forecourt Settings · Forecourt Company Settings · Station Group
         Variance Reason · Expense Type · Own Use Purpose · Payment Provider
            │
Level 1  Station (+ Station Till Account, Station Payment Terminal)
            │
Level 2  Fuel Tank · Island · Pump · Customer Vehicle
            │
Level 3  Tank Calibration Chart (+ Tank Calibration Row) · Nozzle
            │
Level 4  Forecourt Shift Template (+ Shift Template Cashier, Shift Template Nozzle)
         Fuel Price Change · Meter Change · Tank Dip · Tank Transfer
         GRN Delivery Dip (child table on Purchase Receipt)
            │
Level 5  Forecourt Shift (+ Shift Price, Shift Meter Reading, Shift Tank Dip,
         Shift Cashier, Shift Cash Count, Shift Credit Sale, Shift Item Sale,
         Shift Collection, Shift Resolution)
            │
Level 6  Wetstock Ledger Entry · Nozzle Ledger Entry · Sales Ledger Entry
         Cashier Ledger Entry · Shift Correction
            │
         (P) Dry Stock Ledger Entry (D51 decided 2026-11-06, not yet built)
```

---

## 4. DocType quick reference

### Forecourt Setup

| DocType | Kind | Purpose |
|---|---|---|
| Forecourt Settings | Single | System-wide defaults (float, tolerances, feature flags) |
| Forecourt Company Settings | Master | Per-company settings (sales basis, dip mode, tolerances, adapters) |
| Station Group | Tree | Hierarchical grouping of stations for reporting |
| Station | Master | Physical site; Accounting Dimension; row-level access unit |
| Variance Reason | Master | Seeded list of reasons for tank variances |
| Expense Type | Master | Maps expense categories to expense accounts |
| Own Use Purpose | Master | Maps own-use types to stock issue accounts |

### Wetstock

| DocType | Kind | Purpose |
|---|---|---|
| Fuel Tank | Master | Physical tank; maps to one ERPNext Warehouse |
| Tank Calibration Chart | Master | Depth (mm) → litres conversion chart per tank |
| Island | Master | Physical grouping of pumps on one plinth |
| Pump | Master | Dispenser unit; belongs to an Island |
| Nozzle | Master | Hose/product outlet; draws from one Fuel Tank |
| Meter Change | Transaction | Records an odometer-style counter reset on a nozzle |
| Tank Dip | Transaction | Standalone spot dip (not a shift dip) |
| Tank Transfer | Transaction | Fuel moved between tanks; backed by Stock Entry |
| GRN Delivery Dip | Child of Purchase Receipt | Before/after dips for a fuel delivery |
| Wetstock Ledger Entry | Ledger | Append-only; one per tank per shift close, delivery, transfer, own use |

### Forecourt Shift

| DocType | Kind | Purpose |
|---|---|---|
| Forecourt Shift Template | Master | Default cashier-nozzle roster for a station |
| Fuel Price Change | Transaction | Records a price change; affects shift price segments |
| Forecourt Shift | Transaction (submittable) | The main shift document |
| Shift Price | Child of Forecourt Shift | One row per product per price segment |
| Shift Meter Reading | Child of Forecourt Shift | Opening/closing meters per nozzle per segment |
| Shift Tank Dip | Child of Forecourt Shift | Opening/closing dip per tank |
| Shift Cashier | Child of Forecourt Shift | One per cashier on duty; holds expected/accounted/difference |
| Shift Cash Count | Child of Shift Cashier | Cash denomination breakdown |
| Shift Credit Sale | Child of Shift Cashier | One per credit slip |
| Shift Item Sale | Child of Shift Cashier | Non-fuel item sales |
| Shift Collection | Child of Shift Cashier | Each payment received |
| Shift Resolution | Child of Forecourt Shift | Clears a tank variance or cashier difference |
| Shift Correction | Transaction (submittable) | Corrects a closed shift; requires director approval |

### Forecourt Finance

| DocType | Kind | Purpose |
|---|---|---|
| Customer Vehicle | Master | Fleet vehicle; linked to Customer |
| Nozzle Ledger Entry | Ledger | Append-only; one per nozzle per shift close |
| Sales Ledger Entry | Ledger | Append-only; one per cashier × payment type per shift close |
| Cashier Ledger Entry | Ledger | Append-only; one per cashier per shift close |

### Forecourt Integrations

| DocType | Kind | Purpose |
|---|---|---|
| Payment Provider | Master | Mobile money / card provider configuration |
| Integration Inbox | Log | Raw payload from each integration push |
| Payment Feed Entry | Log | Normalised transaction from inbox; matched to shift cashier |
| Payment Import Batch | Transaction | Groups a batch of imported feed entries |

---

## 5. Custom fields on ERPNext DocTypes

Custom fields (prefix `fms_`) are shipped as fixtures, filtered by FMS modules. Key fields:

| Field | DocType | Purpose |
|---|---|---|
| `fms_forecourt_shift` | Sales Invoice, Payment Entry, Journal Entry, Stock Reconciliation | Link back to the Forecourt Shift that generated the document |
| `fms_station` | Sales Invoice, Payment Entry, Journal Entry, Stock Entry, Purchase Receipt | Station dimension on ERPNext documents |
| `fms_is_fuel` | Item | Marks an item as a fuel product |
| `fms_is_forecourt_cashier` | Employee | Marks an employee as a cashier eligible for assignment |
| `fms_delivery_dip` | Purchase Receipt | GRN Delivery Dip child table (delivery dip section on the GRN form) |

For the full list, see `docs/v1/catalogue.md` section 12.

---

## 6. ERPNext DocTypes used by AFMS

AFMS does not create these DocTypes. It reads, posts to and adds custom fields to them:

| ERPNext DocType | AFMS usage |
|---|---|
| Sales Invoice | Generated at shift close; one per credit customer + one walk-in |
| Payment Entry | Generated at shift close; one per mobile money tx, card batch, cash |
| Journal Entry | Generated at shift close; expenses, shortages, excesses |
| Stock Reconciliation | Generated at shift close; tank variance to Fuel Stock Variance |
| Stock Entry | Fuel Own Use, tank transfers, delivery shortage |
| Purchase Receipt | GRN — posted manually; AFMS adds GRN Delivery Dip child table |
| Item | Products (fuel items marked `fms_is_fuel`) |
| Customer | Credit customers; AFMS creates the walk-in customer in setup |
| Employee | Cashiers |
| Warehouse | One per Fuel Tank; AFMS creates in setup |

---

| | |
|---|---|
| **Previous** | [Architecture Decision Index](../04-architecture/decisions/adr-index.md) |
| **Next** | [Outputs and Listings](outputs-and-listings.md) |
| **Home** | [Documentation Home](../README.md) |
| **Related** | [Data Model](../04-architecture/data-model.md) · [docs/v1/catalogue.md](../../v1/catalogue.md) |

# Outputs and Listings

[Documentation Home](../README.md) › [Index](../INDEX.md) › Functional Specifications › Outputs and Listings

| Field | Value |
|---|---|
| **Title** | Outputs and Listings |
| **ID** | DOC-05-002 |
| **Status** | Partial |
| **Audience** | Developers, QA, station accountants, area managers |
| **Last Reviewed** | 2026-12-01 |
| **Source** | docs/v1/reporting-catalogue.md v1.0 |
| **Related Documents** | [DocType Catalogue](doctype-catalogue.md) · [Architecture Overview](../04-architecture/architecture-overview.md) |

---

> **Authoritative source:** `docs/v1/reporting-catalogue.md` (v1.0, 2026-11-06) contains the complete specification for all 111 outputs — exact filter definitions, column layouts, calculation formulas, totals profiles, chart specs, and drill-down paths.
>
> This document is a **navigational summary** — the index, domain groupings, and key conventions.
>
> Note: in the AFMS codebase, these are Frappe Script Reports, Query Reports, and Print Formats. They are referred to throughout the codebase as "reports" per standard Frappe terminology.

---

## Table of contents

1. [Domains](#1-domains)
2. [Full index](#2-full-index)
3. [Architecture](#3-architecture)
4. [Filter framework](#4-filter-framework)
5. [Totals profiles](#5-totals-profiles)
6. [Build status](#6-build-status)

---

## 1. Domains

| Prefix | Domain | Questions answered |
|---|---|---|
| SHF | Shifts and daily operations | Did every shift close? What did we sell? |
| SAL | Fuel sales and volume | Volume by product, tank, cashier, payment type? |
| MTR | Meters, pumps and nozzles | Drift, continuity, pump performance |
| WET | Wetstock and tanks | Tank variance, leak indicators, water in tanks |
| DLV | Deliveries | Did we receive what we paid for? |
| PRC | Prices, costs and margins | Margin per litre; price compliance |
| CSH | Cash and cashier accountability | Is money missing? Who is short? |
| PAY | Mobile money, card and bank | Did every payment reach the bank? What is unmatched? |
| CRD | Credit customers and fleets | What do fleets owe? Who is over the credit limit? |
| PUR | Purchases, suppliers and payables | Fuel purchase register, accounts payable |
| EXP | Expenses and own use | Expense register, own use by purpose |
| STF | Staff and productivity | Shifts worked, cashier productivity |
| CTL | Control, fraud and audit | Write-offs, corrections, back-dated postings |
| EQP | Equipment, calibration and maintenance | Meter changes, calibration charts, equipment health |
| CMP | Tax, fiscal and regulatory | VAT summary, fiscal submission, volume return |
| FIN | Financial and management | Station P&L, investor statement, scorecard |
| FCS | Planning and forecasting | Run-out forecast, sales forecast |
| INT | Integrations, devices and system health | FMS health, integration inbox log |
| DRY / LPG / SRV | Shop, LPG, services | (P) Non-fuel inventory and services |

---

## 2. Full index

**Status:** Exists = built · Ext. = built + extended · New = specified, not built · Spec = documented, not built · P = proposed · ERPNext = native · Open = needs decision. **Freq:** D daily, W weekly, M monthly, Q quarterly, A ad hoc.

| ID | Title | Status | Type | Freq |
|---|---|---|---|---|
| SHF-01 | Shift Report | Exists | Print | D |
| SHF-02 | Daily Station Report | Ext. | Script | D |
| SHF-03 | Shift Summary | Ext. | Script | D/W |
| SHF-04 | Shift Reconciliation | New | Script | D/W |
| SHF-05 | Open Items | Exists | Script | D |
| SHF-06 | Shift Status and Timeliness | New | Script | D/W |
| SHF-07 | Monthly Station Report | New | Script | M |
| SAL-01 | Sales by Product | Ext. | Script | D/M |
| SAL-02 | Sales by Tank | Exists | Script | W |
| SAL-03 | Sales by Cashier | Ext. | Script | D/W |
| SAL-04 | Payment Mix Matrix | Exists | Script | W/M |
| SAL-05 | Sales Mix by Payment Type | Spec | Script | W |
| SAL-06 | Sales Trend and Comparison | New | Script | W/M |
| SAL-07 | Sales by Customer Type | New | Script | M |
| SAL-08 | Hourly Sales Profile | New (Mode B) | Script | W |
| MTR-01 | Meter Movement | New | Script | A |
| MTR-02 | Meter Drift | Exists | Script | W |
| MTR-03 | Pump and Nozzle Performance | Ext. | Script | W/M |
| MTR-04 | Meter Continuity Exceptions | New | Script | W |
| MTR-05 | Pump Test Register | New | Script | W |
| WET-01 | Tank Stock Position | Exists | Script | D |
| WET-02 | Tank Stock Movement | New | Script | A/M |
| WET-03 | Wetstock Variance | Ext. | Script | D/W |
| WET-04 | Leak and Loss Indicators | New | Script | W |
| WET-05 | Water in Tanks | New | Script | W |
| WET-06 | Spot Dip Register | New | Query | W |
| WET-07 | Tank Transfer Register | New | Query | M |
| WET-08 | Wetstock Valuation | New | Script | M |
| DLV-01 | Delivery Register | New | Script | D/M |
| DLV-02 | Delivery Variance | Ext. | Script | W/M |
| DLV-03 | Delivery Shortage Claims | New | Script | W |
| DLV-04 | Supplier and Transporter Performance | New | Script | M/Q |
| PRC-01 | Price History | New | Script | A |
| PRC-02 | Price Change Compliance | New | Script | W |
| PRC-03 | Fuel Margin | New | Script | M |
| PRC-04 | Realised Margin after Losses | New | Script | M |
| PRC-05 | Purchase Cost Trend | New | Script | M |
| CSH-01 | Cashier Statement | Exists | Script | W/M |
| CSH-02 | Cashier Performance | Ext. | Script | W/M |
| CSH-03 | Cash Collection | New | Script | D |
| CSH-04 | Cash Position by Station | Exists | Script | D |
| CSH-05 | Banking Register | New | Script | D/W |
| CSH-06 | Shortage Recovery | New | Script | M |
| CSH-07 | Cash Count by Currency | New | Script | D |
| PAY-01 | Payment Reconciliation | New | Script | D |
| PAY-02 | Clearing Account Ageing | Exists | Script | D/W |
| PAY-03 | Mobile Money Register | New | Script | D |
| PAY-04 | Card Settlement | New | Script | D/W |
| PAY-05 | Payment Import Log | New | Query | A |
| PAY-06 | Debt Receipts Register | New | Script | W |
| CRD-01 | Credit Slips Register | Ext. | Query | D/M |
| CRD-02 | Customer Fuel Statement | New | Script | M |
| CRD-03 | Fleet Vehicle Consumption | New | Script | M |
| CRD-04 | Credit Limits and Over-limit Sales | New | Script | W |
| CRD-05 | Unbilled Credit Deliveries | New | Script | M |
| CRD-06 | Accounts Receivable | ERPNext | Native | D/M |
| PUR-01 | Fuel Purchase Register | New | Script | M |
| PUR-02 | Receipts Awaiting Supplier Invoice | New | Script | W |
| PUR-03 | Supplier Advances | New | Script | W |
| PUR-04 | Accounts Payable | ERPNext | Native | W |
| PUR-05 | Landed Cost Summary | New | Script | M |
| EXP-01 | Station Expense Register | New | Script | W/M |
| EXP-02 | Expense Trend | New | Script | M |
| EXP-03 | Fuel Own Use Register | New | Script | M |
| STF-01 | Shifts Worked by Employee | New | Script | M |
| STF-02 | Staff Productivity | New | Script | M |
| CTL-01 | Exception Register | Ext. | Script | D/W |
| CTL-02 | Approvals Log | New | Script | W/M |
| CTL-03 | Corrections Register | New | Script | M |
| CTL-04 | Back-dated and Late Postings | New | Script | W |
| CTL-05 | Variance Reason Analysis | New | Script | M |
| CTL-06 | Control Signals by Cashier | New | Script | M |
| CTL-07 | Segregation of Duties Check | New | Script | M |
| CTL-08 | Shift Edit Audit Trail | New | Script | A |
| EQP-01 | Equipment Register | New | Script | A |
| EQP-02 | Meter Change Register | New | Query | M |
| EQP-03 | Calibration Chart Register | New | Script | M |
| EQP-04 | Equipment Health | New | Script | D |
| CMP-01 | Sales Tax Summary by Station | New | Script | M |
| CMP-02 | Fiscal Submission Status | New | Script | D |
| CMP-03 | Regulatory Volume Return | New | Script | M |
| CMP-04 | Regulated Price Compliance | Open | Script | M |
| FIN-01 | Station Profit and Loss | ERPNext | Native | M |
| FIN-02 | Consolidated Financial Statements | ERPNext | Native | M/Q |
| FIN-03 | Station Comparison | Ext. | Script | M |
| FIN-04 | Executive Summary | New | Script | W/M |
| FIN-05 | Investor Statement | New | Script | M/Q |
| FIN-06 | Station Scorecard | New | Script | M |
| FCS-01 | Run-out Forecast | Ext. | Script | D |
| FCS-02 | Sales Forecast | New | Script | M |
| INT-01 | FMS Health | Exists | Script | D |
| INT-02 | Integration Inbox Log | New | Script | D |
| INT-03–09 | Mode B (7) | P | Script | D/W |
| DRY-01–08 | Shop and lubricants (8) | P | Script | D–M |
| LPG-01 | LPG Cylinder Reconciliation | P | Script | W |
| SRV-01–03 | Services (3) | P | Script | W |

**Total: 111** — 22 built, 1 spec-not-built, 64 new, 19 proposed (P), 4 ERPNext native, 1 open.

---

## 3. Architecture

| Item | Detail |
|---|---|
| **Types** | Script (Python + JS), Query (SQL), Print Format, native ERPNext |
| **Location** | `forecourt/<module>/report/<name>/` — `.py`, `.js`, `.json` |
| **Shared code** | `forecourt/reports/common.py` — filters, permissions, periods, comparisons, totals |
| **Filter JS** | `forecourt/public/js/report_filters.js` |
| **Calculations** | Pure functions in `forecourt/calc/` where shared with the shift |

---

## 4. Filter framework

Fixed filter order across all outputs (each uses only relevant filters):

1. **Scope:** Company · Station group · Station(s)
2. **Time:** Period preset · From date · To date · Compare with · Granularity
3. **Shift:** Shift template · Shift
4. **Equipment:** Tank · Island · Pump · Nozzle
5. **Product:** Item group · Product(s) · Fuel only
6. **People:** Cashier · Attendant · Prepared by · Approved by
7. **Parties:** Customer group · Customer · Vehicle · Supplier · Transporter · Driver
8. **Payments:** Payment type(s) · Provider · Till or terminal · Basis
9. **Status and source:** Status · Source · Reason
10. **Thresholds:** Only exceptions · Minimum amount · Minimum variance % · Minimum litres
11. **Presentation:** Group by · Then by · Top N · Show zero rows · Include correction history · Presentation currency

Period presets use the **station's time zone**.

---

## 5. Totals profiles

Rates and percentages are always **weighted, never averaged** (e.g. average price = Σ amount ÷ Σ litres):

| Profile | Use | Total row |
|---|---|---|
| **T-ADD** | Sales, volumes, counts | Sum of every measure |
| **T-WTD** | Mixed rates/percentages with sums | Rates recomputed from summed numerator/denominator |
| **T-BAL** | Running balances | No sum; Opening first, Closing last |
| **T-RANK** | Rankings | No total; network average row |
| **T-REG** | Lists of documents | Count and additive amounts only |
| **T-PIVOT** | Matrices | Row totals, column totals, grand total |

---

## 6. Build status

| Category | Count |
|---|---|
| Exists (built) | 12 |
| Ext. (built + extended) | 10 |
| Spec (documented, not built) | 1 |
| New (specified, not yet built) | 64 |
| P (proposed, non-fuel) | 19 |
| ERPNext (native, used as-is) | 4 |
| Open (needs decision) | 1 |
| **Total** | **111** |

For the complete per-output specification, see `docs/v1/reporting-catalogue.md`.

---

| | |
|---|---|
| **Previous** | [DocType Catalogue](doctype-catalogue.md) |
| **Next** | [Workflows](workflows.md) |
| **Home** | [Documentation Home](../README.md) |
| **Related** | [docs/v1/reporting-catalogue.md](../../v1/reporting-catalogue.md) |

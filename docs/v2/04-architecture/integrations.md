# Integrations

[Documentation Home](../README.md) › [Index](../INDEX.md) › Architecture › Integrations

| Field | Value |
|---|---|
| **Title** | Integrations |
| **ID** | DOC-04-003 |
| **Status** | Partial |
| **Audience** | Developers, integration engineers |
| **Last Reviewed** | 2026-12-01 |
| **Source** | forecourt/forecourt_integrations/; CLAUDE.md §5 rule 11; docs/v1/fms.md §10 |
| **Related Documents** | [Architecture Overview](architecture-overview.md) · [Cashier and Financial](../03-domain/cashier-and-financial.md) |

---

## Table of contents

1. [Integration overview](#1-integration-overview)
2. [Adapter pattern](#2-adapter-pattern)
3. [Payment feed flow](#3-payment-feed-flow)
4. [Bank statement import](#4-bank-statement-import)
5. [Fiscal integration](#5-fiscal-integration)
6. [HRMS deductions](#6-hrms-deductions)
7. [Adding a new adapter](#7-adding-a-new-adapter)

---

## 1. Integration overview

| Integration | Direction | Adapter file | Status |
|---|---|---|---|
| M-Pesa mobile money import | Inbound | `payment_adapters/mpesa.py` | Partial |
| eTIMS fiscal receipts (Kenya) | Outbound | `fiscal_adapters/etims.py` | Partial |
| Bank statement import | Inbound | `statement_import.py` | Partial |
| HRMS salary deductions | Internal (ERPNext → HRMS) | n/a | Open decision D2 |

All integrations are in `forecourt/forecourt_integrations/`. Provider names, credentials and country-specific identifiers never appear in core code (architecture rule 11).

---

## 2. Adapter pattern

The integration architecture separates the core FMS from provider-specific logic:

```
forecourt/forecourt_integrations/
  inbox_processor.py      — generic processor: validates, deduplicates, posts Payment Feed Entries
  feed_matcher.py         — matches Payment Feed Entries to shift cashiers
  statement_import.py     — imports bank statement transactions
  payment_adapters/
    __init__.py
    mpesa.py              — M-Pesa-specific parsing and normalisation
  fiscal_adapters/
    __init__.py
    etims.py              — eTIMS Kenya fiscal signing
```

**Principle:** Each adapter produces a normalised dict that the core processor understands. Adding a new provider means adding a new adapter file — no changes to the core.

Provider credentials go in Frappe site config or encrypted Password fields in settings. They are never committed to the repository or stored in fixtures.

---

## 3. Payment feed flow

Mobile money payments enter through the Integration Inbox:

```mermaid
flowchart TD
    A[Provider API / file upload]
    B[inbox_processor.py\nValidate, deduplicate]
    C[Payment Feed Entry\nDocType — one per transaction]
    D[feed_matcher.py\nMatch to shift cashier]
    E{Matched?}
    F[Attributed to cashier\nShift Collection row]
    G[Unmatched Feed Entry\nblocks shift close — FMS-S111]
    H[Shift close: post Payment Entry\nper provider reference]

    A --> B
    B --> C
    C --> D
    D --> E
    E -- Yes --> F
    E -- No --> G
    F --> H
```

Each Payment Feed Entry carries the provider reference. The duplicate reference check (FMS-S114) runs at shift close — the same reference cannot appear twice.

Attribution types (see [Cashier and Financial](../03-domain/cashier-and-financial.md#4-payment-attribution)):
- **Exact** — reference matched to a specific Sales Invoice
- **Attributed** — payment falls within a cashier's expected total; assigned to that cashier

---

## 4. Bank statement import

`statement_import.py` imports bank statement rows as ERPNext Bank Transaction records. Station accountants then reconcile these against the clearing account Payment Entries created by the shift close.

Unreconciled Payment Entries appear in report CSH-05 (Banking Register), aged in buckets: 0–7, 8–30, 31–60, 60+ days.

The bank account is credited only when the reconciler matches a Payment Entry to a bank statement row — not at shift close. Mobile money and card Payment Entries post to a clearing account first.

---

## 5. Fiscal integration

`fiscal_adapters/etims.py` sends submitted Sales Invoices to the Kenya Revenue Authority's eTIMS system for fiscal signing.

This adapter is jurisdiction-specific. Deployments in other countries use a different fiscal adapter or none. The adapter is activated via Forecourt Company Settings — not by country detection in core code.

---

## 6. HRMS deductions

When a cashier shortage is not repaid in cash, it can be deducted from salary via HRMS.

This requires HRMS v16 to be installed. The integration is not yet built. Decision D2 (open) covers whether HRMS is required or optional. Until D2 is resolved, cashier shortages post to Staff Shortage Receivable and must be recovered via cash Payment Entry.

---

## 7. Adding a new adapter

To add a new payment provider:

1. Create `forecourt/forecourt_integrations/payment_adapters/<provider>.py`.
2. Implement `parse(raw_data) -> list[dict]` returning normalised transaction dicts with keys: `reference`, `amount`, `currency`, `transaction_date`, `party_name`.
3. Register the adapter in Forecourt Company Settings (new Mode of Payment with an adapter selector).
4. No changes to `inbox_processor.py` or `feed_matcher.py` are required.
5. Store credentials in Frappe site config or an encrypted Password field — never in code.

---

| | |
|---|---|
| **Previous** | [Data Model](data-model.md) |
| **Next** | [Security and Permissions](security-and-permissions.md) |
| **Home** | [Documentation Home](../README.md) |
| **Related** | [Cashier and Financial](../03-domain/cashier-and-financial.md) · [Architecture Overview](architecture-overview.md) |

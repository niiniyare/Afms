# API Reference

[Documentation Home](../README.md) › [Index](../INDEX.md) › Reference › API Reference

| Field | Value |
|---|---|
| **Title** | Whitelisted Methods |
| **ID** | DOC-12-002 |
| **Version** | 0.1 |
| **Status** | Draft |
| **Audience** | Developers, integration engineers |
| **Last Reviewed** | 2026-12-02 (generated from `@frappe.whitelist` in `forecourt/` on `main` @ `9f9ff55`; 26 methods) |
| **Source** | forecourt/ source code |
| **Related Decisions** | — |
| **Related Documents** | [Integrations](../04-architecture/integrations.md) · [Security and Permissions](../04-architecture/security-and-permissions.md) |

> This page lists what exists in code. Most methods serve the Desk form scripts and are not a stable external API. Call them as `/api/method/<dotted.path>` with a logged-in session or API token. The Mode B device API described in `docs/v1/fms-nonfuel.md` is **proposed** and not built.

---

## Table of contents

1. [Shift methods](#1-shift-methods)
2. [Integration methods](#2-integration-methods)
3. [Wetstock and setup methods](#3-wetstock-and-setup-methods)
   - [Desk page methods](#3a-desk-page-methods)
4. [Number cards](#4-number-cards)
5. [Guest endpoint](#5-guest-endpoint)

---

## 1. Shift methods

| Method | Arguments | Returns | Purpose |
|---|---|---|---|
| `forecourt.forecourt_shift.create.get_new_shift_defaults` | `station` (optional) | dict | Defaults for the *New Shift* dialog; uses the user's default station |
| `forecourt.forecourt_shift.create.create_shift` | `station`, `shift_template`, `shift_date` | dict | Pre-flight checks, then inserts the shift |
| `forecourt.forecourt_shift.readiness.get_close_readiness` | `shift_name` | dict | Runs every close gate without submitting; checks read permission |
| `forecourt.forecourt_shift.close.close_shift` | `shift_name` | `"submitted"` or `"enqueued"` | Closes directly or as a background job; FMS-S120 if already running |
| `forecourt.forecourt_shift.doctype.forecourt_shift.forecourt_shift.reconcile` | `shift_name` | str | *Reconcile* button |
| `forecourt.forecourt_shift.doctype.forecourt_shift.forecourt_shift.add_resolution` | `shift_name`, `resolution_for` (`Cashier` or `Tank`), `ref` | dict | *Resolve* button: adds a pre-filled resolution row |
| `forecourt.forecourt_shift.doctype.forecourt_shift.forecourt_shift.preview` | `shift_name`, `doc` (optional) | dict | Live calculation summary without saving, also for unsaved entry |
| `forecourt.forecourt_shift.doctype.forecourt_shift.forecourt_shift.abandon_draft` | `shift_name`, `reason` | dict | Marks a stale draft *Abandoned* so it stops blocking new shifts (FMS-S116, S122); nothing is deleted |
| `forecourt.forecourt_shift.service_invoice.create_service_invoice` | `shift`, `cashier`, `items`, `mode_of_payment`, `vehicle`, `driver` | dict | Creates and submits one cash-paid service Sales Invoice for an open shift; runs with the caller's permissions (FMS-S125) |
| `ForecourtShift.refresh_feeds` (document method) | — | dict | Pulls payment feed entries into the shift |

## 2. Integration methods

| Method | Arguments | Purpose |
|---|---|---|
| `forecourt.forecourt_integrations.statement_import.run` | `batch` | Process a Payment Import Batch |
| `forecourt.forecourt_integrations.statement_import.run_for_shift` | `shift`, `provider`, `file_url` | *Import Transactions* on the shift |
| `forecourt.forecourt_integrations.inbox_processor.retry` | `inbox_name` | Retry a failed Integration Inbox message |

## 3. Wetstock and setup methods

| Method | Arguments | Purpose |
|---|---|---|
| `forecourt.wetstock.delivery_shortage.create_shortage_entry` | `purchase_receipt`, `tank` | *Record delivery shortage* on a GRN |
| `forecourt.forecourt_setup.doctype.forecourt_company_settings.forecourt_company_settings.create_default_accounts` | `company` | Creates missing FMS accounts and fills empty mappings for the company |

## 3a. Desk page methods

Server calls behind the *Overview*, *Operations* and *Sales & Cash* Desk pages. Each is scoped to the stations the user may see.

| Method | Arguments | Purpose |
|---|---|---|
| `forecourt.api.scope.get_scope` | — | Stations in scope for the page selector |
| `forecourt.api.overview.get_overview` | `station`, `period`, `from_date`, `to_date` | Overview page data |
| `forecourt.api.operations.get_operations` | `station`, `shift` | Meter readings, dips, tank reconciliation, deliveries, own use, expenses, incidents for one shift |
| `forecourt.api.operations.get_opening_source` | `shift` | Where each opening reading comes from and whether it still matches; never rewrites an opening |
| `forecourt.api.operations.save_meter_reading` | `shift`, `row`, `values` | Enters closing readings on one meter row through the shift's own save |
| `forecourt.api.operations.save_shift_dip` | `shift`, `row`, `values` | Enters the closing dip of one tank through the shift's own save |
| `forecourt.api.sales_cash.get_sales_cash` | `station`, `shift` | Sales, service invoices, collections, receipts, payments and cashier reconciliation |
| `forecourt.api.sales_cash.get_service_form` | `shift` | Cashiers and service items for the service-invoice dialog |

## 4. Number cards

| Method | Purpose |
|---|---|
| `forecourt.api.number_cards.cash_short_this_month` | Cash shortage total this month |
| `forecourt.api.number_cards.tanks_below_reorder` | Tanks with two days or less to run-out |

## 5. Guest endpoint

| Method | Access | Purpose |
|---|---|---|
| `forecourt.forecourt_integrations.payment_adapters.mpesa.c2b_callback` | `allow_guest=True`, POST only | Receives provider payment confirmations and writes an Integration Inbox row |

This is the only guest-accessible method. Provider-specific names live in `forecourt_integrations/payment_adapters/`, as the jurisdiction-neutral rule requires. How the callback is authenticated is not documented here; review it before production use.

---

| | |
|---|---|
| **Previous** | [Error Codes](error-codes.md) |
| **Next** | [Tutorials and Articles](../13-tutorials/README.md) |
| **Parent** | [Documentation Index](../INDEX.md) |
| **Home** | [Documentation Home](../README.md) |
| **Related** | [Integrations](../04-architecture/integrations.md) |

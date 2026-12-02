# Accountant Guide

[Documentation Home](../README.md) › [Index](../INDEX.md) › User Guides › Accountant Guide

| Field | Value |
|---|---|
| **Title** | Accountant Guide: Clearing Accounts and Bank Reconciliation |
| **ID** | DOC-09-004 |
| **Version** | 0.1 |
| **Status** | Draft |
| **Audience** | Station accountants, finance staff |
| **Last Reviewed** | Not yet reviewed |
| **Source** | docs/v1/bank-reconciliation-guide.md; docs/v1/fms.md §8.5 |
| **Related Decisions** | — |
| **Related Documents** | [Cashier and Financial](../03-domain/cashier-and-financial.md) · [Outputs and Listings](../05-functional-specifications/outputs-and-listings.md) |

> **Draft.** Summary of the v1 guide. The step-by-step screens, column mappings and the owner's UI checklist are in [docs/v1/bank-reconciliation-guide.md](../../v1/bank-reconciliation-guide.md). The owner checklist there has not been signed off.

---

## Table of contents

1. [What the shift posts for you](#1-what-the-shift-posts-for-you)
2. [Daily reconciliation](#2-daily-reconciliation)
3. [Provider payouts and fees](#3-provider-payouts-and-fees)
4. [Checking the clearing balance](#4-checking-the-clearing-balance)
5. [Troubleshooting](#5-troubleshooting)

---

## 1. What the shift posts for you

At close, each shift posts one **Payment Entry** per mobile money transaction and per card transaction, into a **clearing account** (for example *Mobile Money Clearing*). Each entry carries the provider's reference, the amount, the time and the station dimension.

The shift checks that every payment is present, unique and assigned to a cashier. It does **not** check settlement. Settlement is your work.

## 2. Daily reconciliation

All steps use standard ERPNext screens.

1. Set up one **Bank Account** per payment rail (mobile money provider, card acquirer) linked to its clearing account, and one per real bank account.
2. Create a **Bank Statement Import** column mapping once per provider or bank format.
3. Each day, download the statement and import it. ERPNext creates **Bank Transaction** rows.
4. Open the **Bank Reconciliation Tool**. Because each Payment Entry carries the provider reference, **Auto Reconcile** matches most rows. Card batch settlements are matched as a group.

## 3. Provider payouts and fees

When the provider pays out to your bank, post an **Internal Transfer** Payment Entry from the clearing account to the bank account, with the payout reference. Record the provider fee as a deduction row to the bank charges account.

## 4. Checking the clearing balance

After reconciliation the clearing account holds only today's unsettled items. A balance that stays means either a payment declared at a shift was never paid out, or a payout arrived with no matching entry.

The **Clearing Account Ageing** report shows the balance per station and provider by age.

## 5. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| Statement row not matched | Reference formatted differently | Edit the Bank Transaction reference to match exactly |
| Duplicate rows | Same file imported twice | Delete the duplicate Bank Transactions first |
| Amount mismatch | Provider shows net of fees | Reconcile the net amount; post the fee on the payout entry |
| No Payment Entry | Shift not yet closed, or payment missing from the shift | Close the shift; check its Payment Import Batch |

---

| | |
|---|---|
| **Previous** | [Cashier Guide](cashier-guide.md) |
| **Next** | [Setup Guide](../10-administration/setup-guide.md) |
| **Parent** | [Documentation Index](../INDEX.md) |
| **Home** | [Documentation Home](../README.md) |
| **Related** | [docs/v1/bank-reconciliation-guide.md](../../v1/bank-reconciliation-guide.md) |

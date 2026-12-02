# Shift Management

[Documentation Home](../README.md) › [Index](../INDEX.md) › User Guides › Shift Management

| Field | Value |
|---|---|
| **Title** | Shift Management: Create, Fill In and Close a Shift |
| **ID** | DOC-09-002 |
| **Version** | 0.1 |
| **Status** | Draft |
| **Audience** | Station managers, assistant station managers, supervisors |
| **Last Reviewed** | Not yet reviewed |
| **Source** | docs/v1/fms.md §6; docs/v1/ui-ux-design-guide.md §8.3, §10, §11, §12; forecourt/forecourt_shift/create.py, close.py, readiness.py |
| **Related Decisions** | D19, D20, D28, D32, Q-11, UX-06, UX-10, UX-12, UX-13 |
| **Related Documents** | [Getting Started](getting-started.md) · [Cashier Guide](cashier-guide.md) · [Shift Operations](../03-domain/shift-operations.md) · [Error Codes](../12-reference/error-codes.md) |

> **Draft.** Steps follow the screens built in FMS-U05 to FMS-U07. They have not been through the owner's usability walk-through (FMS-U12) or UAT (FMS-K06).

---

## Table of contents

1. [Before you start](#1-before-you-start)
2. [Create a shift](#2-create-a-shift)
3. [During the shift](#3-during-the-shift)
4. [Fill in the closing values](#4-fill-in-the-closing-values)
5. [Clear the close readiness panel](#5-clear-the-close-readiness-panel)
6. [Close the shift](#6-close-the-shift)
7. [Approvals](#7-approvals)
8. [Fixing a closed shift](#8-fixing-a-closed-shift)
9. [Shift statuses](#9-shift-statuses)

---

## 1. Before you start

- The station, its tanks, pumps, nozzles and a **shift template** must exist. If not, ask the administrator ([Setup Guide](../10-administration/setup-guide.md)).
- The previous shift at the station must be closed. Its closing readings become your openings.
- Only one draft shift can be open per station, unless the company allows overlapping shifts (D28, proposed).

## 2. Create a shift

1. In the **Forecourt** workspace, click **New Shift**.
2. The dialog proposes the **station**, the **shift template** that follows the last closed shift, and the **shift date**.
3. Click **Create**.

The same dialog opens from the Forecourt Shift list and from *Open Next Shift* after a close.

AFMS then creates the shift and opens it on the **Overview** tab. It fills in:

- one meter reading row per active nozzle, with the opening reading locked,
- one tank row per active tank, with the opening stock,
- the cashiers, their floats and nozzle assignments from the template,
- the fuel prices in force at shift start,
- the shift start and end times.

A night shift belongs to the date it started (D20, proposed). AFMS never opens the next shift by itself (D32, proposed).

If creation fails, the dialog shows a coded message and nothing is created. Typical causes: another shift is still open, the previous shift is not closed, no active template, or no price for a fuel item. See [Error Codes](../12-reference/error-codes.md#3-shift-creation-codes).

## 3. During the shift

| Event | What to do |
|---|---|
| Fuel delivery | Post a **GRN** (Purchase Receipt) with the delivery dips before and after. AFMS never creates GRNs; you post them by hand. The shift picks up submitted GRNs by time. |
| Price change | Post a **Fuel Price Change**. In the open shift, enter the meter readings taken at the change time for the affected nozzles. |
| Cashier hands over | Add a second reading row for the nozzle with the handover reading. |
| Cash drop to the safe | On the **Cashiers** tab, add a collection row of type *Drop* with the safe receipt number. |
| Fuel used by the station | Post a **Fuel Own Use** entry and submit it. Drafts block the close. |
| Spot check of a tank | Post a **Tank Dip**. |

## 4. Fill in the closing values

Work through the tabs in order:

| Tab | What you type | What AFMS shows |
|---|---|---|
| **Meters** | Closing reading per nozzle. Press *Enter* to move down the column. | Litres and amount sold, drift between meters, unusual volume |
| **Tanks** | Closing dip per tank, as depth or litres depending on the tank's setting | Expected stock, variance, inside or outside tolerance |
| **Credit** | Credit slips: customer, vehicle, product, litres or amount, slip number | Credit limit status |
| **Cashiers** | Cash counted per cashier and currency; expenses paid out; drops. Click **Import Transactions**, choose the payment provider and attach its statement file. | Expected, accounted and difference per cashier |
| **Review** | Reasons and resolutions for any difference | Reconciliation summary and the list of documents the close will create |

Type mobile money and card payments only if no statement export exists. A reference that is already used is refused (FMS-S114).

How each figure is calculated: [Wetstock Management](../03-domain/wetstock-management.md) and [Cashier and Financial](../03-domain/cashier-and-financial.md).

## 5. Clear the close readiness panel

The **Close readiness** panel on the Overview and Review tabs runs every close check without closing. It refreshes on save and with **Check again**.

| State | Meaning | Close (intended behaviour, see note) |
|---|---|---|
| **Ready** | Every check passes | Enabled |
| **Attention required** | Warnings to review, nothing failing | Enabled; the confirmation repeats the warnings |
| **Waiting for approval** | Only approvals are missing | Disabled; shows who must approve |
| **Blocked** | At least one check fails | Disabled; each issue lists its fix |

> **Not verified against the screen:** the table above follows the design (UI/UX guide §12.1). In the code, the **Close** button appears only when the shift status is *Reconciled* (see §6); how the panel states map to that has not been checked.

Each issue line shows a code and a link to the row to fix. To clear a difference, click **Resolve** on a cashier row or **Resolve Variance** on a tank row. For a cashier, the dialog proposes *Charge to cashier* for a shortage or *Record excess* for an excess (you can also choose *Write off*) and the full difference as the amount. For a tank, the resolution is *Accept variance* with the variance in litres. These defaults are fixed in the form code, not read from a company setting. Choose a reason, add a note if needed, and click **Add Resolution**.

> **Not yet checked in the browser:** the code may show a second, smaller *Resolve* button on the same row that creates the resolution without asking for a reason. See [Known Gaps](../01-project/known-gaps.md) G-10 and UI check UI-01.

### The Reconcile button

While the shift is *Open* or *Counting*, the form shows a **Reconcile** button. It runs the shift's reconciliation on the server (`reconcile`) and refreshes the form, so the status can move on to *Reconciled* once everything balances or is resolved.

AFMS has no "close anyway". Every variance must be cleared before close.

## 6. Close the shift

1. Click **Close**. This button appears only when the shift status is *Reconciled*.
2. Read the *Close Shift* summary: station, template and date; fuel litres and amount; cash, mobile money, card, credit sales and expenses; and the net difference.
3. Click **Close and Post**, or **Cancel** to go back.

Small shifts close at once. Large shifts (many payment rows) close in the background: the shift shows *Closing…* and the page refreshes when done. If posting fails, nothing is posted, the shift returns to *Reconciled* and the coded message is shown.

After a successful close, a *Shift Closed* dialog offers **Open Next Shift** (opens the New Shift dialog for the same station) or **Done**.

Who can close: decision Q-11 (confirmed 2026-11-06) names Supervisor, Station Manager, Assistant Station Manager and Forecourt Director. In the current DocType permissions, *Supervisor*, *Assistant Station Manager*, *Station Manager*, *Area Manager*, *Forecourt Director* and *Forecourt Administrator* have Submit.

## 7. Approvals

Some resolutions need approval: a write-off above the small-difference limit, a tank variance above the approval threshold, an over-limit credit slip.

- When one is needed, the shift shows **Pending Approval** and the approver is notified.
- The approver clicks **Approve** or **Reject** in the *Actions* menu. In the current workflow fixture only the *Area Manager* role has these actions. By design (D19) a rejection returns the shift to *Counting* with a comment; the comment prompt has not been verified in the form code.
- The approver cannot be the person who prepared the shift.
- Changing an approved amount or reason sends the shift back for approval.
- After approval, the preparer closes the shift.

Write-off approval: decision Q-11 says Station Manager and Forecourt Director only. **This is not yet reflected in the code:** the *Forecourt Shift Approval* workflow lets only *Area Manager* approve, and no other check of write-off approvers was found. Whether the Assistant Station Manager may approve write-offs is still unconfirmed; the default is *No*. See [Known Gaps](../01-project/known-gaps.md) G-09.

## 8. Fixing a closed shift

A closed shift is never edited. To fix a mistake, create a **Shift Correction** from the closed shift. It needs director approval. Only the wrong document or line is changed. See [Shift Operations §8](../03-domain/shift-operations.md#8-shift-correction).

## 9. Shift statuses

| Status | Meaning |
|---|---|
| **Open** | Created; nothing typed yet |
| **Counting** | Entry in progress, or something is unbalanced |
| **Reconciled** | Everything balances or is resolved; ready to close |
| **Pending Approval** | Waiting for the approver |
| **Closing** | Posting in progress |
| **Closed** | Posted |
| **Corrected** | Closed, with at least one applied correction |

The label *Counting* may be renamed for users (open question Q-06).

---

| | |
|---|---|
| **Previous** | [Getting Started](getting-started.md) |
| **Next** | [Cashier Guide](cashier-guide.md) |
| **Parent** | [Documentation Index](../INDEX.md) |
| **Home** | [Documentation Home](../README.md) |
| **Related** | [Shift Operations](../03-domain/shift-operations.md) · [Workflows](../05-functional-specifications/workflows.md) |

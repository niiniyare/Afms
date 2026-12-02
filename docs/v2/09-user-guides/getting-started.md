# Getting Started

[Documentation Home](../README.md) › [Index](../INDEX.md) › User Guides › Getting Started

| Field | Value |
|---|---|
| **Title** | Getting Started with AFMS |
| **ID** | DOC-09-001 |
| **Version** | 0.1 |
| **Status** | Draft |
| **Audience** | Station managers, assistant station managers, supervisors, new users |
| **Last Reviewed** | Not yet reviewed |
| **Source** | docs/v1/ui-ux-design-guide.md §5, §11; docs/v1/catalogue.md §2.5, §14; forecourt workspace JSON files |
| **Related Decisions** | UX-01, Q-11, D32 |
| **Related Documents** | [Shift Management](shift-management.md) · [Cashier Guide](cashier-guide.md) · [Glossary](../02-product/glossary.md) |

> **Draft.** This guide describes the Desk screens built in tasks FMS-U02 to FMS-U11. The owner's usability walk-through (FMS-U12) and user acceptance (FMS-K05, FMS-K06) have not happened yet, so screen names and steps may change.

---

## Table of contents

1. [What AFMS does for you](#1-what-afms-does-for-you)
2. [Signing in and your home workspace](#2-signing-in-and-your-home-workspace)
3. [The workspaces](#3-the-workspaces)
4. [Your daily routine](#4-your-daily-routine)
5. [Words you will see](#5-words-you-will-see)
6. [When something blocks you](#6-when-something-blocks-you)
7. [Where to go next](#7-where-to-go-next)

---

## 1. What AFMS does for you

AFMS runs inside ERPNext. At the end of each shift you enter what you counted: meter readings, tank dips, cash and credit slips. AFMS then checks two things:

1. **Is the fuel all there?** Litres sold through the pumps match what left the tanks.
2. **Is the money all there?** Each cashier has accounted for what they sold.

When both checks pass, you close the shift. AFMS posts the sales, payments and stock movements to the accounts for you. You do not type invoices or journal entries.

AFMS fills in everything it already knows: opening readings, the roster, prices, deliveries and imported mobile money payments. You only type what you counted.

## 2. Signing in and your home workspace

Your administrator creates your user and gives you:

- one or more **roles**, which decide what you can do, and
- **User Permissions** on your station(s), which decide which records you can see.

You only see your own station's shifts, tanks and reports. If a station is missing, ask the administrator (see [User Management](../10-administration/user-management.md)).

## 3. The workspaces

AFMS adds these workspaces to the Desk sidebar (built in FMS-U02 and FMS-U09):

| Workspace | Who it is for | What you find there |
|---|---|---|
| **Forecourt** | Station managers | Today's work: open shifts, *New Shift*, *New GRN*, *Fuel Own Use*, spot dips |
| **Shifts** | Station managers, area managers | Shift list, templates, price changes, corrections |
| **Wetstock** | Station managers, area managers | Tanks, pumps, nozzles, deliveries, dips, wetstock reports |
| **Forecourt Finance** | Accountants, station managers | Payments, cash, credit, cashier balances |
| **Forecourt Operations** | Area managers, directors | Approvals, exceptions, station comparisons |
| **Forecourt Group** | Directors, investors | Group performance dashboards |
| **Forecourt Setup** | Administrators | Settings and masters |

AFMS also adds three Desk pages, open to station, area, finance, director and administrator roles (added in commit `6347053`):

| Page | What it shows |
|---|---|
| **Overview** | Figures for the stations you may see, for today or a chosen period |
| **Operations** | One shift: meter readings, dips, tank reconciliation, deliveries, own use, expenses and incidents. Closing readings and dips can be entered here. |
| **Sales & Cash** | One shift: sales, service invoices, collections, payments and cashier reconciliation. Service invoices are created here with *New Service Invoice*. |

The catalogue also plans a **My Shift** workspace for cashiers and a **Devices and Integrations** workspace. They are not built yet. See [docs/v1/catalogue.md §14.2](../../v1/catalogue.md#142-workspace-tree-sidebar).

## 4. Your daily routine

| When | What you do | Guide |
|---|---|---|
| Start of shift | Create the shift with *New Shift*. Openings, roster and prices are filled in. | [Shift Management §2](shift-management.md#2-create-a-shift) |
| A delivery arrives | Post the GRN (Purchase Receipt) with its delivery dips | [Shift Management §3](shift-management.md#3-during-the-shift) |
| A price change | Post a *Fuel Price Change*, then enter change-time meter readings in the open shift | [Shift Management §3](shift-management.md#3-during-the-shift) |
| End of shift | Enter closing readings, dips, credit slips and cash; import payments | [Shift Management §4](shift-management.md#4-fill-in-the-closing-values) |
| Before closing | Check the **Close readiness** panel and clear every issue | [Shift Management §5](shift-management.md#5-clear-the-close-readiness-panel) |
| Close | Click *Close*, then *Close and Post*; then *Open Next Shift* | [Shift Management §6](shift-management.md#6-close-the-shift) |

## 5. Words you will see

| Word | Meaning |
|---|---|
| **Cashier** | The person accountable for the money in a shift. Your company may call this role *Salesperson*. |
| **Nozzle** | One hose on a pump. Each nozzle draws from one tank. |
| **Dip** | A measurement of fuel in a tank. |
| **GRN** | Goods Received Note: the ERPNext Purchase Receipt you post for a fuel delivery. |
| **Variance** | A difference between what should be there and what was counted. |
| **Resolution** | The line that explains and clears a variance, such as *Charge to cashier*. |

The full list is in the [Glossary](../02-product/glossary.md).

## 6. When something blocks you

Every AFMS message starts with a code, such as `FMS-S105`, and says how to fix the problem. Look the code up in [Error Codes](../12-reference/error-codes.md).

A message with code `FMS-P399` means an unexpected error. Note the time and tell your administrator; the details are in the Error Log.

## 7. Where to go next

- Closing shifts: [Shift Management](shift-management.md)
- Cashier balances and differences: [Cashier Guide](cashier-guide.md)
- How a shift works behind the screens: [Shift Operations](../03-domain/shift-operations.md)

---

| | |
|---|---|
| **Previous** | [CI/CD Guide](../08-ci-cd/ci-cd-guide.md) |
| **Next** | [Shift Management](shift-management.md) |
| **Parent** | [Documentation Index](../INDEX.md) |
| **Home** | [Documentation Home](../README.md) |
| **Related** | [Glossary](../02-product/glossary.md) · [Forecourt Operations](../03-domain/forecourt-operations.md) |

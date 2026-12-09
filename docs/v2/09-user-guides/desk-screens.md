# Desk Screens and Navigation

**Status:** Implemented in the working tree on 9 December 2026 and checked in a browser on an isolated test site. Not yet released.

This page describes the Forecourt screens as they are built. The design comes from the AFMS user interface specification (9 December 2026). The fields, server methods and rules are those of the `forecourt` app. Section 6 lists what the specification proposes that is not built.

---

## 1. Navigation

The *Forecourt Shift* sidebar (`forecourt/forecourt_shift/sidebar/forecourt_shift/forecourt_shift.json`) has these groups. Frappe hides any link the user's roles cannot open. Hiding a link is not security: every screen and server method checks role and station permission itself.

| Group | Links |
|---|---|
| Overview | Overview page |
| Fuel | Meter Readings, Closing Dips (Shift Entry page); Deliveries (Purchase Receipt), Prices (Fuel Price Change), Spot Dips (Tank Dip), Own Use (Stock Entry of type *Fuel Own Use*), Tank Transfers |
| Sales & Cash | Mobile Money, Cards, Credit Slips, Item Sales, Service Invoices, Expenses, Debt Receipts, Cash Drops, Cash Count (Shift Entry page). Vouchers is in the page menu. |
| Accounts | Banking & Transfers (Payment Entry, *Internal Transfer*), Statement Imports (Payment Import Batch), Credit Customers (Customer), Vehicles (Customer Vehicle), Supplier Bills (Purchase Invoice) |
| Review | Shift History (Forecourt Shift list), Pending Approvals (the list filtered to *Pending Approval*), Corrections (Shift Correction), Incidents (Forecourt Incident) |
| Reports | Daily Station Report, Shift Reconciliation, Cashier Statement, Tank Reconciliation Report (Wetstock Variance), Tank Stock Position, Station Expense Register, Credit Slips Register, Sales by Shift, Sales by Cashier, Exceptions (Exception Register), Open Items |
| Setup | Station, Shift Templates, Tanks, Calibration Charts, Islands, Pumps, Nozzles, Meter Changes, Products, Price Lists, Cashiers, Expense Types, Variance Reasons, Own Use Purposes, Payment Providers, Forecourt Settings, Company Settings |

The *Forecourt* workspace keeps its number cards, shortcuts and the Operations, Management and Configuration cards.

The Shift Entry links open `/desk/shift-entry?view=<view>`. Each sidebar link carries a filter on `view` because the sidebar keeps only one link per page and filter.

## 2. Shared page header

The Overview and Shift Entry pages share one header (`forecourt.shift.Page` in `public/js/forecourt_shift.bundle.js`):

- **Station** selector, shown when the user may see more than one station. The list comes from `forecourt.api.scope.get_scope`.
- **Shift** selector: the latest 30 shifts of the station, excluding abandoned ones. By default it shows the open shift.
- Status indicator in the colours of the specification (Open orange, Counting yellow, Reconciled blue, Pending Approval purple, Closing blue, Closed green, Corrected grey, Abandoned red).
- A line with the template, the shift window and a link to the previous shift.
- **No shift is open** with a **Create Shift** button, when the station has no draft shift.
- A read-only reason line when the user cannot change the shift. The cause is either the shift status or the user's role.

The station and shift chosen stay selected while the user moves between these screens in the same browser tab.

## 3. Overview (`/desk/forecourt-overview`)

The current shift and how to close it.

| Part | Content | Source |
|---|---|---|
| Entry buttons | Meters, Dips, Mobile Money, Cards, Credit, Items, Expenses, Cash Count. The badges count missing closing readings, missing dips and cashiers without a cash count. | `get_shift_workspace` |
| Summary | Fuel sales, items, services, credit, cash difference | `summary` and `total_difference` |
| Sales by Product | Product, litres, price, amount for each price segment | `products`, built from the stored meter rows |
| Meters | Nozzle, product, cashier, opening and closing for each recorded meter, net litres, amount, drift | `meters` |
| Cashiers | Expected, accounted, difference and status, with **Resolve** | `cashiers` |
| Tanks | Expected, dip, variance, tolerance and status | `reconciliation` |
| Before You Can Close | Every close gate with code, area, message and fix, with **Go To** | `forecourt.forecourt_shift.readiness.get_close_readiness` |
| Reports | Daily Station Report, Shift Reconciliation, Cashier Statement and Tank Reconciliation Report, filtered to the shift | Standard query reports |

**Actions**

| Action | Shown when | Calls |
|---|---|---|
| Reconcile (primary) | The user can write the shift and it is Open or Counting | `forecourt_shift.reconcile` |
| Close Shift (primary) | Reconciled, and the user may submit | `forecourt.forecourt_shift.close.close_shift` |
| Open Approval (primary) | Pending Approval | Opens the form at the resolutions |
| Resolve | A cashier difference is not resolved and the shift can be edited | `forecourt.api.sales_cash.add_resolution` |
| Refresh Payment Feeds (menu) | Editable, and the user can read Payment Feed Entry | `refresh_feeds` |
| Open Full Form, Print Shift Report (menu) | Always | |
| Abandon Draft (menu) | Draft, and the user has an abandon role | `abandon_draft` |
| Business Figures (menu) | Always | `forecourt.api.overview.get_overview` |

**Business Figures** shows the period figures that the earlier Overview page showed: alerts, stations with their open shift, sales, expenses, receivables, payables, balances and fuel loss. When the station selector is set to *All*, the page shows this view.

## 4. Shift Entry (`/desk/shift-entry?view=…`)

One page for every list of rows on the current shift. Column labels and formats come from the child DocType. Saving uses the existing server methods, one row at a time. Each save runs the shift's own validation, and the page then shows the new litres, amounts and differences.

| View | Rows | Typed on the page | Saved by |
|---|---|---|---|
| `meters` | Shift Meter Reading | Cashier; closing and rollover of each recorded meter; test litres | `forecourt.api.operations.save_meter_reading` |
| `dips` | Shift Tank Dip | Dip and water in mm (chart mode) or litres; reason; temperature | `forecourt.api.operations.save_shift_dip` |
| `mobile-money`, `cards`, `vouchers`, `expenses`, `debt-receipts`, `drops` | Shift Collection of that type | **Add** dialog with the collection fields for the type | `forecourt.api.sales_cash.add_collection` |
| `cash-count` | Shift Cashier | Cash counted, including the float | `forecourt.api.sales_cash.save_cash_count` |
| `credit-slips`, `item-sales` | Shift Credit Sale, Shift Item Sale | Read-only here; **Add** opens the shift form | (form save) |
| `services` | Service Sales Invoices of the shift | **New Service Invoice** dialog | `forecourt.forecourt_shift.service_invoice.create_service_invoice` |

**Keyboard and layout**

- The cursor starts in the first reading still to enter.
- *Enter* saves the value and moves to the same column in the next row. *Tab* moves right.
- Clicking a number selects it, so typing replaces it.
- A closing reading below its opening shows "Lower than opening. Check, or tick Rollover." A dip outside tolerance with no reason shows a note.
- The first column stays in place while the table scrolls sideways. On a phone, each row is a card.
- Number fields open the numeric keypad.
- The footer shows the count, and the litres or amount total of that type.
- Click the first cell of a row to see all its stored fields.

**Menu:** Overview, Open Full Form, Vouchers and Import Statement on the collection views, and Check Openings on the meter view (`forecourt.api.operations.get_opening_source`).

A cash count typed here replaces that cashier's count rows with one total, as `save_cash_count` does. When the cashier has detailed count rows, the page asks first.

## 5. Forecourt Shift form and list

- **Form:** ten tabs: Overview, Meters, Tank Dips, Cashiers, Collections, Credit Sales, Expenses & Own Use, Resolutions, Approvals, Accounting (Connections).
  - Buttons: Reconcile, Close Shift, Tools (Import Transactions, Refresh Feeds, Abandon Draft) and Create (Fuel Delivery, Spot Dip, Incident, Service Invoice).
  - Unsaved edits are recalculated live by `preview`.
- **List:** shows the shift status, not the approval state. **Add** opens the New Shift dialog, which calls `create_shift` so the FMS-S116, S118 and S119 checks run.

## 6. Role access

Each column shows what that role could do when tested on an isolated site. The test users had the roles listed in section 7.

| | Station Manager | Assistant Station Manager | Supervisor | Area Manager | Station Accountant | Forecourt Director |
|---|---|---|---|---|---|---|
| Overview and Shift Entry, read | Yes | Yes | Yes | Yes | Yes | Yes (all stations) |
| Type on Shift Entry | Yes | Yes | Yes | Yes | No | Yes |
| Edit the shift form | Yes | No (workflow) | No (workflow) | No (workflow) | No | No (workflow) |
| Close Shift | Needs Sales Invoice access (see 7) | Needs Sales Invoice access | Needs Sales Invoice access | Needs Sales Invoice access | No | Needs Sales Invoice access |
| Create a shift | Yes | No (see 7) | No (see 7) | No create permission | No | No create permission |

## 7. Known limitations

**Existing behaviour that blocks some roles (not changed by the redesign):**

1. The *Forecourt Shift Approval* workflow allows only the Station Manager to edit the form, in every approval state. Other roles enter data on the Shift Entry page instead.
2. `after_insert` and `refresh_feeds` call `feed_matcher.match_feeds_to_shift`, which lists Payment Feed Entry with the user's permissions. A role without read access to Payment Feed Entry, such as Assistant Station Manager or Supervisor, cannot create a shift. The close check itself does not need this access (see the audit note).
3. After an Area Manager approves, the shift status stays *Pending Approval*, and `close_shift` accepts only *Reconciled*.
4. After a rejection, the creator cannot use *Flag for Approval*, because `allow_self_approval` is 0.
5. Closing as a Station Manager with the catalogue 2.2 roles fails without Sales Invoice access.
6. Picking a cashier in the form's grids needs read access to Employee. The pages use a list of the shift's cashiers instead.

**Specification items not built (need approval as new functionality):**

- Automatic next shift
- Reopen for editing
- Blind cash count
- A Pending Approvals screen with Approve and Reject (today it is a filtered list)
- Available credit and remaining vehicle litres on credit slips
- Item price lookup for item sales
- Tank resolution from the Overview; the server method accepts cashier resolutions only
- Page entry for credit slips and item sales; no server method adds them
- Correction pick lists
- Lists of deliveries, own use, spot dips and incidents of the shift on the Overview; they are reached through the sidebar lists

---

| | |
|---|---|
| **Parent** | [Documentation Index](../INDEX.md) |
| **Related** | [Shift Management](shift-management.md), [API Reference](../12-reference/api-reference.md) |

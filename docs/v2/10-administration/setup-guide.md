# Setup Guide

[Documentation Home](../README.md) › [Index](../INDEX.md) › Administration › Setup Guide

| Field | Value |
|---|---|
| **Title** | Setup Guide: Configuring a Company and Station |
| **ID** | DOC-10-001 |
| **Version** | 0.1 |
| **Status** | Draft |
| **Audience** | Forecourt administrators, implementation consultants |
| **Last Reviewed** | Not yet reviewed |
| **Source** | docs/v1/catalogue.md §3, §4–§8, §14.10; docs/v1/fms.md §4, §5; forecourt/setup/ |
| **Related Decisions** | D1 (open), D28, D34, D36 (proposed) |
| **Related Documents** | [User Management](user-management.md) · [Data Model](../04-architecture/data-model.md) · [Deployment](../04-architecture/deployment.md) |

> **Draft.** The order below follows the catalogue's dependency map and the *Forecourt Setup* onboarding steps. It has not yet been run end to end on a pilot station (task FMS-N01).

---

## Table of contents

1. [Before you start](#1-before-you-start)
2. [Setup order](#2-setup-order)
3. [Step details](#3-step-details)
4. [What AFMS creates for you](#4-what-afms-creates-for-you)
5. [Checks before the first shift](#5-checks-before-the-first-shift)

---

## 1. Before you start

- The site runs Frappe v16 and ERPNext v16 with the `forecourt` app installed ([Development Setup](../06-engineering/development-setup.md) or [Runbooks](../11-operations/runbooks.md)).
- The ERPNext **Company**, its chart of accounts, fiscal year and fuel **Items** exist.
- You have the *Forecourt Administrator* or *System Manager* role.

Every record carries `company` and `station`. Company is the tenant; there is no other tenant field.

## 2. Setup order

Frappe refuses a link to a record that does not exist yet, so set up in this order:

| Step | Record | Level |
|---|---|---|
| 1 | Forecourt Settings (site defaults) | 0 |
| 2 | Forecourt Company Settings (per company) | 0 |
| 3 | Station Group tree, Variance Reasons, Expense Types, Own Use Purposes, Payment Providers | 0 |
| 4 | Station | 1 |
| 5 | Fuel Tanks, Islands, Pumps, Customer Vehicles | 2 |
| 6 | Tank Calibration Charts (chart dip mode only), Nozzles | 3 |
| 7 | Forecourt Shift Template (roster) | 4 |
| 8 | Opening Fuel Price Change for each fuel item | 4 |
| 9 | User Permissions for station staff ([User Management](user-management.md)) | — |
| 10 | First shift | 5 |

## 3. Step details

| Step | Key choices | Reference |
|---|---|---|
| Forecourt Settings | Cashier or *Salesperson* label; dip entry mode; meters recorded and sales basis; drift tolerances; price change mode; background close threshold | [catalogue §4.1](../../v1/catalogue.md#41-forecourt-settings) |
| Forecourt Company Settings | Accounts used in posting. The *Create default accounts* button creates missing FMS accounts. | [catalogue §4.2](../../v1/catalogue.md#42-forecourt-company-settings) |
| Station | Station code in country-area-site form, for example `KE-NBO-WSTL` (FMS-M601). The code appears in document names. | [catalogue §5.1](../../v1/catalogue.md#51-station) |
| Fuel Tank | Product, capacity and safe fill (FMS-M604), dip entry mode, opening dip | [catalogue §6.1](../../v1/catalogue.md#61-fuel-tank) |
| Calibration Chart | Depths and volumes must strictly increase (FMS-M605) | [catalogue §7.1](../../v1/catalogue.md#71-tank-calibration-chart) |
| Nozzle | Pump, tank at the same station (FMS-M606), opening readings, meter maximum | [catalogue §7.2](../../v1/catalogue.md#72-nozzle) |
| Shift Template | Start and end times, cashiers, floats, nozzle assignments, dips required | [catalogue §8.1](../../v1/catalogue.md#81-forecourt-shift-template) |
| Fuel Price Change | One approved price per fuel item before the first shift. Without it, shift creation fails. | [catalogue §8.2](../../v1/catalogue.md#82-fuel-price-change) |

Map each till and card terminal to the station so imported payments can be assigned to cashiers.

## 4. What AFMS creates for you

Some records are created automatically as a side effect of a master (design guide D34, proposed):

| When you save | AFMS creates |
|---|---|
| A Station | A *Walk-in* customer for the station (`forecourt/setup/walk_in_customer.py`) |
| A Fuel Tank | One ERPNext Warehouse for the tank (`forecourt/setup/fuel_tank_warehouse.py`) |

Some master fields lock once used: nozzle opening readings after a shift uses the nozzle (FMS-M609), a tank's opening dip after stock is recorded (FMS-M610). Later reading changes go through a **Meter Change** (FMS-M607).

## 5. Checks before the first shift

- [ ] Every active nozzle has a tank at the same station
- [ ] Every tank has a warehouse and an opening dip
- [ ] Every fuel item has a submitted price
- [ ] The station has an active shift template
- [ ] Station staff have User Permissions on the station
- [ ] Mode of Payment accounts are set for the company (otherwise close fails with FMS-P301)

---

| | |
|---|---|
| **Previous** | [Accountant Guide](../09-user-guides/accountant-guide.md) |
| **Next** | [User Management](user-management.md) |
| **Parent** | [Documentation Index](../INDEX.md) |
| **Home** | [Documentation Home](../README.md) |
| **Related** | [docs/v1/catalogue.md](../../v1/catalogue.md) · [Security and Permissions](../04-architecture/security-and-permissions.md) |

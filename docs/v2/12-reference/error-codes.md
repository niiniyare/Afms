# Error Codes

[Documentation Home](../README.md) › [Index](../INDEX.md) › Reference › Error Codes

| Field | Value |
|---|---|
| **Title** | FMS Error Code Reference |
| **ID** | DOC-12-001 |
| **Version** | 0.1 |
| **Status** | Draft |
| **Audience** | Station users, support, developers, QA |
| **Last Reviewed** | 2026-12-02 (codes compared with `forecourt/errors.py` on `main` @ `9f9ff55`) |
| **Source** | docs/v1/fms.md §15.3 (cause and fix text); forecourt/errors.py (code list) |
| **Related Decisions** | D36 (proposed, M6xx range); Q-09 (open) |
| **Related Documents** | [Shift Operations](../03-domain/shift-operations.md) · [Shift Management](../09-user-guides/shift-management.md) · [Known Gaps](../01-project/known-gaps.md) |

> **Where the full text lives.** The cause and fix for each code are maintained in the design guide's error catalogue, [docs/v1/fms.md §15.3](../../v1/fms.md#153-error-catalogue). Project rules (`CLAUDE.md` §6) say a new code is added to `forecourt/errors.py` **and** that catalogue. This page lists every code and where it is documented, so differences are visible. It does not copy the cause and fix text.

---

## Table of contents

1. [Reading an error](#1-reading-an-error)
2. [Code ranges](#2-code-ranges)
3. [Shift creation codes](#3-shift-creation-codes)
4. [All codes](#4-all-codes)
5. [Differences between code and documentation](#5-differences-between-code-and-documentation)

---

## 1. Reading an error

Every FMS message reads `[FMS-X999] message`, states the cause in plain words and says how to fix it. Errors are raised as `FMSValidationError` or `FMSPermissionError` (`forecourt/errors.py`).

`FMS-P399` is the catch-all from `fms_error_wrapper`: station users see a coded message instead of a traceback, and the details go to the Error Log.

## 2. Code ranges

| Range | Area |
|---|---|
| FMS-S1xx | Shift gates and shift entry |
| FMS-W1xx | Meters and drift |
| FMS-T2xx | Tanks, dips and deliveries |
| FMS-P3xx | Posting and accounting setup |
| FMS-I4xx | Integrations |
| FMS-C5xx | Corrections and cancellation |
| FMS-M6xx | Masters and settings (D36, proposed) |
| FMS-D7xx | Dry stock (reserved in `fms-nonfuel.md`; not in code; dry stock is parked, Q-12) |

## 3. Shift creation codes

The *New Shift* dialog (FMS-U05) checks before creating a shift (`forecourt/forecourt_shift/create.py`):

| Code | Check |
|---|---|
| FMS-S116 | Another draft shift is open at the station. Also used by the close gate for a pending or rejected approval | Both |
| FMS-S118 | No price for a fuel item at the station on the shift date |
| FMS-S119 | No active shift template with the chosen name |

FMS-S117 is reserved. FMS-S116 is also used by the close gate for a pending or rejected approval; see [section 5](#5-differences-between-code-and-documentation).

## 4. All codes

Legend: **Both** = in `errors.py` and design guide §15.3. **Code only** = constant in `errors.py`, no catalogue row. **Doc only** = catalogue row, no constant in code.

| Code | Meaning (short) | Documented in |
|---|---|---|
| FMS-S101 | Closing reading below opening; rollover not ticked | Both |
| FMS-S102 | Opening reading does not match previous closing | Both |
| FMS-S103 | Tank has no closing dip | Both |
| FMS-S104 | Nozzle reading row has no cashier | Both |
| FMS-S105 | Cashier difference not resolved | Both |
| FMS-S106 | Tank variance outside tolerance without reason or approval | Both |
| FMS-S107 | Credit customer or vehicle over limit without approval | Both |
| FMS-S108 | Credit litres exceed metered litres for a product | Both |
| FMS-S109 | Expense missing type or above limit | Both |
| FMS-S110 | Shift window overlaps another submitted shift | Both |
| FMS-S111 | Payment feed entries not assigned to a cashier | Both |
| FMS-S112 | Price segment has no meter readings | Both |
| FMS-S113 | Draft Fuel Own Use in the shift window | Both |
| FMS-S114 | Duplicate or missing mobile money or card reference | Both |
| FMS-S115 | Test volume above the nozzle's limit | Both |
| FMS-S116 | Approval pending or rejected; approver is the preparer. Also used at shift creation for "open shift exists" | Code only |
| FMS-S117 | Reserved | Code only |
| FMS-S118 | No price for a fuel item on the shift date | Both |
| FMS-S119 | No active shift template for the station | Both |
| FMS-S120 | Close already in progress for this shift | Code only |
| FMS-S121 | Opening readings, tank openings or previous shift changed after creation | Both |
| FMS-S122 | Abandon not allowed, or an abandoned shift edited or submitted | Both |
| FMS-S123 | Meter or tank row added, deleted, duplicated or replaced after creation | Both |
| FMS-S124 | Meter or tank row incomplete, or its fixed fields changed | Both |
| FMS-S125 | Service invoice does not meet the shift service-invoice rules | Both |
| FMS-S126 | Item sale uses a fuel or stock item (Q-12) | Both |
| FMS-W102 | Meter value exceeds the nozzle maximum | Both |
| FMS-W103 | Meter drift beyond tolerance without reason | Both |
| FMS-W104 | Previous shift still a draft; openings may be provisional | Code only |
| FMS-T201 | No calibration chart valid on the date | Both |
| FMS-T202 | Dip exceeds chart maximum depth | Both |
| FMS-T203 | Tank rose without a submitted GRN | Both |
| FMS-T204 | Draft GRN in the shift window | Both |
| FMS-T205 | Delivery shortage beyond tolerance without reason | Both |
| FMS-T206 | GRN fuel line has no delivery dip | Both |
| FMS-P301 | Mode of Payment has no account for the company | Both |
| FMS-P302 | Negative stock in a tank warehouse | Both |
| FMS-P303 | Station has no till account (or no safe account when drops are posted) | Code only |
| FMS-P304 | Forecourt Company Settings account missing for a posting | Code only |
| FMS-P305 | Shift already has posted documents; posting not repeated | Code only |
| FMS-P306 | Expense Type has no expense account for the company | Code only |
| FMS-P399 | Unexpected error; see Error Log | Code only |
| FMS-I401 | Payment feed message failed | Both |
| FMS-C501 | Shift Correction needs director approval | Both |
| FMS-C502 | Shift-generated document cannot be cancelled directly | Both |
| FMS-C503 | Only the latest closed shift can be cancelled | Both |
| FMS-C504 | Correction would raise a sale; not supported | Code only |
| FMS-C505 | Shift has no walk-in Sales Invoice to credit | Code only |
| FMS-M601 | Station code does not match the pattern | Both |
| FMS-M602 | Account of the wrong company or type | Both |
| FMS-M603 | Sales basis is not a recorded meter | Both |
| FMS-M604 | Tank capacity or safe fill invalid | Both |
| FMS-M605 | Calibration chart rows not strictly increasing | Both |
| FMS-M606 | Nozzle tank belongs to another station | Both |
| FMS-M607 | Last readings change only through a shift or Meter Change | Both |
| FMS-M608 | Fuel Tank with stock history cannot be deleted | Code only |
| FMS-M609 | Nozzle openings locked once a shift uses the nozzle | Code only |
| FMS-M610 | Tank opening dip locked once stock is recorded | Code only |
| FMS-M630 | Station Group has children; cannot unset *Is Group* | Code only |

## 5. Differences between code and documentation

Checked 2026-12-02 against `main` @ `9f9ff55`. These are documentation or code gaps, not decisions. They are tracked in [Known Gaps](../01-project/known-gaps.md).

| Item | Finding |
|---|---|
| S117, S120, W104, P303–P306, P399, C504, C505, M608–M610, M630 | In `errors.py` but missing from design guide §15.3. `CLAUDE.md` §6 requires both. |
| S116 | Two meanings: "another draft shift is open" (`errors.py`, `create.py`, `openings.py`, design guide) and the close gate for a pending or rejected approval (`_gate_shift_approval` in `forecourt_shift.py`). |

---

| | |
|---|---|
| **Previous** | [Operations Runbooks](../11-operations/runbooks.md) |
| **Next** | [API Reference](api-reference.md) |
| **Parent** | [Documentation Index](../INDEX.md) |
| **Home** | [Documentation Home](../README.md) |
| **Related** | [docs/v1/fms.md §15.3](../../v1/fms.md#153-error-catalogue) |

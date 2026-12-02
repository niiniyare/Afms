# Architecture Decision Index

[Documentation Home](../../README.md) › [Index](../../INDEX.md) › Architecture › Architecture Decision Index

| Field | Value |
|---|---|
| **Title** | Architecture Decision Index |
| **ID** | DOC-04-ADR-00 |
| **Status** | Active |
| **Audience** | Developers, architects |
| **Last Reviewed** | 2026-12-01 |
| **Source** | docs/v2/01-project/governance/decision-register.md |
| **Related Documents** | [Decision Register](../../01-project/governance/decision-register.md) · [Open Decisions](../../01-project/governance/open-decisions.md) · [Architecture Overview](../architecture-overview.md) |

---

## About this index

AFMS uses a **central decision register** rather than individual ADR files. The authoritative record for all decisions is:

**[docs/v2/01-project/governance/decision-register.md](../../01-project/governance/decision-register.md)**

This file provides a quick reference to decisions with direct architectural impact. For full context, rationale, and status of every decision, consult the register.

---

## Decided — architecture impact

| ID | Date | Decision | Architectural effect |
|---|---|---|---|
| **D19** | 2026-10-20 | `status` and `approval_state` are separate fields | Controller sets `status` (data-derived: Draft/Closed). Frappe Workflow sets `approval_state`. They never overlap. |
| **D37** | 2026-11-06 | Dry stock count model: count-based (Mode A); the outgoing cashier declares the quantity in hand at handover | Variance is `(opening + receipts − posted outflows) − declared in-hand`. Not yet built; non-fuel work is parked by Q-12. |
| **D39** | 2026-11-06 | Service Job auto-fill: `station`, `company`, `shift` and `attendant` filled on load | Requires an open shift at the station, otherwise the form shows an error. Not yet built; non-fuel work is parked by Q-12. |
| **D51** | 2026-11-06 | Dry Stock Ledger Entry is the fifth FMS ledger | Not yet built. When built, it follows the same append-only pattern as the other four ledgers. |
| **D52** | 2026-11-06 | Station Stock Location: several warehouses per station by purpose; `shop_warehouse` on Station stays the default | Additive master. Not yet built (task FMS-S02, proposed). |

---

## Open — blocking architecture work

| ID | Question | Impact if deferred |
|---|---|---|
| **D1** | Deployment model: shared site vs separate sites vs mixed | Affects multi-tenancy configuration, ops runbooks, customer onboarding |
| **D2** | HRMS deductions: required or optional? | Affects cashier shortage recovery path; Staff Shortage Receivable is the fallback |

---

## Open — proposed defaults

Decisions D16–D36 are proposed defaults from the design guide, except D19 (decided 2026-10-20); [docs/v1/decisions.md](../../../v1/decisions.md) records D16 and D17 as OPEN. In D37–D62, D37, D39, D51 and D52 are decided (2026-11-06); the rest are proposed. Proposed defaults are built as written but flagged in pull requests for review. See [Open Decisions](../../01-project/governance/open-decisions.md) for the full list and option analysis.

---

| | |
|---|---|
| **Previous** | [Deployment](../deployment.md) |
| **Next** | [DocType Catalogue](../../05-functional-specifications/doctype-catalogue.md) |
| **Home** | [Documentation Home](../../README.md) |
| **Related** | [Decision Register](../../01-project/governance/decision-register.md) · [Open Decisions](../../01-project/governance/open-decisions.md) |
| **Up** | [Architecture Overview](../architecture-overview.md) |

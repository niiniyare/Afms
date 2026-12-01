# Architecture Decision Index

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
| **D37** | 2026-11-06 | Shift Correction model — targeted, director-approved | Corrections cancel individual ERPNext documents and re-post. Original ledger entries are marked `superseded_by`. |
| **D39** | 2026-11-06 | Cancel guard model — `frappe.flags.fms_correction` | Generated documents refuse direct cancellation. Correction code sets the flag before cancelling. Error FMS-C502. |
| **D51** | 2026-11-06 | Dry Stock Ledger Entry is the fifth FMS ledger | Not yet built. When built, it follows the same append-only pattern as the other four ledgers. |
| **D52** | 2026-11-06 | Forecourt Services is a separate module | Non-fuel inventory and service job sheet live in `forecourt/forecourt_services/`. Not yet built. |

---

## Open — blocking architecture work

| ID | Question | Impact if deferred |
|---|---|---|
| **D1** | Deployment model: shared site vs separate sites vs mixed | Affects multi-tenancy configuration, ops runbooks, customer onboarding |
| **D2** | HRMS deductions: required or optional? | Affects cashier shortage recovery path; Staff Shortage Receivable is the fallback |

---

## Open — proposed defaults

Decisions D16–D36 and D38–D62 are proposed defaults awaiting owner confirmation. They are built as written but flagged in pull requests for review. See [Open Decisions](../../01-project/governance/open-decisions.md) for the full list and option analysis.

---

| | |
|---|---|
| **Up** | [Architecture Overview](../architecture-overview.md) |
| **Home** | [Documentation Home](../../README.md) |
| **Related** | [Decision Register](../../01-project/governance/decision-register.md) · [Open Decisions](../../01-project/governance/open-decisions.md) |

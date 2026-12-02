# AFMS Documentation — Version 2

Documentation Home · [Index](INDEX.md) · [How to read these docs](DOCUMENTATION-GUIDE.md)

**Automated Forecourt Management System** built on Frappe Framework v16 + ERPNext v16.

AFMS serves fuel stations owned by companies, dealers and investors. Station managers post each shift; the system reconciles fuel inventory and cash, then posts native ERPNext accounting and stock entries. It answers three questions at every shift close:

1. **Is the fuel all there?** (wetstock: tanks, dips, meters, deliveries)
2. **Is the money all there?** (shift and cashier reconciliation)
3. **What did we earn, owe and are owed?** (ERPNext accounting, group reporting)

---

## Documentation versions

| Version | Location | Purpose |
|---|---|---|
| **Version 2** (current) | `docs/v2/` — this directory | Professional, structured, audience-oriented documentation |
| Version 1 (source specifications) | [`docs/v1/`](../v1/) | The detailed specifications named in `CLAUDE.md`: design guide, catalogue, decisions, reporting catalogue and others |
| Archive | [`docs/v2/archive/`](archive/audits/README.md) | Prior audits and superseded documents |

Version 2 is the structured, navigable layer: it summarises the specifications for each audience and links to the exact v1 section. The v1 files are not frozen: `CLAUDE.md` names `docs/v1/fms.md` (behaviour) and `docs/v1/catalogue.md` (names) as authoritative, and they are still updated when decisions change (for example Q-12 in commit `f912e30`). If a v2 page and its v1 source disagree, follow the v1 source and record the difference in [Known Gaps](01-project/known-gaps.md).

---

## Navigation by section

| Section | Description |
|---|---|
| [01 — Project](01-project/project-overview.md) | Purpose, stakeholders, scope, governance, implementation status |
| [02 — Product](02-product/product-overview.md) | What AFMS does, design principles, scope, roadmap, glossary |
| [03 — Domain](03-domain/forecourt-operations.md) | Business domain: wetstock, shifts, cashier accountability, business rules |
| [04 — Architecture](04-architecture/architecture-overview.md) | System architecture, data model, integrations, security, deployment |
| [05 — Functional Specifications and Reporting](05-functional-specifications/doctype-catalogue.md) | DocTypes, [reports and outputs](05-functional-specifications/outputs-and-listings.md), workflows |
| [06 — Engineering](06-engineering/development-setup.md) | Dev setup, repository structure, coding standards, implementation guide |
| [07 — Quality Assurance](07-quality-assurance/testing-strategy.md) | Test strategy, test cases, agent testing guide |
| [08 — CI/CD](08-ci-cd/ci-cd-guide.md) | Pipeline overview, automated checks, failure interpretation |
| [09 — User Guides](09-user-guides/getting-started.md) | Station managers, supervisors, cashiers, accountants |
| [10 — Administration](10-administration/setup-guide.md) | Setup, configuration, user management |
| [11 — Operations](11-operations/runbooks.md) | Runbooks: backups, monitoring, deploy, upgrades |
| [12 — Reference](12-reference/error-codes.md) | Error codes, API reference |
| [13 — Tutorials and Articles](13-tutorials/README.md) | Conventions and topics for tutorials and blog posts |
| [Archive](archive/audits/README.md) | Prior audits |

---

## Quick navigation by audience

| Audience | Start here |
|---|---|
| **Company owners / directors** | [Product Overview](02-product/product-overview.md) → [Scope and Roadmap](02-product/scope-and-roadmap.md) |
| **Project managers / product owners** | [Project Overview](01-project/project-overview.md) → [Implementation Status](01-project/implementation-status.md) → [Decision Register](01-project/governance/decision-register.md) |
| **Business analysts** | [Forecourt Operations](03-domain/forecourt-operations.md) → [Business Rules](03-domain/business-rules.md) |
| **Developers** | [Architecture Overview](04-architecture/architecture-overview.md) → [Coding Standards](06-engineering/coding-standards.md) → [Development Setup](06-engineering/development-setup.md) |
| **QA engineers / human testers** | [Testing Strategy](07-quality-assurance/testing-strategy.md) → [Known Gaps](01-project/known-gaps.md) |
| **Browser agents / web testing agents** | [Agent Testing Guide](07-quality-assurance/agent-testing-guide.md) |
| **CI/CD pipelines** | [CI/CD Guide](08-ci-cd/ci-cd-guide.md) → [Error Codes](12-reference/error-codes.md) |
| **Station managers / supervisors** | [Getting Started](09-user-guides/getting-started.md) → [Shift Management](09-user-guides/shift-management.md) |
| **Cashiers / attendants** | [Cashier Guide](09-user-guides/cashier-guide.md) |
| **Accountants** | [Accountant Guide](09-user-guides/accountant-guide.md) → [Cashier and Financial](03-domain/cashier-and-financial.md) |
| **Writers of tutorials and blog posts** | [Tutorials and Articles](13-tutorials/README.md) |
| **System administrators** | [Setup Guide](10-administration/setup-guide.md) → [User Management](10-administration/user-management.md) |
| **Operations / DevOps** | [Deployment](04-architecture/deployment.md) → [Runbooks](11-operations/runbooks.md) |

---

## Key project documents

| Document | Location | Purpose |
|---|---|---|
| Developer rules (CLAUDE.md) | [`/CLAUDE.md`](../../CLAUDE.md) | Rules for developers and agents; read before every task |
| Task list | [`/TASKS.md`](../../TASKS.md) | Implementation tasks and progress |
| Decision register | [01-project/governance/decision-register.md](01-project/governance/decision-register.md) | All architecture and product decisions |
| Open decisions | [01-project/governance/open-decisions.md](01-project/governance/open-decisions.md) | Decisions requiring owner sign-off |

---

*This documentation system follows the standards defined in [DOCUMENTATION-STANDARDS.md](DOCUMENTATION-STANDARDS.md). Read [DOCUMENTATION-GUIDE.md](DOCUMENTATION-GUIDE.md) to understand how to navigate and contribute.*

---

| | |
|---|---|
| **Next** | [Documentation Index](INDEX.md) |

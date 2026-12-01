# AFMS Documentation Index — Version 2

Complete index of all documents in the Version 2 documentation system.

| Path | Description | Audience | Status |
|---|---|---|---|
| [README.md](README.md) | Documentation hub and navigation | All | Implemented |
| [INDEX.md](INDEX.md) | This index | All | Implemented |
| [DOCUMENTATION-GUIDE.md](DOCUMENTATION-GUIDE.md) | How to read and navigate documentation | All | Implemented |
| [DOCUMENTATION-STANDARDS.md](DOCUMENTATION-STANDARDS.md) | Standards for documentation contributors | Contributors | Implemented |
| **01 — Project** | | | |
| [01-project/project-overview.md](01-project/project-overview.md) | Project purpose, stakeholders, scope, milestones | Stakeholders, PMs | Implemented |
| [01-project/governance/decision-register.md](01-project/governance/decision-register.md) | All architecture and product decisions | PMs, Developers | Implemented |
| [01-project/governance/open-decisions.md](01-project/governance/open-decisions.md) | Decisions requiring owner sign-off | Owner, PMs | Implemented |
| [01-project/implementation-status.md](01-project/implementation-status.md) | Task section-by-section progress | PMs, Developers | Implemented |
| **02 — Product** | | | |
| [02-product/product-overview.md](02-product/product-overview.md) | What AFMS does, design principles, MVP scope | Stakeholders, Analysts | Implemented |
| [02-product/scope-and-roadmap.md](02-product/scope-and-roadmap.md) | Phased roadmap and deferred scope | Stakeholders, PMs | Implemented |
| [02-product/glossary.md](02-product/glossary.md) | A–Z glossary of AFMS terms | All | Implemented |
| **03 — Domain** | | | |
| [03-domain/forecourt-operations.md](03-domain/forecourt-operations.md) | Fuel station domain: who does what, accountability | Analysts, Trainers | Implemented |
| [03-domain/wetstock-management.md](03-domain/wetstock-management.md) | Tank reconciliation, dips, meters, GRNs | Developers, QA | Implemented |
| [03-domain/shift-operations.md](03-domain/shift-operations.md) | Shift lifecycle, gates, posting, corrections | Developers, QA | Implemented |
| [03-domain/cashier-and-financial.md](03-domain/cashier-and-financial.md) | Cashier accountability, expected/accounted, payments | Developers, Accountants | Implemented |
| [03-domain/business-rules.md](03-domain/business-rules.md) | Non-negotiable architecture and business rules | Developers, QA | Implemented |
| **04 — Architecture** | | | |
| [04-architecture/architecture-overview.md](04-architecture/architecture-overview.md) | Stack, modules, layers, key design decisions | Developers, Architects | Implemented |
| [04-architecture/data-model.md](04-architecture/data-model.md) | Entity hierarchy, ledgers, custom fields | Developers, Architects | Implemented |
| [04-architecture/integrations.md](04-architecture/integrations.md) | Integration Inbox, payments, fiscal, Mode B (Proposed) | Developers, Integration | Implemented |
| [04-architecture/security-and-permissions.md](04-architecture/security-and-permissions.md) | Roles, permission hooks, Station User Permissions | Developers, Admins | Implemented |
| [04-architecture/deployment.md](04-architecture/deployment.md) | Deployment options, hosting platforms, bench | Architects, Ops | Implemented |
| [04-architecture/decisions/adr-index.md](04-architecture/decisions/adr-index.md) | Architecture decision quick reference | Developers, Architects | Implemented |
| **05 — Functional Specifications** | | | |
| [05-functional-specifications/doctype-catalogue.md](05-functional-specifications/doctype-catalogue.md) | DocType summary; link to v1 for field details | Developers, QA | Implemented |
| [05-functional-specifications/report-catalogue.md](05-functional-specifications/report-catalogue.md) | Report identifiers, build status, framework | Developers, QA | Implemented |
| [05-functional-specifications/workflows.md](05-functional-specifications/workflows.md) | Approval workflows: shift, correction, price change | Developers, PMs | Implemented |
| **06 — Engineering** | | | |
| [06-engineering/development-setup.md](06-engineering/development-setup.md) | Prerequisites, bench setup, key commands | Developers | Implemented |
| [06-engineering/repository-structure.md](06-engineering/repository-structure.md) | App layout, modules, special directories | Developers | Implemented |
| [06-engineering/coding-standards.md](06-engineering/coding-standards.md) | 12 architecture rules, conventions, SQL, errors | Developers | Implemented |
| [06-engineering/implementation-guide.md](06-engineering/implementation-guide.md) | Task workflow, branch naming, skills, PR checklist | Developers | Implemented |
| **07 — Quality Assurance** | | | |
| [07-quality-assurance/testing-strategy.md](07-quality-assurance/testing-strategy.md) | Test layers, priorities, invariants, commands | Developers, QA | Implemented |
| [07-quality-assurance/agent-testing-guide.md](07-quality-assurance/agent-testing-guide.md) | Explicit guide for browser-based testing agents | Testing Agents | Implemented |
| **08 — CI/CD** | | | |
| [08-ci-cd/ci-cd-guide.md](08-ci-cd/ci-cd-guide.md) | Pipeline jobs, commands, failure interpretation | CI/CD, Developers | Implemented |
| **09 — User Guides** | | | |
| [09-user-guides/getting-started.md](09-user-guides/getting-started.md) | First-time user guide for station managers | Station Managers | Implemented |
| [09-user-guides/shift-management.md](09-user-guides/shift-management.md) | Creating, filling and closing shifts | Station Managers | Implemented |
| [09-user-guides/cashier-guide.md](09-user-guides/cashier-guide.md) | Cashier accountability, collections, cash counts | Cashiers | Implemented |
| **10 — Administration** | | | |
| [10-administration/setup-guide.md](10-administration/setup-guide.md) | 10-step system setup procedure | Admins | Implemented |
| [10-administration/user-management.md](10-administration/user-management.md) | Roles, Station User Permissions, personas | Admins | Implemented |
| **11 — Operations** | | | |
| [11-operations/runbooks.md](11-operations/runbooks.md) | Operational runbooks: backup, monitoring, deploy | Ops | Implemented |
| [11-operations/deployment-guide.md](11-operations/deployment-guide.md) | Deployment options, production checklist, upgrades | Ops, Admins | Implemented |
| **14 — Reference** | | | |
| [14-reference/error-codes.md](14-reference/error-codes.md) | All FMS error codes with cause and resolution | Developers, QA, Support | Implemented |
| [14-reference/api-reference.md](14-reference/api-reference.md) | Whitelisted methods, Mode B API (Proposed) | Developers, Integration | Implemented |
| **15 — Project Tracking** | | | |
| [15-project-tracking/implementation-status.md](15-project-tracking/implementation-status.md) | Detailed task status with known gaps | PMs, Developers | Implemented |
| [15-project-tracking/known-gaps.md](15-project-tracking/known-gaps.md) | Audit-identified gaps, priorities, remediation | Developers, PMs | Implemented |
| **Archive** | | | |
| [archive/audits/README.md](archive/audits/README.md) | Archive index | Reference | Implemented |
| [archive/audits/AUDIT-2026-11-17.md](archive/audits/AUDIT-2026-11-17.md) | Prior audit at commit dcc19d2 (2026-11-17) | Reference | Superseded |

---

**Version 1 documents** are at [`docs/v1/`](../v1/). They are preserved as-is and are not listed here.

[← Documentation Home](README.md)

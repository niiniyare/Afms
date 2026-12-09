# AFMS Documentation Index — Version 2

[Documentation Home](README.md) › Index

Every document in the Version 2 documentation system, in reading order. The **Status** column uses the labels in [DOCUMENTATION-GUIDE.md §3](DOCUMENTATION-GUIDE.md#3-status-labels) and describes the *document*, not the feature.

| Path | Description | Audience | Status |
|---|---|---|---|
| [README.md](README.md) | Documentation hub and navigation | All | Implemented |
| [INDEX.md](INDEX.md) | This index | All | Implemented |
| [DOCUMENTATION-GUIDE.md](DOCUMENTATION-GUIDE.md) | How to read and navigate documentation | All | Implemented |
| [DOCUMENTATION-STANDARDS.md](DOCUMENTATION-STANDARDS.md) | Standards for documentation contributors | Contributors | Implemented |
| **01 — Project** | | | |
| [01-project/project-overview.md](01-project/project-overview.md) | Project purpose, stakeholders, scope, milestones | Stakeholders, PMs | Implemented |
| [01-project/governance/decision-register.md](01-project/governance/decision-register.md) | Architecture and product decisions | PMs, Developers | Implemented |
| [01-project/governance/open-decisions.md](01-project/governance/open-decisions.md) | Decisions requiring owner sign-off | Owner, PMs | Implemented |
| [01-project/implementation-status.md](01-project/implementation-status.md) | Task progress by section, from TASKS.md | PMs, Developers | Implemented |
| [01-project/known-gaps.md](01-project/known-gaps.md) | Differences between docs, TASKS.md and code; audit findings revalidated | Owner, Developers, QA | Draft |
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
| [04-architecture/deployment.md](04-architecture/deployment.md) | Deployment options (D1 open), configuration points | Architects, Ops | Partial |
| [04-architecture/decisions/adr-index.md](04-architecture/decisions/adr-index.md) | Architecture decision quick reference | Developers, Architects | Implemented |
| **05 — Functional Specifications and Reporting** | | | |
| [05-functional-specifications/doctype-catalogue.md](05-functional-specifications/doctype-catalogue.md) | DocType summary; links to v1 catalogue for field details | Developers, QA | Implemented |
| [05-functional-specifications/outputs-and-listings.md](05-functional-specifications/outputs-and-listings.md) | Reports and outputs: index, domains, filter framework, build status | Developers, QA, Accountants | Partial |
| [05-functional-specifications/workflows.md](05-functional-specifications/workflows.md) | Approval workflows: shift, correction, price change | Developers, PMs | Implemented |
| **06 — Engineering** | | | |
| [06-engineering/development-setup.md](06-engineering/development-setup.md) | Prerequisites, bench setup, key commands | Developers | Implemented |
| [06-engineering/repository-structure.md](06-engineering/repository-structure.md) | App layout, modules, special directories | Developers | Implemented |
| [06-engineering/coding-standards.md](06-engineering/coding-standards.md) | Architecture rules, conventions, SQL, errors | Developers | Implemented |
| [06-engineering/implementation-guide.md](06-engineering/implementation-guide.md) | Task workflow, branch naming, skills, PR checklist | Developers | Implemented |
| **07 — Quality Assurance** | | | |
| [07-quality-assurance/testing-strategy.md](07-quality-assurance/testing-strategy.md) | Test layers, priorities, invariants, commands | Developers, QA | Implemented |
| [07-quality-assurance/agent-testing-guide.md](07-quality-assurance/agent-testing-guide.md) | Guide for browser-based testing agents | Testing Agents | Implemented |
| **08 — CI/CD** | | | |
| [08-ci-cd/ci-cd-guide.md](08-ci-cd/ci-cd-guide.md) | Pipeline jobs, commands, failure interpretation | CI/CD, Developers | Implemented |
| **09 — User Guides** | | | |
| [09-user-guides/getting-started.md](09-user-guides/getting-started.md) | First steps, workspaces and daily routine | Station managers | Draft |
| [09-user-guides/shift-management.md](09-user-guides/shift-management.md) | Create, fill in, clear readiness and close a shift | Station managers, Supervisors | Draft |
| [09-user-guides/desk-screens.md](09-user-guides/desk-screens.md) | Desk navigation, the Overview and Shift Entry pages, role access and limitations | Station staff, developers | Draft |
| [09-user-guides/cashier-guide.md](09-user-guides/cashier-guide.md) | Cashier balance, end-of-shift duties, shortages | Cashiers | Draft |
| [09-user-guides/accountant-guide.md](09-user-guides/accountant-guide.md) | Clearing accounts, statement import, bank reconciliation | Accountants | Draft |
| **10 — Administration** | | | |
| [10-administration/setup-guide.md](10-administration/setup-guide.md) | Setup order for a company and station | Administrators | Draft |
| [10-administration/user-management.md](10-administration/user-management.md) | Roles, station access, approval rules | Administrators | Draft |
| **11 — Operations** | | | |
| [11-operations/runbooks.md](11-operations/runbooks.md) | Backup, monitoring, deploy, upgrade (not yet exercised) | Ops | Draft |
| **12 — Reference** | | | |
| [12-reference/error-codes.md](12-reference/error-codes.md) | Every FMS error code and where it is documented | Users, Support, Developers | Draft |
| [12-reference/api-reference.md](12-reference/api-reference.md) | Whitelisted methods in code | Developers, Integration | Draft |
| **13 — Tutorials and Articles** | | | |
| [13-tutorials/README.md](13-tutorials/README.md) | Conventions and candidate topics for tutorials and blog articles | Authors | Draft |
| **Archive** | | | |
| [archive/audits/README.md](archive/audits/README.md) | Audit archive index | Reference | Implemented |
| [archive/audits/AUDIT-2026-11-17.md](archive/audits/AUDIT-2026-11-17.md) | Audit at commit `dcc19d2` (2026-11-17) | Reference | Superseded |

---

## Version 1 sources

The v1 files remain the detailed specifications named in `CLAUDE.md`. v2 pages summarise them and link to them.

| File | Content |
|---|---|
| [v1/fms.md](../v1/fms.md) | Design guide: behaviour, rules, formulas, gates, error catalogue, open decisions |
| [v1/catalogue.md](../v1/catalogue.md) | DocType catalogue: authoritative for names |
| [v1/decisions.md](../v1/decisions.md) | Decision log |
| [v1/reporting-catalogue.md](../v1/reporting-catalogue.md) | Full specification of every report and output |
| [v1/ui-ux-design-guide.md](../v1/ui-ux-design-guide.md) | UI/UX design and interaction guide |
| [v1/fms-nonfuel.md](../v1/fms-nonfuel.md) | Non-fuel design (proposed; dry stock parked by Q-12) |
| [v1/loyalty-promotions-commissions.md](../v1/loyalty-promotions-commissions.md) | Loyalty, promotions and commissions design (proposal; LP-01 to LP-30 proposed) |
| [v1/test-cases.md](../v1/test-cases.md) | Test case catalogue |
| [v1/bank-reconciliation-guide.md](../v1/bank-reconciliation-guide.md) | Bank statement import and reconciliation steps |
| [v1/ops-runbooks.md](../v1/ops-runbooks.md) | Operations runbooks with full commands |
| [v1/dev-setup.md](../v1/dev-setup.md) | Development setup notes |

---

| | |
|---|---|
| **Home** | [Documentation Home](README.md) |
| **Next** | [Documentation Guide](DOCUMENTATION-GUIDE.md) |

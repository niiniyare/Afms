# Documentation Guide

[Documentation Home](README.md) › [Index](INDEX.md) › Documentation Guide

**How to read, navigate and contribute to AFMS Version 2 documentation.**

---

## Table of contents

1. [Version 1 vs Version 2](#1-version-1-vs-version-2)
2. [How to find information](#2-how-to-find-information)
3. [Status labels](#3-status-labels)
4. [Document metadata](#4-document-metadata)
5. [How decisions are recorded](#5-how-decisions-are-recorded)
6. [How to propose documentation changes](#6-how-to-propose-documentation-changes)

---

## 1. Version 1 vs Version 2

| | Version 1 | Version 2 |
|---|---|---|
| Location | `docs/v1/` | `docs/v2/` |
| Purpose | Detailed source specifications named in `CLAUDE.md` | Structured, audience-oriented layer over the specifications |
| Audience | Developers, owner, reviewers needing full detail | All audiences |
| Status | Maintained; not rewritten or restructured | Actively maintained |
| Updates | Decision and specification changes, as `CLAUDE.md` requires | New audience-oriented pages and summaries |

**Version 1** contains the original documentation files (`fms.md`, `catalogue.md`, `decisions.md`, etc.), moved to `docs/v1/` in commit `f912e30`. They are the detailed specifications: `CLAUDE.md` names the design guide as authoritative for behaviour and the catalogue as authoritative for names, and both are still updated when a decision changes. They are not restructured or rewritten as part of v2. Many v2 documents link to v1 for detail.

**Version 2** is the structured, audience-oriented documentation system. If a v2 summary disagrees with its v1 source, the v1 source wins until the owner decides otherwise; record the difference in [Known Gaps](01-project/known-gaps.md). Where v2 says "see `docs/v1/file.md` for details", that link is deliberate — the v1 source is more detailed than the v2 summary.

---

## 2. How to find information

### By audience

| You are | Start here |
|---|---|
| Company owner / director | [02-product/product-overview.md](02-product/product-overview.md) |
| Project manager | [01-project/project-overview.md](01-project/project-overview.md) |
| Product owner / business analyst | [03-domain/forecourt-operations.md](03-domain/forecourt-operations.md) |
| Developer (new to the project) | [04-architecture/architecture-overview.md](04-architecture/architecture-overview.md) → [06-engineering/development-setup.md](06-engineering/development-setup.md) |
| Developer (implementing a task) | [06-engineering/implementation-guide.md](06-engineering/implementation-guide.md) → [06-engineering/coding-standards.md](06-engineering/coding-standards.md) |
| QA / human tester | [07-quality-assurance/testing-strategy.md](07-quality-assurance/testing-strategy.md) |
| Browser-based testing agent | [07-quality-assurance/agent-testing-guide.md](07-quality-assurance/agent-testing-guide.md) |
| CI/CD pipeline | [08-ci-cd/ci-cd-guide.md](08-ci-cd/ci-cd-guide.md) |
| Station manager / supervisor | [09-user-guides/getting-started.md](09-user-guides/getting-started.md) |
| Cashier / attendant | [09-user-guides/cashier-guide.md](09-user-guides/cashier-guide.md) |
| Accountant | [09-user-guides/accountant-guide.md](09-user-guides/accountant-guide.md) |
| Tutorial or blog author | [13-tutorials/README.md](13-tutorials/README.md) |
| System administrator | [10-administration/setup-guide.md](10-administration/setup-guide.md) |
| Operations / DevOps | [04-architecture/deployment.md](04-architecture/deployment.md) → [11-operations/runbooks.md](11-operations/runbooks.md) |

### By topic

| Topic | Document |
|---|---|
| What AFMS does | [02-product/product-overview.md](02-product/product-overview.md) |
| Architecture rules (non-negotiable) | [03-domain/business-rules.md](03-domain/business-rules.md) |
| System architecture diagram | [04-architecture/architecture-overview.md](04-architecture/architecture-overview.md) |
| DocType names and fields | [05-functional-specifications/doctype-catalogue.md](05-functional-specifications/doctype-catalogue.md) + [../v1/catalogue.md](../v1/catalogue.md) |
| All decisions (open and decided) | [01-project/governance/decision-register.md](01-project/governance/decision-register.md) |
| Decisions requiring sign-off | [01-project/governance/open-decisions.md](01-project/governance/open-decisions.md) |
| Error codes | [12-reference/error-codes.md](12-reference/error-codes.md) |
| Tank reconciliation formula | [03-domain/wetstock-management.md](03-domain/wetstock-management.md) |
| Shift close process | [03-domain/shift-operations.md](03-domain/shift-operations.md) |
| Cashier expected/accounted formula | [03-domain/cashier-and-financial.md](03-domain/cashier-and-financial.md) |
| Running tests | [06-engineering/development-setup.md](06-engineering/development-setup.md) |
| Known code gaps | [01-project/known-gaps.md](01-project/known-gaps.md) |
| Glossary / terminology | [02-product/glossary.md](02-product/glossary.md) |

---

## 3. Status labels

Every substantial Version 2 document carries a status label. The labels mean:

| Status | Meaning |
|---|---|
| **Draft** | Being written; not yet reviewed. Do not rely on accuracy. |
| **Proposed** | Complete but awaiting owner review or decision. Features or designs marked Proposed are not approved for implementation. |
| **In Review** | Under active review by the owner or a named reviewer. |
| **Approved** | Owner or responsible role has accepted the content. |
| **Implemented** | The described feature or behaviour exists in the codebase. |
| **Verified** | Implementation tested and confirmed to match the specification. |
| **Deferred** | Intentionally postponed. No implementation expected until a decision reopens it. |
| **Superseded** | Replaced by a newer document. The document header links to the replacement. |

**Do not use these labels interchangeably.** A document can describe an Implemented feature while itself still being Draft — meaning the documentation is incomplete, not the feature.

---

## 4. Document metadata

Substantial documents include a metadata block near the top. Format:

```
| Field | Value |
|---|---|
| **Title** | Human-readable title |
| **ID** | e.g. DOC-04-001 |
| **Version** | e.g. 1.0 |
| **Status** | One of the labels above |
| **Audience** | Intended readers |
| **Last Reviewed** | Date (YYYY-MM-DD) or "Not yet reviewed" |
| **Source** | Canonical source document(s) |
| **Related Decisions** | e.g. D19, Q-11 |
| **Related Documents** | Links to closely related documents |
```

Do not invent owners, approval dates, or review dates. Leave fields blank or write "Not yet assigned" if the value is not known.

---

## 5. How decisions are recorded

All architecture, product and UX decisions are recorded in the [Decision Register](01-project/governance/decision-register.md). Decisions requiring owner sign-off are summarised in [Open Decisions](01-project/governance/open-decisions.md).

The decision register is the v2 summary of decisions. Decisions are also recorded in [docs/v1/decisions.md](../v1/decisions.md) and design guide §19 ([docs/v1/fms.md](../v1/fms.md#19-open-decisions)), which `CLAUDE.md` names as the place where Proposed decisions live. When they differ, report the difference in [Known Gaps](01-project/known-gaps.md) and ask the owner; do not resolve it by choosing one.

When a decision is made:
1. Update the decision register with status, date and decision summary.
2. Update any documents affected by the decision.
3. Remove the decision from the open-decisions list.

---

## 6. How to propose documentation changes

1. Create a branch: `docs/update-short-description`
2. Make audience-oriented changes in `docs/v2/`. Edit `docs/v1/` only where `CLAUDE.md` requires it (for example a new error code in the design guide catalogue, or a name change in the catalogue), and never restructure or delete v1 files.
3. If a decision changes, update the decision register first.
4. Update the document's version number and Last Reviewed date.
5. Open a pull request. The description must state: what changed, why, and what decisions or requirements are affected.
6. Owner reviews and approves before merging.

Do not update documentation to reflect unbuilt or unconfirmed features without marking the content `Proposed`.

---

| | |
|---|---|
| **Previous** | [AFMS Documentation Index — Version 2](INDEX.md) |
| **Next** | [Documentation Standards](DOCUMENTATION-STANDARDS.md) |
| **Home** | [Documentation Home](README.md) |

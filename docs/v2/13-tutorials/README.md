# Tutorials and Articles

[Documentation Home](../README.md) › [Index](../INDEX.md) › Tutorials and Articles

| Field | Value |
|---|---|
| **Title** | Tutorials and Articles: Plan and Conventions |
| **ID** | DOC-13-001 |
| **Version** | 0.1 |
| **Status** | Draft |
| **Audience** | Documentation authors; readers outside the project |
| **Last Reviewed** | Not yet reviewed |
| **Source** | v2 documentation set |
| **Related Decisions** | — |
| **Related Documents** | [Documentation Standards](../DOCUMENTATION-STANDARDS.md) · [Product Overview](../02-product/product-overview.md) |

> **No tutorials are published yet.** This page sets out how tutorials and blog articles are organised, and lists candidate topics with the v2 pages they would draw from. Add a tutorial here only when it has been written.

---

## Table of contents

1. [How tutorials differ from the rest of the docs](#1-how-tutorials-differ-from-the-rest-of-the-docs)
2. [Rules for publishable content](#2-rules-for-publishable-content)
3. [Candidate topics](#3-candidate-topics)
4. [File layout](#4-file-layout)

---

## 1. How tutorials differ from the rest of the docs

| Kind | Purpose | Example in v2 |
|---|---|---|
| Reference | Exact facts to look up | [Error Codes](../12-reference/error-codes.md) |
| Explanation | Why the system works this way | [Shift Operations](../03-domain/shift-operations.md) |
| How-to guide | Steps for a known task | [Shift Management](../09-user-guides/shift-management.md) |
| **Tutorial or article** | A learning path or story, readable by someone outside the project | This section |

## 2. Rules for publishable content

Before an article leaves the repository:

- **No private data.** No real customer, cashier, station or company names, amounts or provider references. Use invented examples such as *Westlands* and *Amina*, as the design guide does.
- **No secrets.** No site URLs, credentials, API keys or server names.
- **Label status honestly.** Say whether a feature is built, proposed or planned. Do not present a proposed decision as decided, or code on disk as released.
- **Link to the source page** in this documentation for every rule or formula.
- **Date the article** and name the AFMS version or commit it describes.

## 3. Candidate topics

| Topic | Audience | Draws on |
|---|---|---|
| The three questions every fuel station must answer | Station owners, general readers | [Forecourt Operations](../03-domain/forecourt-operations.md) |
| How tank reconciliation works, with a worked example | Operators, analysts | [Wetstock Management](../03-domain/wetstock-management.md) |
| From a closed shift to ledger entries in ERPNext | Accountants, ERPNext users | [Cashier and Financial](../03-domain/cashier-and-financial.md) · [Shift Operations](../03-domain/shift-operations.md) |
| Extending ERPNext without core overrides | Frappe developers | [Architecture Overview](../04-architecture/architecture-overview.md) · [Coding Standards](../06-engineering/coding-standards.md) |
| Keeping business calculations pure and testable | Developers | [Repository Structure](../06-engineering/repository-structure.md) · [Testing Strategy](../07-quality-assurance/testing-strategy.md) |
| Append-only ledgers and corrections instead of edits | Developers, auditors | [Data Model](../04-architecture/data-model.md) |
| Your first shift close, step by step | New station managers | [Shift Management](../09-user-guides/shift-management.md) |

## 4. File layout

One file per article: `13-tutorials/YYYY-MM-short-title.md`, with the standard metadata block and navigation footer. Images go in `13-tutorials/images/`. List each article in the table in section 3 and in the [Documentation Index](../INDEX.md).

---

| | |
|---|---|
| **Previous** | [API Reference](../12-reference/api-reference.md) |
| **Next** | [Archive](../archive/audits/README.md) |
| **Parent** | [Documentation Index](../INDEX.md) |
| **Home** | [Documentation Home](../README.md) |

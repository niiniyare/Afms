# Documentation Standards

[Documentation Home](README.md) › [Index](INDEX.md) › Documentation Standards

**Standards for contributors to AFMS Version 2 documentation.**

---

## Table of contents

1. [Document metadata block](#1-document-metadata-block)
2. [Heading levels](#2-heading-levels)
3. [Table of contents requirements](#3-table-of-contents-requirements)
4. [Navigation blocks](#4-navigation-blocks)
5. [Cross-linking rules](#5-cross-linking-rules)
6. [Status label usage](#6-status-label-usage)
7. [File naming conventions](#7-file-naming-conventions)
8. [Terminology consistency](#8-terminology-consistency)
9. [Mermaid diagrams](#9-mermaid-diagrams)
10. [Code blocks](#10-code-blocks)
11. [Do not invent facts](#11-do-not-invent-facts)

---

## 1. Document metadata block

Place a metadata table immediately after the document title and before the table of contents. Use this format:

```markdown
| Field | Value |
|---|---|
| **Title** | Full document title |
| **ID** | DOC-NN-NNN (section number + sequential) |
| **Version** | 1.0 |
| **Status** | Draft / Proposed / Approved / Implemented / Verified / Deferred / Superseded |
| **Audience** | Developers; QA; Station Managers (comma-separated) |
| **Last Reviewed** | YYYY-MM-DD or "Not yet reviewed" |
| **Source** | docs/v1/fms.md §6 |
| **Related Decisions** | D19, Q-11 |
| **Related Documents** | [Shift Operations](../03-domain/shift-operations.md) |
```

**Rules:**
- Do not invent owners or approval dates.
- Leave fields as "Not yet assigned" or "Not yet reviewed" if unknown.
- Update Version and Last Reviewed when you edit the document.
- Related Decisions must match IDs in the [Decision Register](01-project/governance/decision-register.md).

---

## 2. Heading levels

```
# H1  — Document title only (one per document)
## H2  — Major sections
### H3 — Subsections
#### H4 — Sub-subsections (use sparingly)
```

- Never use H1 for anything other than the document title.
- Do not skip levels (H2 → H4 without H3 in between).
- Keep heading text concise and descriptive.
- Headings must be unique within a document (required for anchor links to work).

---

## 3. Table of contents requirements

**Required for:** documents longer than approximately 500 words or 4 sections.

**Not required for:** short reference tables, brief procedural notes, index pages.

Format:

```markdown
## Table of contents

1. [Section One](#1-section-one)
2. [Section Two](#2-section-two)
   - [Subsection A](#21-subsection-a)
3. [Section Three](#3-section-three)
```

GitHub-flavoured Markdown anchor rules:
- Lowercase all heading text.
- Replace spaces with hyphens.
- Remove punctuation except hyphens.
- Prefix with `#`.

Example: `## 3. Tank reconciliation formula` → `#3-tank-reconciliation-formula`

---

## 4. Navigation blocks

Every substantial document must have navigation at the top (after the title/metadata) and at the bottom.

**Top navigation:**

```markdown
[← Documentation Home](../README.md) | [Parent Section](../01-project/README.md) | [Previous: Title](prev.md) | [Next: Title](next.md)
```

**Bottom navigation:**

```markdown
---

| | |
|---|---|
| **Previous** | [Document Title](prev.md) |
| **Next** | [Document Title](next.md) |
| **Parent** | [Section Name](../README.md) |
| **Home** | [Documentation Home](../README.md) |
| **Related** | [Decision Register](../01-project/governance/decision-register.md) |
```

**Rules:**
- Use meaningful link text. Never "click here" or "here".
- Verify links after files are moved or renamed.
- If a document is the first or last in a sequence, omit the Previous/Next that does not exist.

---

## 5. Cross-linking rules

Link aggressively within v2 and sparingly to v1.

**Do:**
- Link requirements to business rules.
- Link error codes to their implementation in `errors.py` by file reference.
- Link DocType names to `05-functional-specifications/doctype-catalogue.md`.
- Link decision IDs to the decision register.
- Link user guide steps to the relevant admin or engineering doc when a user might need deeper context.

**Do not:**
- Copy authoritative content from one document to another. Link to it instead.
- Link to v1 for content that has been fully migrated to v2. Remove the v1 link once migration is complete.
- Create circular links (A → B → A) without purpose.

**v1 links:** Use `docs/v1/filename.md` with a note that the linked document is Version 1. Example:

```markdown
See [docs/v1/catalogue.md](../v1/catalogue.md) for the full field-level DocType catalogue (Version 1 source).
```

---

## 6. Status label usage

See [DOCUMENTATION-GUIDE.md](DOCUMENTATION-GUIDE.md) for the full definition of each status label.

**Common mistakes to avoid:**

| Wrong | Correct |
|---|---|
| Marking a document "Approved" because you wrote it | "Approved" requires owner review |
| Marking a spec "Implemented" because the task is ticked | "Implemented" requires the code to exist and match the spec |
| Marking a gap "Verified" before a test confirms the fix | "Verified" requires a passing test |
| Leaving status blank | Always set an explicit status |

---

## 7. File naming conventions

| Rule | Example |
|---|---|
| Lowercase, hyphens, no spaces | `shift-operations.md` |
| Descriptive names, not abbreviations | `wetstock-management.md` not `ws-mgmt.md` |
| Established AFMS abbreviations are acceptable | `grn-flow.md` (GRN is established) |
| Sequential prefix for ordered documents | `01-project/`, `02-product/` |
| Index files named `README.md` | Each section directory has `README.md` as its entry point (optional for now) |
| Do not use underscores | `error-codes.md` not `error_codes.md` |

---

## 8. Terminology consistency

Use the canonical AFMS terms defined in [02-product/glossary.md](02-product/glossary.md). Key rules:

| Use | Do not use |
|---|---|
| Station | Site, location, branch |
| Forecourt Shift | Shift record, session |
| Cashier | Salesperson (in developer or admin docs — user-facing docs may use either) |
| Fuel Tank | Tank, storage tank |
| GRN | Delivery receipt, purchase receipt (in domain docs — in engineering docs, "Purchase Receipt" is correct for the ERPNext DocType) |
| Wetstock | Liquid stock, fuel inventory |
| Nozzle | Hose, pump nozzle |
| Pump | Dispenser |
| Mode A | Manual mode, count-based mode |
| Mode B | Automated mode, transaction-based mode (Proposed — always mark Proposed) |

If a term has both a domain meaning and an ERPNext document name, distinguish clearly. Example: "the GRN (ERPNext Purchase Receipt)" on first use in a document.

---

## 9. Mermaid diagrams

Use Mermaid for diagrams where GitHub renders them. Supported types: `flowchart`, `sequenceDiagram`, `stateDiagram-v2`, `erDiagram`, `gantt`.

```
```mermaid
flowchart LR
    A[Start] --> B{Gate}
    B -- Pass --> C[End]
    B -- Fail --> D[Error]
```
```

**Rules:**
- Include a text summary before or after every diagram. Diagrams must not be the only source of information.
- Do not invent flows. Diagrams must reflect verified behaviour.
- Keep diagrams focused. One diagram per concept; link to deeper docs for complexity.
- Label every node and edge clearly.

---

## 10. Code blocks

Always specify the language for syntax highlighting:

````markdown
```python
def example():
    return True
```

```bash
bench --site fms.localhost migrate
```

```json
{ "is_standard": 0 }
```
````

**Rules:**
- Commands must be verified against the actual repository before inclusion.
- Include the working directory when it matters: `# Run from bench root` or `# Run from apps/forecourt/`.
- Distinguish dev site commands (`fms.localhost`) from test site commands (`test_fms`).
- Do not include secrets, passwords or private keys in code blocks.

---

## 11. Do not invent facts

This is the most important rule.

**Do not:**
- Write that a feature exists if you have not verified it in the codebase.
- Write that a decision was made if it is not in the decision register.
- Write that a test passes if you have not run it.
- Infer behaviour from naming conventions or guesses.

**Do:**
- Link to the source of truth (source file, decision register, test file).
- Write "see `docs/v1/fms.md` §N for details" when the detail is in a v1 source you have not verified.
- Mark content `Proposed` when it describes a feature that has been designed but not implemented.
- Write "not yet verified" when you are unsure.

A documentation system that contains fabricated facts is worse than no documentation.

---

| | |
|---|---|
| **Previous** | [Documentation Guide](DOCUMENTATION-GUIDE.md) |
| **Next** | [Project Overview](01-project/project-overview.md) |
| **Home** | [Documentation Home](README.md) |

# Deployment

[Documentation Home](../README.md) › [Index](../INDEX.md) › Architecture › Deployment

| Field | Value |
|---|---|
| **Title** | Deployment |
| **ID** | DOC-04-005 |
| **Status** | Partial |
| **Audience** | Developers, ops engineers |
| **Last Reviewed** | 2026-12-01 |
| **Source** | CLAUDE.md §3; docs/v1/ops-runbooks.md; docs/v1/dev-setup.md |
| **Related Documents** | [Architecture Overview](architecture-overview.md) · [Operations Runbooks](../11-operations/runbooks.md) · [Development Setup](../06-engineering/development-setup.md) |

---

## Table of contents

1. [Deployment model — open decision](#1-deployment-model--open-decision)
2. [Stack requirements](#2-stack-requirements)
3. [Multi-tenancy](#3-multi-tenancy)
4. [Site names](#4-site-names)
5. [Key configuration points](#5-key-configuration-points)

---

## 1. Deployment model — open decision

**Decision D1 is open.** The deployment model has not yet been decided. Three options are under consideration:

| Option | Description |
|---|---|
| **Shared site** | One Frappe site serves all companies and stations. Simple to operate; highest blast radius for failures. |
| **Separate sites with group site** | Each company (or group of companies) gets its own Frappe site; a group site aggregates reporting. More isolation; more operational complexity. |
| **Mixed** | High-volume or high-risk tenants get their own site; smaller tenants share. |

The AFMS codebase is kept compatible with all three options. No single-site assumptions are made in core code. Do not prescribe a model in customer-facing documentation until D1 is resolved.

---

## 2. Stack requirements

| Component | Minimum version | Notes |
|---|---|---|
| Frappe Framework | v16 (version-16 branch) | Required |
| ERPNext | v16 (version-16 branch) | Required |
| HRMS | v16 (version-16 branch) | Optional; needed for cashier shortage salary deductions (D2 open) |
| Python | 3.14+ | |
| Node.js | 24+ | For asset building |
| MariaDB | As required by Frappe v16 | PostgreSQL not supported by ERPNext v16 |
| Redis | As required by Frappe v16 | For cache and queues |

---

## 3. Multi-tenancy

Regardless of deployment model:

- **Company** is the tenant. Every document carries `company`. ERPNext enforces company-level access via its own permission system.
- **Station** is the sub-tenant. Station User Permissions enforce row-level isolation within a company.
- No custom tenant field exists. Company + Station is sufficient.

For a shared-site deployment, the standard Frappe User Permission on Station handles all tenant isolation. For separate-site deployments, each site's data is physically isolated.

---

## 4. Site names

| Site | Purpose |
|---|---|
| `fms.localhost` | Development |
| `test_fms` | Automated tests (must have `allow_tests = 1` in site config) |

Production site names are customer-specific and not documented here.

---

## 5. Key configuration points

| Setting location | What it controls |
|---|---|
| **Forecourt Company Settings** | Sales basis (E-cash / E-vol / M-vol / Highest), dip entry mode (chart / direct), variance tolerances, float amount, payment adapters, fiscal adapter |
| **Forecourt Settings** | System-wide defaults (float, tolerance) where not overridden per company |
| **Frappe site config** | Provider credentials (API keys), Redis URL, MariaDB socket path |
| **Frappe User Permissions** | Station-level row access per user |

Provider credentials (M-Pesa, eTIMS, bank) go in Frappe site config or encrypted Password fields in settings — never in fixtures or code.

For full installation and configuration steps, see [Operations Runbooks](../11-operations/runbooks.md) and [Setup Guide](../10-administration/setup-guide.md).

---

| | |
|---|---|
| **Previous** | [Security and Permissions](security-and-permissions.md) |
| **Next** | [ADR Index](decisions/adr-index.md) |
| **Home** | [Documentation Home](../README.md) |
| **Related** | [Operations Runbooks](../11-operations/runbooks.md) · [Development Setup](../06-engineering/development-setup.md) |

# Development Setup

[Documentation Home](../README.md) › [Index](../INDEX.md) › Engineering › Development Setup

| Field | Value |
|---|---|
| **Title** | Development Setup |
| **ID** | DOC-06-001 |
| **Status** | Implemented |
| **Audience** | Developers |
| **Last Reviewed** | 2026-12-01 |
| **Source** | docs/v1/dev-setup.md; CLAUDE.md §8 |
| **Related Documents** | [Repository Structure](repository-structure.md) · [Coding Standards](coding-standards.md) · [Operations Runbooks](../11-operations/runbooks.md) |

---

## Table of contents

1. [Component versions](#1-component-versions)
2. [Directory layout](#2-directory-layout)
3. [Sites](#3-sites)
4. [MariaDB configuration](#4-mariadb-configuration)
5. [First-time startup](#5-first-time-startup)
6. [Common commands](#6-common-commands)
7. [Upgrading](#7-upgrading)

---

## 1. Component versions

| Component | Version |
|---|---|
| Frappe Framework | v16.52.0 (version-16 branch) |
| ERPNext | v16.51.1 (version-16 branch) |
| HRMS | v16, optional |
| forecourt app | 0.0.1 |
| Python | 3.14.4 |
| Node.js | 24.19.0 |
| MariaDB | 11.8.6 |
| Redis | 8.0.5 |
| bench CLI | 5.31.0 |
| OS | Ubuntu (WSL2, Linux 6.18 microsoft-standard) |

---

## 2. Directory layout

```
/home/niini/afms/        — bench root
  apps/
    frappe/              — Frappe Framework (do not edit)
    erpnext/             — ERPNext (do not edit)
    hrms/                — HRMS optional (do not edit)
  forecourt/             — the app (this repository)
    calc/                — pure Python arithmetic
    corrections/         — shift correction code
    errors.py            — all FMS error codes
    fixtures/            — exported fixtures (custom fields, roles, workflows)
    forecourt_finance/   — Forecourt Finance module
    forecourt_integrations/ — Forecourt Integrations module
    forecourt_setup/     — Forecourt Setup module
    forecourt_shift/     — Forecourt Shift module
    hooks.py             — doc_events, fixtures, permissions
    patches/             — database migration patches
    permissions.py       — has_permission and permission_query_conditions
    posting/             — builds ERPNext documents
    setup/               — install helpers
    tests/               — integration and unit tests
    wetstock/            — Wetstock module
  sites/
    fms.localhost/       — dev site
    test_fms/            — test site
    common_site_config.json
  Makefile               — convenience targets
  Procfile               — bench process definition
```

The app repo root is `forecourt/` (directly in the bench root, not under `apps/`). This is intentional — the app is developed in-place.

---

## 3. Sites

| Site | Purpose | Key config |
|---|---|---|
| `fms.localhost` | Development | `developer_mode = 1` |
| `test_fms` | Automated tests | `allow_tests = true` |

Access the dev site at `http://fms.localhost:8000`. Default admin username: `Administrator`.

---

## 4. MariaDB configuration

This environment uses a Unix socket — TCP on 127.0.0.1 is blocked (WSL2).

```json
// sites/common_site_config.json
{
  "db_socket": "/var/run/mysqld/mysqld.sock"
}
```

Start MariaDB before running bench:

```bash
sudo service mariadb start
```

---

## 5. First-time startup

```bash
# 1. Start MariaDB (must be running before bench start in WSL)
sudo service mariadb start

# 2. Start bench (starts web server, workers, Redis, file watcher)
cd /home/niini/afms
bench start

# 3. Open dev site
# http://fms.localhost:8000  (admin / <password set during new-site>)
```

---

## 6. Common commands

Use the Makefile targets at the bench root for most operations:

```bash
make migrate          # bench --site fms.localhost migrate && clear-cache
make test             # bench --site test_fms run-tests --app forecourt
make lint             # pre-commit run --all-files
make export-fixtures  # bench --site fms.localhost export-fixtures --app forecourt
make console          # bench --site fms.localhost console
make db               # bench --site fms.localhost mariadb
```

Direct bench commands (see `CLAUDE.md §8` for the full list):

```bash
# Apply DocType/fixture changes
bench --site fms.localhost migrate
bench --site fms.localhost clear-cache

# Run specific tests
bench --site test_fms run-tests --app forecourt --doctype "Forecourt Shift"
bench --site test_fms run-tests --app forecourt --module forecourt.tests.test_shift_scenarios

# Build assets after JS/CSS changes
bench build --app forecourt

# Inspect the running site
bench --site fms.localhost execute forecourt.path.to.function
```

Logs:
- `logs/web.error.log`
- `logs/worker.error.log`
- `logs/frappe.log`
- Frappe Desk: *Error Log* DocType

---

## 7. Upgrading

```bash
bench update --pull --patch --build --reset
```

For detailed upgrade procedures and production deployment, see [Operations Runbooks](../11-operations/runbooks.md).

---

| | |
|---|---|
| **Previous** | [Workflows](../05-functional-specifications/workflows.md) |
| **Next** | [Repository Structure](repository-structure.md) |
| **Home** | [Documentation Home](../README.md) |
| **Related** | [Coding Standards](coding-standards.md) · [Operations Runbooks](../11-operations/runbooks.md) |

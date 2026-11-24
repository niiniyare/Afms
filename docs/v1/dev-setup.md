# Development Setup

Bench root: `/home/niini/afms/`  
App repo: `/home/niini/afms/apps/forecourt/`

## Component versions

| Component | Version |
|---|---|
| Frappe Framework | v16.52.0 (commit `4515014`) |
| ERPNext | v16.51.1 (commit `5af6561`) |
| forecourt | 0.0.1 |
| Python | 3.14.4 |
| Node.js | 24.19.0 |
| MariaDB | 11.8.6 |
| Redis | 8.0.5 |
| bench CLI | 5.31.0 |
| OS | Ubuntu (WSL2, Linux 6.18 microsoft-standard) |

## Sites

| Site | Purpose | Notes |
|---|---|---|
| `fms.localhost` | Development | `developer_mode = 1` |
| `test_fms` | Tests | `allow_tests = true` |

## MariaDB

Unix socket only — TCP on 127.0.0.1 is blocked in this environment.

```json
// sites/common_site_config.json
{ "db_socket": "/var/run/mysqld/mysqld.sock" }
```

## First-time setup

```bash
# 1. Start MariaDB (WSL — must be running before bench start)
sudo service mariadb start

# 2. Start bench (starts web, workers, Redis, watch)
cd /home/niini/afms
bench start

# 3. Open dev site
# http://fms.localhost:8000  (admin / <password set during new-site>)
```

## Common commands

```bash
make migrate          # bench migrate + clear-cache on fms.localhost
make test             # run-tests --app forecourt on test_fms
make lint             # pre-commit run --all-files
make export-fixtures  # export-fixtures on fms.localhost
make console          # frappe console on fms.localhost
make db               # mariadb shell on fms.localhost
```

(See `Makefile` at bench root for full target list.)

## Test run status and skipped tests

`make test` on `test_fms` (2026-11-24, after the permission and child-row fixes): 120 unit, 126 old-class, 386 other tests pass. Twelve tests skip, all on purpose:

| Skips | Test | Actual reason |
|---|---|---|
| 9 | `test_report_security_integration` | Needs Sales Ledger Entry data for stations `KE-NBO-ALPHA` and `KE-NBO-BRAVO`; `test_fms` has neither, so each test calls `skipTest`. Station-restricted report behaviour is covered instead by `test_role_permissions` (real restricted users). Seed both stations, or port the data into factories, before the pilot permission matrix. |
| 2 | `test_meters` (Q-01, Q-02) | `@unittest.skip`: owner decisions Q-01 and Q-02 (reject a rollover tick or a full-cycle rollover) are still open. |
| 1 | `test_calibration` (Q-06) | `@unittest.skip`: owner decision Q-06 (refuse a water dip deeper than the product dip) is still open. |

The 9 integration-category skips are the same nine tests as the first row; the other three run in the general category.

## Upgrading

```bash
bench update --pull --patch --build --reset
```

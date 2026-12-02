# CI/CD Guide

[Documentation Home](../README.md) › [Index](../INDEX.md) › CI/CD › CI/CD Guide

| Field | Value |
|---|---|
| **Title** | CI/CD Guide |
| **ID** | DOC-08-001 |
| **Status** | Implemented |
| **Audience** | Developers, ops engineers |
| **Last Reviewed** | 2026-12-01 |
| **Source** | .github/workflows/ci.yml; .github/workflows/linter.yml; docs/v1/ops-runbooks.md §FMS-M07–M08 |
| **Related Documents** | [Testing Strategy](../07-quality-assurance/testing-strategy.md) · [Operations Runbooks](../11-operations/runbooks.md) · [Development Setup](../06-engineering/development-setup.md) |

---

## Table of contents

1. [CI overview](#1-ci-overview)
2. [CI jobs](#2-ci-jobs)
3. [Linter](#3-linter)
4. [Required checks for merge](#4-required-checks-for-merge)
5. [Deployment pipeline](#5-deployment-pipeline)
6. [Upgrade policy](#6-upgrade-policy)

---

## 1. CI overview

AFMS uses GitHub Actions for CI. Workflows are in `.github/workflows/`.

| Workflow | File | Trigger |
|---|---|---|
| CI | `ci.yml` | Push to `main`; every pull request |
| Linter | `linter.yml` | Push to `main`; every pull request |

Concurrency: CI jobs for the same PR cancel-in-progress so only the latest commit runs.

---

## 2. CI jobs

### 2.1 Calc Unit Tests (`unit`)

- **Runs on:** `ubuntu-latest`
- **Python:** 3.14
- **No bench, no database** — fast feedback (~2 min)
- **Runs:**
  ```bash
  python -m pytest forecourt/calc/ forecourt/tests/test_calc_properties.py \
    forecourt/tests/test_calibration.py \
    forecourt/tests/test_drift.py \
    forecourt/tests/test_meters.py \
    forecourt/tests/test_reconciliation.py \
    -v --tb=short
  ```
- **Dependencies:** `pytest`, `hypothesis` (installed via pip; no bench)

### 2.2 Integration Tests (`integration`)

- **Runs on:** `ubuntu-latest`
- **Services:** MariaDB 11.8, Redis × 2 (cache port 13000, queue port 11000)
- **Python:** 3.14; Node: 24
- **Steps:**
  1. Init bench (`--frappe-branch version-16`)
  2. Install `payments`, `erpnext`, `forecourt` apps
  3. Create site `test_fms`; install apps; run `bench migrate`
  4. Run `bench --site test_fms run-tests --app forecourt --failfast`
- **Cache:** pip and yarn caches for speed
- **Env:** `CI=Yes`

### 2.3 Upgrade Migration Test (`upgrade`)

- **Runs on:** `ubuntu-latest`
- **Trigger:** Pull requests only
- **Purpose:** Verify that `bench migrate` succeeds when upgrading from `main` to the PR branch
- **Steps:**
  1. Install apps from `main` branch; create `upgrade_test` site; run `bench migrate`
  2. Replace `apps/forecourt` with PR branch code
  3. Run `bench --site upgrade_test migrate` — must succeed
- **Why:** Migration safety is cheap insurance. This job runs on every PR regardless of which files changed.

---

## 3. Linter

`linter.yml` runs pre-commit hooks:

```bash
pre-commit run --all-files
```

Hooks include:
- `black` — Python formatting
- `ruff` — Python linting
- `eslint` — JavaScript linting
- Standard pre-commit checks (trailing whitespace, end-of-file, etc.)

Run locally before pushing:
```bash
make lint
# or
pre-commit run --all-files
```

---

## 4. Required checks for merge

All three CI jobs and the linter must pass before a PR can merge to `main`:

| Check | Job | Must pass |
|---|---|---|
| Calc Unit Tests | `unit` | Always |
| Integration Tests | `integration` | Always |
| Upgrade Migration Test | `upgrade` | On pull requests |
| Linter | `linter.yml` | Always |

No merges to `main` with failing checks. No `--no-verify` bypasses.

---

## 5. Deployment pipeline

Deploy a release tag to production:

```bash
#!/bin/bash
# deploy.sh <tag>  — e.g. ./deploy.sh v0.1.1

set -e
TAG=$1
SITE="fms.example.com"
BENCH_DIR="/home/frappe/frappe-bench"

cd "$BENCH_DIR"

# 1. Backup before deploy
bench --site "$SITE" backup --with-files --compress

# 2. Fetch and checkout tag
cd apps/forecourt
git fetch origin
git checkout "$TAG"
cd "$BENCH_DIR"

# 3. Migrate
bench --site "$SITE" migrate

# 4. Build assets
bench build --app forecourt

# 5. Restart
sudo supervisorctl reload

echo "Deploy $TAG complete"
bench --site "$SITE" execute forecourt.__version__
```

**Rollback:** If the deploy fails, restore from the pre-deploy backup (taken in step 1).

For full deployment details, see [Operations Runbooks](../11-operations/runbooks.md).

---

## 6. Upgrade policy

| Cadence | Action |
|---|---|
| **Monthly minor upgrades** | First Monday of the month: apply to staging first |
| **Staging gate** | Run golden-month test (`bench --site staging.fms.example.com execute forecourt.tests.golden.run`) — must print "all checks passed" |
| **Production** | If staging passes: apply the same upgrade to production the following Monday |
| **Changelog** | Document every upgrade in `CHANGELOG.md` |

Upgrade command:
```bash
cd /home/frappe/frappe-bench
bench update --reset --branch version-16   # frappe, erpnext, hrms
bench migrate
bench build
sudo supervisorctl reload
```

Always back up before upgrading:
```bash
bench --site fms.example.com backup --with-files --compress
```

---

| | |
|---|---|
| **Previous** | [Agent Testing Guide](../07-quality-assurance/agent-testing-guide.md) |
| **Next** | [Getting Started](../09-user-guides/getting-started.md) |
| **Home** | [Documentation Home](../README.md) |
| **Related** | [Testing Strategy](../07-quality-assurance/testing-strategy.md) · [Operations Runbooks](../11-operations/runbooks.md) |

# Operations Runbooks

[Documentation Home](../README.md) › [Index](../INDEX.md) › Operations › Runbooks

| Field | Value |
|---|---|
| **Title** | Operations Runbooks |
| **ID** | DOC-11-001 |
| **Version** | 0.1 |
| **Status** | Draft |
| **Audience** | Operations engineers, administrators |
| **Last Reviewed** | Not yet reviewed |
| **Source** | docs/v1/ops-runbooks.md |
| **Related Decisions** | D1 (deployment model, open) |
| **Related Documents** | [Deployment](../04-architecture/deployment.md) · [Development Setup](../06-engineering/development-setup.md) · [CI/CD Guide](../08-ci-cd/ci-cd-guide.md) |

> **Not yet exercised.** The runbooks were written for tasks FMS-M02 to FMS-M08. None of those tasks is ticked in `TASKS.md`, and the hosting model (FMS-M01, decision D1) is still open. Treat every procedure as untested until its task is verified. Full command listings stay in [docs/v1/ops-runbooks.md](../../v1/ops-runbooks.md); this page summarises them and does not repeat them.

---

## Table of contents

1. [Runbook index](#1-runbook-index)
2. [Backup and restore](#2-backup-and-restore)
3. [Monitoring](#3-monitoring)
4. [Deploying a release](#4-deploying-a-release)
5. [Upgrades](#5-upgrades)
6. [Logs and first response](#6-logs-and-first-response)

---

## 1. Runbook index

| Runbook | Task | v1 section |
|---|---|---|
| Staging server setup | FMS-M02 | [Staging server setup](../../v1/ops-runbooks.md#staging-server-setup-fms-m02) |
| Production server setup and hardening | FMS-M03 | [Production server setup](../../v1/ops-runbooks.md#production-server-setup-fms-m03) |
| Backup and restore | FMS-M04 | [Backup and restore](../../v1/ops-runbooks.md#backup-and-restore-fms-m04) |
| Monitoring and alerts | FMS-M05 | [Monitoring and alerts](../../v1/ops-runbooks.md#monitoring-and-alerts-fms-m05) |
| Performance settings | FMS-M06 | [Performance settings](../../v1/ops-runbooks.md#performance-settings-fms-m06) |
| Deployment pipeline and rollback | FMS-M07 | [Deployment pipeline](../../v1/ops-runbooks.md#deployment-pipeline-fms-m07) |
| Upgrade policy | FMS-M08 | [Upgrade policy](../../v1/ops-runbooks.md#upgrade-policy-fms-m08) |

## 2. Backup and restore

- Daily `bench backup --with-files --compress` from cron, plus an off-site copy.
- A **restore drill** on a scratch site: restore, `migrate`, then check that shift counts and the last GL balance match production.
- A backup is only proven by a restore. Record each drill.

## 3. Monitoring

| Signal | Means |
|---|---|
| Uptime | External ping of `/api/method/ping` |
| Disk usage | Cron script alert above a threshold |
| Error Log | Notification on new Error Log rows from `forecourt` |
| FMS Health | Daily scheduled report: stations with no shift in 24 h, old draft shifts, idle nozzles, tanks out of range, aged clearing items, failed inbox messages, missing charts (design guide §15.4) |
| Integration Inbox | Notification on *Failed* status |

## 4. Deploying a release

Order: back up, fetch the release tag, `bench migrate`, `bench build --app forecourt`, restart. Migrations are forward-only: to roll back a release that changed the database, restore the pre-deploy backup.

## 5. Upgrades

Monthly Frappe/ERPNext minor upgrades: staging first, run the golden-month check, then production a week later, and record each upgrade in `CHANGELOG.md`.

> **Caution:** the v1 upgrade command uses `bench update --reset`, which discards local changes in the app folders. Back up first and make sure no uncommitted work exists on the server.

The golden-month scenario (FMS-K01) is not yet complete, so this gate cannot yet be applied.

## 6. Logs and first response

| Where | What |
|---|---|
| `logs/web.error.log`, `logs/worker.error.log`, `logs/frappe.log` | Bench logs |
| *Error Log* DocType | Unexpected exceptions. A user seeing `FMS-P399` has one here. |
| *Integration Inbox* | All external messages, with status and error |
| Document *Version* history | Every edit |

Look up any coded message in [Error Codes](../12-reference/error-codes.md).

---

| | |
|---|---|
| **Previous** | [User Management](../10-administration/user-management.md) |
| **Next** | [Error Codes](../12-reference/error-codes.md) |
| **Parent** | [Documentation Index](../INDEX.md) |
| **Home** | [Documentation Home](../README.md) |
| **Related** | [Deployment](../04-architecture/deployment.md) · [docs/v1/ops-runbooks.md](../../v1/ops-runbooks.md) |

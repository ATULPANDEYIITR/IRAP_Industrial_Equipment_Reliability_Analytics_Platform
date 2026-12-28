# IRAP engineering progress

## Current status — 28 December 2026

- Baseline `main` inspected at `d9caa58095548e918ea8de2d56115c1acc3bd5bc`.
- Development branch: `feat/irap-reliability-governance`.
- Draft pull request: [#3 — strengthen IRAP reliability governance and operations](https://github.com/ATULPANDEYIITR/IRAP_Industrial_Equipment_Reliability_Analytics_Platform/pull/3).
- Current main branch has not been modified or merged into.
- Latest verified branch comparison before this tracking update: nine commits ahead of main, zero behind; 20 files changed, 992 additions and 85 deletions.
- The separate backup branch and open Dependabot pull requests #1 and #2 were left untouched.

## Repository assessment

The repository is an existing FastAPI + SQLite industrial reliability application with a static HTML/CSS/JavaScript dashboard. It already contains asset, telemetry, maintenance, failure-event, analytics and CSV-export workflows, a Python 3.11–3.13 CI matrix, a Docker build, and Dependabot.

The assessment identified reliability-window boundary errors, no schema-version migration path, no request audit trail/correlation IDs, no database-aware readiness probe, a large route/application module, and missing enterprise identity, RBAC, tenant isolation, telemetry ingestion governance, backup/restore automation and production observability. See [docs/ASSESSMENT_AND_ROADMAP.md](docs/ASSESSMENT_AND_ROADMAP.md) for the full assessment and 34-item prioritized roadmap.

## Development commits on the feature branch

1. `88f329d` — fix: calculate reliability metrics over clipped event windows
2. `7b4be98` — feat: add versioned persistence and request audit trail
3. `ea89b4d` — feat: add database readiness probes and audit operations guidance
4. `9b418d6` — test: add coverage and dependency security gates
5. `1be38d3` — fix: support sqlite rows in reliability calculations
6. `9e4559b` — fix: isolate readiness and audit database failures
7. `51d842c` — docs: record engineering assessment and prioritized roadmap
8. `2246e0f` — feat: ingest telemetry batches transactionally with idempotency
9. `21626a1` — test: verify version one database upgrade preserves telemetry

Each commit was pushed to the feature branch using non-force ref updates. The branch currently targets PR #3 and is not merged.

## Implemented changes

- Reliability calculations now clip downtime to the observation window, include ongoing incidents started before the window, merge overlapping intervals per asset, and count MTTR for events resolved within the window.
- SQLite schema migration version 2 creates the application audit table, batch-ingestion ledger and ingestion-key index; it rejects a database schema version newer than the application supports.
- Mutation requests receive a generated `X-Request-ID`; request metadata is stored without request bodies or credentials.
- Added paginated `GET /api/v1/audit`; it is covered by the optional API-key middleware.
- Added `POST /api/v1/readings/batch` for atomic ingestion of 1–500 samples, using payload hashing and idempotency keys to prevent duplicate writes and detect changed-payload reuse.
- Added `/readyz` and `/api/v1/health/ready`; `/healthz` remains liveness-only.
- Dockerfile and Compose probes use the database-aware readiness endpoint.
- CI reports package coverage and runs `pip-audit` against production requirements.
- README and SECURITY documentation now describe the new behavior and its limitations.

## Verification evidence

- GitHub Actions run [52221731300](https://github.com/ATULPANDEYIITR/IRAP_Industrial_Equipment_Reliability_Analytics_Platform/actions/runs/52221731300) passed on commit `51d842ca96f546d8936b74b236fde8d52336db8a`; all four jobs passed (Python 3.11–3.13 and Docker build).
- All four jobs passed: Python 3.11, Python 3.12, Python 3.13 and container build.
- Python 3.12 log on that run: 30 tests passed; package coverage 92%; Ruff passed; `pip-audit` reported no known vulnerabilities in production requirements.
- The first PR run failed 3 integration tests due to SQLite row objects not supporting `.get()`; the issue was fixed and the corrected commit passed all jobs.
- A focused offline run of the reliability helper tests, including SQLite row compatibility, passed 5 tests. This is not a substitute for a full local repository run.
- A fresh local clone was unavailable because `git ls-remote` could not resolve `github.com` in the execution container.
- The batch-ingestion commit `2246e0f` and version-1-to-version-2 migration-preservation test `21626a1` were pushed after that successful run. The latest-head workflow [52222253986](https://github.com/ATULPANDEYIITR/IRAP_Industrial_Equipment_Reliability_Analytics_Platform/actions/runs/52222253986) is queued; results for that newer head are not yet claimed.
- No deployment or release tag is claimed.

## Current limitations

- PR #3 remains draft and unmerged. Review and latest-head CI are required before merge.
- The audit trail is application-level metadata, not immutable or tamper-proof, and a shared key is not an individual user identity.
- There is no user account system, RBAC, tenant isolation, PostgreSQL, backup/restore workflow, telemetry connector, CMMS/ERP integration or production hosting target.
- Reliability calculations remain fleet-level estimates and require site-specific operating calendars and validated business definitions.
- Branch-protection detail could not be read through the connected GitHub integration (403). The branch listing reported `main` as not protected and the rulesets endpoint returned no rulesets.
- The two existing Dependabot PRs (#1 and #2) remain open and were not changed.

## Next steps

1. Confirm the GitHub Actions run for the latest feature-branch head `21626a1`.
2. Review PR #3 and keep it unmerged until the final checks pass.
3. Implement the next roadmap milestone: route/service/repository separation with API compatibility tests.
4. Add backup/restore validation and operational retention guidance before any production deployment.


## Additional telemetry ingestion milestone

- Added `POST /api/v1/readings/batch` with a hard limit of 500 records per request.
- New batch ingestion is atomic, validates all asset references before insertion, and binds the whole payload to an idempotency key using a SHA-256 payload hash.
- Replays with the same key and payload return the original readings with HTTP 200; a changed payload for an existing key returns HTTP 409.
- Database schema advanced from version 1 to version 2 with a batch ledger and indexed reading ingestion key.
- Added API tests for batch creation, duplicate replay, idempotency conflict, missing-asset rollback, and empty/oversized payload rejection.
- This milestone is committed separately and needs its own latest-head CI result before merge.

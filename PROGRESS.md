# IRAP engineering progress

## Current status — 28 December 2026

- Baseline `main` inspected at `d9caa58095548e918ea8de2d56115c1acc3bd5bc`.
- Development branch: `feat/irap-reliability-governance`.
- Draft pull request: [#3 — strengthen IRAP reliability governance and operations](https://github.com/ATULPANDEYIITR/IRAP_Industrial_Equipment_Reliability_Analytics_Platform/pull/3).
- Current main branch has not been modified or merged into.
- Branch comparison before the final documentation update: five commits ahead of main, zero behind.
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

Each commit was pushed to the feature branch using non-force ref updates. The branch currently targets PR #3 and is not merged.

## Implemented changes

- Reliability calculations now clip downtime to the observation window, include ongoing incidents started before the window, merge overlapping intervals per asset, and count MTTR for events resolved within the window.
- SQLite migration version 1 creates the application audit table and rejects a database schema version newer than the application supports.
- Mutation requests receive a generated `X-Request-ID`; request metadata is stored without request bodies or credentials.
- Added paginated `GET /api/v1/audit`; it is covered by the optional API-key middleware.
- Added `/readyz` and `/api/v1/health/ready`; `/healthz` remains liveness-only.
- Dockerfile and Compose probes use the database-aware readiness endpoint.
- CI reports package coverage and runs `pip-audit` against production requirements.
- README and SECURITY documentation now describe the new behavior and its limitations.

## Verification evidence

- GitHub Actions run [52221421161](https://github.com/ATULPANDEYIITR/IRAP_Industrial_Equipment_Reliability_Analytics_Platform/actions/runs/52221421161) passed on commit `1be38d37cb71231ac180fdfd0eda683d3821d2f4`.
- All four jobs passed: Python 3.11, Python 3.12, Python 3.13 and container build.
- Python 3.11 log: 29 tests passed; package coverage 91%; Ruff passed; `pip-audit` reported no known vulnerabilities in production requirements.
- The first PR run failed 3 integration tests due to SQLite row objects not supporting `.get()`; the issue was fixed and the corrected commit passed all jobs.
- A focused offline run of the reliability helper tests, including SQLite row compatibility, passed 5 tests. This is not a substitute for a full local repository run.
- A fresh local clone was unavailable because `git ls-remote` could not resolve `github.com` in the execution container.
- The follow-up hardening commit `9e4559b` protects readiness and audit behavior when a database connection cannot be opened; it requires a new remote CI run before merge.
- No deployment or release tag is claimed.

## Current limitations

- PR #3 remains draft and unmerged. Review and latest-head CI are required before merge.
- The audit trail is application-level metadata, not immutable or tamper-proof, and a shared key is not an individual user identity.
- There is no user account system, RBAC, tenant isolation, PostgreSQL, backup/restore workflow, telemetry connector, CMMS/ERP integration or production hosting target.
- Reliability calculations remain fleet-level estimates and require site-specific operating calendars and validated business definitions.
- Branch-protection detail could not be read through the connected GitHub integration (403). The branch listing reported `main` as not protected and the rulesets endpoint returned no rulesets.
- The two existing Dependabot PRs (#1 and #2) remain open and were not changed.

## Next steps

1. Confirm the GitHub Actions run for the latest feature-branch head `9e4559b`.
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

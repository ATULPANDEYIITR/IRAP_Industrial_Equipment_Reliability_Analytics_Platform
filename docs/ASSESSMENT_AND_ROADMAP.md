# IRAP engineering assessment and prioritized roadmap

**Assessment date:** 28 December 2026  
**Repository:** [IRAP Industrial Equipment Reliability Analytics Platform](https://github.com/ATULPANDEYIITR/IRAP_Industrial_Equipment_Reliability_Analytics_Platform)  
**Reviewed baseline:** `main` at `d9caa58095548e918ea8de2d56115c1acc3bd5bc`  
**Development branch:** `feat/irap-reliability-governance`

## 1. Scope and method

The assessment used the recursive repository tree, source modules, static frontend, tests, project and security documentation, dependency configuration, Docker files, GitHub Actions workflow, branch references, recent commits, pull requests, and available workflow results. No assumption was made that uninspected integrations or deployment environments exist.

The project is an existing first-release application. The right strategy is incremental hardening and domain expansion, not a rewrite.

## 2. Baseline architecture and capabilities

| Area | Observed implementation |
|---|---|
| Runtime | Python 3.11+, FastAPI, Uvicorn, Pydantic request models |
| Persistence | SQLite, foreign-key constraints, indexes, WAL mode, synthetic non-destructive bootstrap |
| API | Versioned routes for health, overview, assets, readings, maintenance, failures, reliability, trends, and CSV export |
| Frontend | Static HTML, CSS and vanilla JavaScript served by FastAPI |
| Analytics | Fleet availability estimate, MTBF/MTTR estimate, condition bands and telemetry averages |
| Security | Optional shared API key, constant-time key comparison, security headers, explicit CORS origins, parameterized SQL, CSV formula neutralization |
| Quality | Pytest suite, Ruff, GitHub Actions Python 3.11–3.13 matrix, container build |
| Delivery | Non-root Docker image, read-only Compose container, named SQLite volume, health check, Dependabot |

The main implementation files were `irap/main.py`, `irap/database.py`, `irap/schemas.py`, `irap/analytics.py`, and the static files under `irap/static/`. Tests were under `tests/`. The root also contains an unused empty `src/__init__.py`; it is not part of the active application package.

## 3. Baseline findings

### Strengths

- The repository had real end-to-end business workflows rather than disconnected examples.
- Request models reject unknown fields and constrain user input.
- SQL statements use bound parameters; duplicate serial numbers and missing entities have explicit responses.
- Demo data is synthetic and is inserted only into an empty asset table.
- Docker runs as a non-root user with a read-only root filesystem, dropped capabilities and a persistent data volume.
- The main-branch CI run on the reviewed baseline completed successfully.

### Gaps and engineering risks

1. **Reliability-window correctness:** failure selection originally filtered only by incident start time and counted full incident duration. An incident crossing the beginning of the window could be omitted; overlapping incidents on one asset could be double-counted.
2. **Persistence evolution:** the original schema was initialized with idempotent DDL but did not have a schema-version migration mechanism.
3. **Auditability:** mutation requests had no request correlation ID or application audit record.
4. **Health semantics:** the original health route confirmed process response but did not test database readiness.
5. **Application structure:** `irap/main.py` holds application construction, middleware, routes, and database operations. Domain/service and router boundaries are not yet well separated.
6. **Identity and authorization:** the shared API key is not a user identity system. There are no user accounts, role-based access controls, site-level authorization, or tenant isolation.
7. **Telemetry maturity:** readings are submitted individually through the API. There is no governed batch ingestion, source authentication, idempotency, calibration metadata, quality-state model, or alert pipeline.
8. **Reliability assumptions:** fleet hours assume every registered asset contributes the full observation period. Site calendars, asset-specific operating time, event taxonomies and censored events are not represented.
9. **Operations:** automated backup/restore verification, retention controls, metrics/traces, alert delivery and a production hosting target are not present.
10. **Frontend and API contracts:** the dashboard is a single static frontend bundle; interactive OpenAPI documentation is intentionally disabled and no generated contract suite is present.
11. **Testing depth:** before this development branch, the repository had 19 tests and limited explicit coverage for window-boundary and overlapping-event cases.
12. **Governance:** no open-source license file was present. The security policy explicitly describes limitations; it does not establish enterprise controls that are not implemented.

## 4. Work delivered on this branch

The following work is committed to the development branch and remains separate from `main`:

- Window-aware failure calculations: clipped downtime, pre-window open incidents, per-asset overlap merging, and MTTR based on incidents resolved in the reporting window.
- Regression tests for crossing-window incidents, open incidents, overlapping incidents, invalid windows, and SQLite row records.
- SQLite `user_version` migration support, including an idempotent version-1 audit-table migration and refusal to silently open a newer schema.
- Request correlation IDs in `X-Request-ID`, mutation request metadata in an application audit table, and paginated `GET /api/v1/audit`.
- Separate liveness and database-aware readiness endpoints: `/healthz`, `/readyz`, and `/api/v1/health/ready`.
- Docker and Compose health checks now use readiness.
- CI coverage reporting and a `pip-audit` scan of production requirements.
- Audit/readiness security notes and operator-facing documentation.

The audit table records request metadata only. It does not store bodies or API keys, does not identify an individual when a shared key is used, and is not cryptographically immutable or tamper-proof.

## 5. Prioritized development roadmap

Priorities are relative to the current IRAP scope. The status column distinguishes work already committed from future proposals.

| # | Priority / domain | Development opportunity | Status |
|---:|---|---|---|
| 1 | P0 — Reliability analytics | Clip downtime to the selected window and merge overlapping asset intervals | Implemented |
| 2 | P0 — Persistence | Introduce schema-versioned SQLite migration handling | Implemented: version 1 |
| 3 | P0 — Governance | Record mutation metadata and expose a paginated audit query | Implemented: application-level only |
| 4 | P0 — Observability | Add request IDs and return them on responses | Implemented |
| 5 | P0 — Operations | Separate liveness from database readiness | Implemented |
| 6 | P0 — Quality | Cover boundary, overlap, migration, audit and readiness behavior | Implemented |
| 7 | P0 — Supply chain | Report test coverage and audit production dependencies in CI | Implemented |
| 8 | P1 — Architecture | Split route handlers, domain services and repositories into explicit modules | Planned |
| 9 | P1 — Reliability model | Support site calendars, asset operating hours and planned downtime | Planned |
| 10 | P1 — Reliability model | Add failure-code taxonomy, asset-level MTBF/MTTR and Pareto analysis | Planned |
| 11 | P1 — Maintenance | Add backlog ageing, SLA compliance, due-date risk and priority analytics | Planned |
| 12 | P1 — Maintenance | Track labor, parts, maintenance costs and lifecycle cost of ownership | Planned |
| 13 | P1 — Telemetry | Add batch ingestion with idempotency keys and bounded payload sizes | Implemented |
| 14 | P1 — Telemetry quality | Track sensor identity, calibration, units, provenance and quality flags | Planned |
| 15 | P1 — Intelligence | Add explainable per-asset anomaly detection with baseline governance | Planned |
| 16 | P1 — Intelligence | Add configurable condition/risk scoring with versioned thresholds | Planned |
| 17 | P1 — Automation | Add threshold rules, deduplicated alerts and delivery adapters | Planned |
| 18 | P1 — Identity | Add OIDC integration and role-based authorization | Planned |
| 19 | P1 — Authorization | Add site- and asset-scoped permissions and authorization tests | Planned |
| 20 | P1 — Audit | Add actor identity from a trusted identity provider and integrity-protected archival | Planned |
| 21 | P1 — Security | Add rate limiting, API-key rotation and centralized secret-provider integration | Planned |
| 22 | P1 — API | Add consistent filtering and pagination to event, maintenance and reading history APIs | Planned |
| 23 | P1 — Contracts | Publish a versioned OpenAPI contract and API compatibility tests | Planned |
| 24 | P1 — Data protection | Add database backup, restore, integrity verification and recovery drills | Planned |
| 25 | P2 — Storage | Introduce a PostgreSQL deployment profile and a tested SQLite-to-PostgreSQL migration | Planned |
| 26 | P2 — Scale | Add tenant isolation and per-tenant data boundaries where the product model requires them | Planned |
| 27 | P2 — Observability | Add structured logs, service metrics, traces and alertable SLOs | Planned |
| 28 | P2 — Performance | Add query-plan review, load tests and measured API latency budgets | Planned |
| 29 | P2 — Frontend | Split the dashboard into reusable modules and explicit API/state boundaries | Planned |
| 30 | P2 — Frontend quality | Add browser end-to-end tests and automated accessibility checks | Planned |
| 31 | P2 — DevSecOps | Add CodeQL/secret scanning, SBOM generation and pinned third-party action references | Planned |
| 32 | P2 — Integrations | Add governed CMMS/ERP integrations with retries, reconciliation and idempotency | Planned |
| 33 | P2 — OT integrations | Evaluate OPC UA/Modbus/SCADA connectors only with protocol, network and safety review | Planned |
| 34 | P2 — Governance | Add configurable retention, export controls and auditable deletion policies | Planned |

## 6. Sequencing recommendation

1. **Complete the governance foundation:** review and merge PR #3 only after its final CI run passes and the implementation is reviewed.
2. **Extract domain boundaries:** move route logic into routers and use service/repository boundaries without changing public API behavior.
3. **Improve operational control:** backup/restore, data retention, structured logs, metrics, and a documented recovery procedure.
4. **Build asset intelligence:** telemetry quality and provenance first, then explainable anomaly detection and risk scoring.
5. **Add enterprise controls:** trusted identity, RBAC, site scoping and tenant isolation before broader organizational use.
6. **Scale integrations and storage:** PostgreSQL, CMMS/ERP and OT connectors only after the data and security contracts are defined.

## 7. Validation boundaries

A corrected PR CI run has passed the Python 3.11, 3.12 and 3.13 jobs, including Ruff, the test suite, coverage reporting and production dependency auditing, plus the Docker image build. That successful run was on commit `1be38d37`; the subsequent readiness/audit connection-hardening commit requires its own CI run before merge.

A fresh local clone could not be performed in this execution environment because the container could not resolve `github.com`. No production deployment, live industrial sensor integration, enterprise identity, tamper-proof audit storage or PostgreSQL migration is claimed.


## Additional implementation after the initial roadmap publication

The feature branch subsequently added schema version 2 and `POST /api/v1/readings/batch`: transactional ingestion of 1–500 telemetry records, validation of all referenced assets before writes, deterministic payload hashing, idempotent replay (HTTP 200), and HTTP 409 for changed payloads reusing the same key. Regression tests cover successful replay, conflicting payloads, atomic rejection of missing assets, and payload size bounds. The batch table and ingestion-key index retain the idempotency ledger in SQLite.

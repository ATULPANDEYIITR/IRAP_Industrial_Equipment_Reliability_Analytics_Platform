# IRAP implementation plan

## Product objective

Deliver an operational industrial equipment reliability command center: maintain an asset register, capture condition measurements, track failures and work orders, calculate transparent fleet indicators, and expose the information through a responsive dashboard and documented API.

## Definition of done

- [x] Preserve the original state in a backup branch.
- [x] Provide SQLite persistence, constraints, indexes and non-destructive demo bootstrap.
- [x] Deliver asset registration, search, filters, details and updates.
- [x] Capture telemetry with unit mapping, validation and asset history.
- [x] Manage maintenance work orders and status changes.
- [x] Record failure history and event resolution.
- [x] Calculate availability, MTBF, MTTR, condition distribution and telemetry trends.
- [x] Build a responsive dashboard with keyboard-visible interaction, labels and feedback.
- [x] Add API-key protection, security headers, explicit CORS, parameterized SQL and spreadsheet-safe CSV.
- [x] Add unit/API tests for core and negative paths.
- [x] Add lint/test/container CI and dependency update automation.
- [x] Add Docker, environment template, security notes and operator documentation.
- [ ] Verify every remote Actions job passes on the final main commit.
- [ ] Complete a fresh clone/install/build/run verification from README instructions.
- [ ] Publish a release tag if repository tooling permits it.

## Prioritized milestones

1. **Reliability foundation:** schema, storage, safe demonstration seed and calculations.
2. **Operations API:** asset lifecycle, telemetry, maintenance, incidents, analytics and export.
3. **Command center:** responsive KPIs, trend chart, asset register, work queue, event history and forms.
4. **Delivery:** input validation, security controls, Docker, CI, dependency automation and operating instructions.
5. **Verification:** local suite, remote CI, fresh-clone verification and release.

## Calculation assumptions

- Condition bands: healthy at 80–100, watch at 60–79.9, critical below 60.
- Availability approximates (registered fleet scheduled hours minus recorded downtime) divided by scheduled fleet hours. Scheduled hours equal registered assets multiplied by the window duration.
- MTBF approximates fleet operating hours divided by failure events recorded in the window.
- MTTR is the average duration of resolved failure events in the window. Open failures contribute elapsed downtime to availability but are excluded from MTTR.
- Demo records are synthetic; real operating calendars, event codes, sensor calibration and site practices must be reconciled before operational or regulatory use.

## Out of scope

Predictive ML, PLC/SCADA connectors, CMMS/ERP integration, enterprise identity/RBAC, tenant isolation, immutable audit trails and HA database clustering require separately governed infrastructure and data decisions.

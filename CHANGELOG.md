# Changelog

All notable changes to IRAP are documented here.

## [1.0.0] - 2026-12-24

### Added
- FastAPI service for health, fleet overview, asset management, telemetry, maintenance, failure events, reliability analytics, trends and CSV export.
- SQLite persistence with relational constraints, indexes and non-destructive demo bootstrap.
- Responsive reliability dashboard with fleet KPIs, health distribution, telemetry trends, asset register, maintenance queue and incident history.
- Asset, telemetry, work-order and failure-event workflows.
- Optional API-key protection, security headers, explicit CORS configuration and spreadsheet-safe CSV export.
- Automated tests, Ruff configuration, Python 3.11–3.13 CI, container build job and Dependabot updates.
- Non-root Docker image, hardened Compose defaults, environment template, security policy and operator documentation.

### Notes
- Demonstration data is synthetic, not live sensor input.
- Reliability formulas are estimates and require validation against site definitions before operational use.

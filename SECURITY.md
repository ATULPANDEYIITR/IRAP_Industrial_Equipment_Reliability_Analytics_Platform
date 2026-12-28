# Security policy

## Supported deployment model

IRAP is intended for an organization-controlled network or a deployment behind an authenticated TLS reverse proxy. It is not an internet-facing multi-tenant service.

Configure IRAP_API_KEY before exposing the API. When set, all /api/v1/* routes except /api/v1/health require the X-API-Key header. Use a unique high-entropy value from a secret manager, rotate it through the organisation's process and never commit it to source control.

The dashboard keeps the optional key in tab-scoped sessionStorage, not persistent local storage. Use HTTPS whenever traffic leaves the local host. Restrict CORS to exact trusted origins. Do not include keys in issue reports, screenshots or logs.

## Reporting a vulnerability

Do not open a public issue for a suspected exploitable vulnerability. Contact the repository owner privately through GitHub's security reporting feature with impact and reproducible evidence. Do not include production data or credentials.

## Data handling and limitations

Demo records are synthetic. SQLite files, backups, exports and logs can contain operationally sensitive information; protect them with filesystem permissions, encryption at rest, retention controls and backups.

IRAP does not include end-user accounts, role-based permissions, tenant isolation, immutable audit-grade event storage, PLC/SCADA connections, CMMS integration or high availability. Supply these controls separately before use with sensitive production systems.

## Audit trail and readiness

IRAP records HTTP mutation metadata in an append-only application audit table: request ID, timestamp, method, path, status, configured authentication mode and outcome. Request bodies, API keys and operator identities are not stored. A shared API key is not an individual identity provider. The audit endpoint is subject to the same API-key middleware as other business routes when a key is configured. The table is not cryptographically immutable or tamper-proof; protect the database and its backups with filesystem controls, encryption, retention and independent backup monitoring. The readiness endpoint verifies that SQLite can answer a query; the liveness endpoint only confirms that the process is responding.

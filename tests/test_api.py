from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from irap.main import create_app


def test_health_and_security_headers(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]


def test_dashboard_is_served(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "Reliability" in response.text
    assert "/static/app.js" in response.text


def test_demo_bootstrap_and_overview(client: TestClient) -> None:
    response = client.get("/api/v1/overview")
    assert response.status_code == 200
    payload = response.json()
    assert payload["assets_total"] == 12
    assert 0 <= payload["availability_pct"] <= 100
    assert payload["health"]["healthy"] + payload["health"]["watch"] + payload["health"]["critical"] == 12
    assert payload["maintenance_open"] == 4
    assert payload["mtbf_hours"] is not None
    assert payload["mttr_hours"] is not None


def test_asset_search_filter_and_pagination(client: TestClient) -> None:
    response = client.get("/api/v1/assets", params={"q": "compressor", "page": 1, "page_size": 1})
    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["asset_id"] == "AST-1003"
    offline = client.get("/api/v1/assets", params={"status": "offline"}).json()
    assert offline["total"] == 1
    assert offline["items"][0]["asset_id"] == "AST-1006"


def test_asset_create_and_duplicate_conflict(client: TestClient) -> None:
    payload = {"serial_number": "PMP-NEW-001", "name": "Transfer pump 30", "category": "Pump",
               "site": "Tank farm", "criticality": "B", "status": "operational", "condition_score": 85}
    created = client.post("/api/v1/assets", json=payload)
    assert created.status_code == 201
    assert created.json()["serial_number"] == "PMP-NEW-001"
    duplicate = client.post("/api/v1/assets", json=payload)
    assert duplicate.status_code == 409


def test_asset_validation_rejects_invalid_score_and_unknown_fields(client: TestClient) -> None:
    payload = {"serial_number": "PMP-BAD-001", "name": "Transfer pump", "category": "Pump",
               "site": "Tank farm", "condition_score": 101, "unknown": "not accepted"}
    assert client.post("/api/v1/assets", json=payload).status_code == 422


def test_asset_patch_and_not_found(client: TestClient) -> None:
    updated = client.patch("/api/v1/assets/AST-1001", json={"condition_score": 91, "status": "maintenance"})
    assert updated.status_code == 200
    assert updated.json()["condition_score"] == 91
    assert updated.json()["status"] == "maintenance"
    assert client.patch("/api/v1/assets/AST-1001", json={}).status_code == 400
    assert client.get("/api/v1/assets/AST-MISSING").status_code == 404
    assert client.patch("/api/v1/assets/AST-MISSING", json={"status": "offline"}).status_code == 404


def test_reading_create_and_validation(client: TestClient) -> None:
    response = client.post("/api/v1/readings", json={"asset_id": "AST-1001", "metric": "vibration_mm_s", "value": 2.77})
    assert response.status_code == 201
    assert response.json()["unit"] == "mm/s"
    assert client.get("/api/v1/assets/AST-1001/readings").json()["total"] >= 1
    assert client.post("/api/v1/readings", json={"asset_id": "AST-404", "metric": "current_a", "value": 3}).status_code == 404
    assert client.post("/api/v1/readings", json={"asset_id": "AST-1001", "metric": "unknown", "value": 3}).status_code == 422


def test_maintenance_lifecycle(client: TestClient) -> None:
    due_at = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
    response = client.post("/api/v1/maintenance", json={"asset_id": "AST-1001", "title": "Inspect coupling", "due_at": due_at})
    assert response.status_code == 201
    work_id = response.json()["work_order_id"]
    updated = client.patch(f"/api/v1/maintenance/{work_id}", json={"status": "completed"})
    assert updated.status_code == 200
    assert updated.json()["status"] == "completed"
    assert updated.json()["completed_at"] is not None
    assert client.patch("/api/v1/maintenance/WO-MISSING", json={"status": "completed"}).status_code == 404


def test_reliability_and_trend_bounds(client: TestClient) -> None:
    assert client.get("/api/v1/analytics/reliability", params={"days": 30}).status_code == 200
    trend = client.get("/api/v1/analytics/trends", params={"days": 14}).json()
    assert trend["days"] == 14
    assert any(item["metric"] == "vibration_mm_s" for item in trend["items"])
    assert client.get("/api/v1/analytics/reliability", params={"days": 0}).status_code == 422
    assert client.get("/api/v1/analytics/trends", params={"days": 91}).status_code == 422


def test_csv_export_neutralizes_spreadsheet_formulas(client: TestClient) -> None:
    payload = {"serial_number": "SAFE-001", "name": "=HYPERLINK(\"https://example.invalid\")", "category": "Pump",
               "site": "Test site", "condition_score": 90}
    assert client.post("/api/v1/assets", json=payload).status_code == 201
    response = client.get("/api/v1/export/assets.csv")
    assert response.status_code == 200
    assert "text/csv" in response.headers["content-type"]
    assert "'=HYPERLINK" in response.text
    whitespace_payload = {"serial_number": "SAFE-002", "name": "  =1+1", "category": "Pump",
                          "site": "Test site", "condition_score": 90}
    assert client.post("/api/v1/assets", json=whitespace_payload).status_code == 201
    assert "'=1+1" in client.get("/api/v1/export/assets.csv").text


def test_api_key_protects_business_api_but_not_health(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("IRAP_API_KEY", "test-secret-key")
    app = create_app(database_path=tmp_path / "secured.db", seed_demo=True)
    with TestClient(app) as secured_client:
        assert secured_client.get("/api/v1/health").status_code == 200
        assert secured_client.get("/api/v1/overview").status_code == 401
        assert secured_client.get("/api/v1/overview", headers={"X-API-Key": "wrong"}).status_code == 401
        assert secured_client.get("/api/v1/overview", headers={"X-API-Key": "test-secret-key"}).status_code == 200
    monkeypatch.delenv("IRAP_API_KEY")


def test_empty_database_can_start_without_demo_records(tmp_path) -> None:
    app = create_app(database_path=tmp_path / "empty.db", seed_demo=False)
    with TestClient(app) as empty_client:
        payload = empty_client.get("/api/v1/overview").json()
        assert payload["assets_total"] == 0
        assert payload["health"] == {"healthy": 0, "watch": 0, "critical": 0}
        assert payload["availability_pct"] == 100


def test_work_order_creation_requires_real_asset(client: TestClient) -> None:
    due_at = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
    response = client.post("/api/v1/maintenance", json={"asset_id": "AST-NOPE", "title": "Inspect pump", "due_at": due_at})
    assert response.status_code == 404


def test_failure_event_lifecycle_and_time_validation(client: TestClient) -> None:
    started = datetime.now(timezone.utc) - timedelta(minutes=25)
    response = client.post("/api/v1/events", json={
        "asset_id": "AST-1001", "failure_mode": "Elevated casing temperature",
        "severity": "high", "started_at": started.isoformat(), "notes": "Operator report"
    })
    assert response.status_code == 201
    event_id = response.json()["event_id"]
    assert response.json()["status"] == "open"
    resolved = client.patch(f"/api/v1/events/{event_id}", json={"status": "resolved"})
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "resolved"
    assert resolved.json()["duration_minutes"] >= 24
    earlier = (started - timedelta(minutes=1)).isoformat()
    assert client.patch(f"/api/v1/events/{event_id}", json={"status": "resolved", "ended_at": earlier}).status_code == 422
    assert client.patch("/api/v1/events/EVT-MISSING", json={"status": "resolved"}).status_code == 404


def test_demo_seed_is_non_destructive(client: TestClient) -> None:
    before = client.get("/api/v1/assets").json()["total"]
    created = client.post("/api/v1/assets", json={
        "serial_number": "CUSTOM-KEEP", "name": "Custom asset", "category": "Motor",
        "site": "Test site", "condition_score": 75
    })
    assert created.status_code == 201
    assert client.get("/api/v1/assets").json()["total"] == before + 1


def test_mutating_requests_are_audited_and_correlated(client: TestClient) -> None:
    response = client.post(
        "/api/v1/assets",
        json={
            "serial_number": "AUDIT-001",
            "name": "Audit test pump",
            "category": "Pump",
            "site": "Test site",
            "condition_score": 90,
        },
    )
    assert response.status_code == 201
    request_id = response.headers["x-request-id"]
    assert len(request_id) == 32

    audit = client.get("/api/v1/audit")
    assert audit.status_code == 200
    payload = audit.json()
    assert payload["total"] >= 1
    created = next(item for item in payload["items"] if item["request_id"] == request_id)
    assert created["method"] == "POST"
    assert created["path"] == "/api/v1/assets"
    assert created["status_code"] == 201
    assert created["outcome"] == "success"
    assert created["auth_mode"] == "api_key_disabled"


def test_readiness_probe_checks_database(client: TestClient) -> None:
    live = client.get("/healthz")
    ready = client.get("/readyz")
    api_ready = client.get("/api/v1/health/ready")
    assert live.status_code == 200
    assert ready.status_code == 200
    assert ready.json() == {"status": "ready", "checks": {"database": "ok"}}
    assert api_ready.status_code == 200


def test_audit_endpoint_requires_api_key_when_enabled(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("IRAP_API_KEY", "audit-test-key")
    app = create_app(database_path=tmp_path / "audit-secured.db", seed_demo=False)
    with TestClient(app) as secured_client:
        created = secured_client.post(
            "/api/v1/assets",
            headers={"X-API-Key": "audit-test-key"},
            json={
                "serial_number": "AUDIT-SECURE-001",
                "name": "Secured audit asset",
                "category": "Pump",
                "site": "Test site",
                "condition_score": 90,
            },
        )
        assert created.status_code == 201
        assert secured_client.get("/api/v1/audit").status_code == 401
        audit = secured_client.get(
            "/api/v1/audit",
            headers={"X-API-Key": "audit-test-key"},
        )
        assert audit.status_code == 200
        assert audit.json()["total"] == 1
    monkeypatch.delenv("IRAP_API_KEY")


def test_readiness_probe_returns_503_when_database_connection_fails(tmp_path, monkeypatch) -> None:
    import sqlite3

    from irap import health

    def unavailable_database(_path):
        raise sqlite3.OperationalError("database unavailable")

    app = create_app(database_path=tmp_path / "unavailable.db", seed_demo=False)
    monkeypatch.setattr(health, "connect_database", unavailable_database)
    with TestClient(app) as unavailable_client:
        response = unavailable_client.get("/readyz")
    assert response.status_code == 503
    assert response.json()["detail"] == "Database readiness check failed."



def test_batch_telemetry_ingestion_is_atomic_and_idempotent(client: TestClient) -> None:
    payload = {
        "idempotency_key": "gateway-01:batch-0001",
        "readings": [
            {
                "asset_id": "AST-1001",
                "metric": "temperature_c",
                "value": 68.25,
                "measured_at": "2026-12-28T08:00:00+05:30",
                "source": "gateway-01",
            },
            {
                "asset_id": "AST-1001",
                "metric": "vibration_mm_s",
                "value": 2.35,
                "measured_at": "2026-12-28T08:00:05+05:30",
                "source": "gateway-01",
            },
        ],
    }
    before = client.get("/api/v1/assets/AST-1001/readings").json()["total"]

    created = client.post("/api/v1/readings/batch", json=payload)
    assert created.status_code == 201
    assert created.json()["duplicate"] is False
    assert created.json()["count"] == 2
    assert {item["unit"] for item in created.json()["items"]} == {"°C", "mm/s"}
    assert all(item["ingestion_key"] == payload["idempotency_key"] for item in created.json()["items"])

    replay = client.post("/api/v1/readings/batch", json=payload)
    assert replay.status_code == 200
    assert replay.json()["duplicate"] is True
    assert [item["reading_id"] for item in replay.json()["items"]] == [
        item["reading_id"] for item in created.json()["items"]
    ]
    after = client.get("/api/v1/assets/AST-1001/readings").json()["total"]
    assert after == before + 2


def test_batch_telemetry_rejects_reused_key_with_different_payload(client: TestClient) -> None:
    first = {
        "idempotency_key": "gateway-02:batch-0001",
        "readings": [{"asset_id": "AST-1001", "metric": "pressure_bar", "value": 7.1}],
    }
    changed = {
        "idempotency_key": first["idempotency_key"],
        "readings": [{"asset_id": "AST-1001", "metric": "pressure_bar", "value": 7.9}],
    }
    assert client.post("/api/v1/readings/batch", json=first).status_code == 201
    conflict = client.post("/api/v1/readings/batch", json=changed)
    assert conflict.status_code == 409
    assert "different payload" in conflict.json()["detail"]


def test_batch_telemetry_rejects_unknown_assets_without_partial_writes(client: TestClient) -> None:
    before = client.get("/api/v1/assets/AST-1001/readings").json()["total"]
    response = client.post(
        "/api/v1/readings/batch",
        json={
            "idempotency_key": "gateway-03:batch-0001",
            "readings": [
                {"asset_id": "AST-1001", "metric": "current_a", "value": 25.0},
                {"asset_id": "AST-DOES-NOT-EXIST", "metric": "current_a", "value": 26.0},
            ],
        },
    )
    assert response.status_code == 404
    assert response.json()["detail"]["asset_ids"] == ["AST-DOES-NOT-EXIST"]
    assert client.get("/api/v1/assets/AST-1001/readings").json()["total"] == before


def test_batch_telemetry_enforces_reading_count_bounds(client: TestClient) -> None:
    empty = client.post(
        "/api/v1/readings/batch",
        json={"idempotency_key": "gateway-04:batch-0001", "readings": []},
    )
    oversized = client.post(
        "/api/v1/readings/batch",
        json={
            "idempotency_key": "gateway-04:batch-0002",
            "readings": [
                {"asset_id": "AST-1001", "metric": "current_a", "value": 20.0}
                for _ in range(501)
            ],
        },
    )
    assert empty.status_code == 422
    assert oversized.status_code == 422

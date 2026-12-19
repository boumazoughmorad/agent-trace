"""Tests for the read-only local FastAPI server."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from agent_trace.server.app import create_app

FIXTURES = Path(__file__).parent / "fixtures" / "antigravity"


def _make_client(
    *,
    allow_unredacted: bool = False,
    unsafe_host: bool = False,
    extra_paths: list[Path] | None = None,
) -> TestClient:
    app = create_app(
        roots=[],
        extra_session_paths=extra_paths
        if extra_paths is not None
        else [FIXTURES / "aug27-style", FIXTURES / "dec-style", FIXTURES / "aug26-style"],
        allow_unredacted=allow_unredacted,
        unsafe_host=unsafe_host,
    )
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_health_and_no_cors_headers() -> None:
    client = _make_client()
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"
    assert "access-control-allow-origin" not in res.headers


def test_host_header_rebinding_blocked() -> None:
    client = _make_client()
    res = client.get("/api/v1/health", headers={"Host": "evil.example.com:8765"})
    assert res.status_code == 403

    ok_localhost = client.get("/api/v1/health", headers={"Host": "localhost:8765"})
    assert ok_localhost.status_code == 200

    unsafe_client = _make_client(unsafe_host=True)
    res_unsafe = unsafe_client.get("/api/v1/health", headers={"Host": "evil.example.com:8765"})
    assert res_unsafe.status_code == 200


def test_sessions_list_and_unknown_404() -> None:
    client = _make_client()
    res = client.get("/api/v1/sessions")
    assert res.status_code == 200
    items = res.json()["sessions"]
    assert len(items) == 3
    ids = {item["id"] for item in items}
    assert len(ids) == 3  # opaque ids

    missing = client.get("/api/v1/sessions/does-not-exist")
    assert missing.status_code == 404


def test_session_metadata_steps_pagination_search_and_detail() -> None:
    client = _make_client()
    sessions = client.get("/api/v1/sessions").json()["sessions"]
    aug27 = next(s for s in sessions if s["label"] == "aug27-style")
    sid = aug27["id"]

    meta = client.get(f"/api/v1/sessions/{sid}")
    assert meta.status_code == 200
    meta_json = meta.json()
    assert meta_json["total_steps"] == 10
    assert "steps" not in meta_json  # no full step payloads

    page = client.get(f"/api/v1/sessions/{sid}/steps?offset=0&limit=3")
    assert page.status_code == 200
    pdata = page.json()
    assert pdata["total"] == 10
    assert len(pdata["steps"]) == 3
    assert pdata["steps"][0]["preview"] is True

    # Invalid pagination bounds
    bad_limit = client.get(f"/api/v1/sessions/{sid}/steps?limit=9999")
    assert bad_limit.status_code == 422

    # Filter by kind & tool & search
    filtered = client.get(f"/api/v1/sessions/{sid}/steps?kind=assistant&tool=run_command")
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 2

    searched = client.get(f"/api/v1/sessions/{sid}/steps?q=pytest")
    assert searched.status_code == 200
    assert searched.json()["total"] >= 1

    # Full step detail
    detail = client.get(f"/api/v1/sessions/{sid}/steps/5")
    assert detail.status_code == 200
    djson = detail.json()
    assert djson["seq"] == 5
    assert djson["preview"] is False
    assert djson["tool_result"]["is_async"] is True

    missing_step = client.get(f"/api/v1/sessions/{sid}/steps/9999")
    assert missing_step.status_code == 404


def test_redaction_default_and_allow_unredacted_flag() -> None:
    strict_client = _make_client(allow_unredacted=False)
    sessions = strict_client.get("/api/v1/sessions").json()["sessions"]
    dec = next(s for s in sessions if s["label"] == "dec-style")
    sid = dec["id"]

    # Default redacts home paths
    redacted = strict_client.get(f"/api/v1/sessions/{sid}/steps/1")
    assert redacted.status_code == 200
    assert "Users\\\\demo" not in redacted.text
    assert "<HOME>" in redacted.text

    # Disallowed ?redact=false -> 403
    denied = strict_client.get(f"/api/v1/sessions/{sid}/steps/1?redact=false")
    assert denied.status_code == 403

    # Allowed ?redact=false -> 200 with raw path
    open_client = _make_client(allow_unredacted=True)
    open_sessions = open_client.get("/api/v1/sessions").json()["sessions"]
    open_sid = next(s for s in open_sessions if s["label"] == "dec-style")["id"]
    raw = open_client.get(f"/api/v1/sessions/{open_sid}/steps/1?redact=false")
    assert raw.status_code == 200
    assert "Users\\\\demo" in raw.text


def test_analysis_endpoint_preserves_schema_version() -> None:
    client = _make_client()
    sessions = client.get("/api/v1/sessions").json()["sessions"]
    dec = next(s for s in sessions if s["label"] == "dec-style")
    res = client.get(f"/api/v1/sessions/{dec['id']}/analysis")
    assert res.status_code == 200
    data = res.json()
    assert data["schemaVersion"] == 1
    assert data["tokens"]["available"] is True

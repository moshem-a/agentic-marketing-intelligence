"""Permanent Regression Tests Locking In All Gate 2 Adversarial Challenger Findings (C-1 through m-4)."""

from __future__ import annotations

import base64
import json
import os
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from backend.api.main import app
from backend.api.security import ROUTE_METRICS
from backend.services.bigquery_service import SQLSecurityError, validate_readonly_bigquery_sql


def _login(client: TestClient, role: str) -> str:
    pre = client.get("/api/auth/csrf").json()["csrf_token"]
    resp = client.post("/api/auth/login", json={"demo_role": role}, headers={"X-CSRF-Token": pre})
    assert resp.status_code == 200, resp.text
    return resp.json()["csrf_token"]


# [C-1] Passwordless demo_role & hardcoded passwords MUST fail closed in production by default
def test_c1_production_disables_demo_role_and_hardcoded_passcodes():
    env = os.environ.copy()
    env["ENVIRONMENT"] = "production"
    env["APP_SESSION_SECRET"] = "x" * 48
    env.pop("DEMO_AUTH_ENABLED", None)
    env.pop("DEMO_ADMIN_PASSCODE", None)
    code = (
        "from fastapi.testclient import TestClient\n"
        "from backend.api.main import app\n"
        "with TestClient(app, base_url='https://testserver') as c:\n"
        "    pre = c.get('/api/auth/csrf').json()['csrf_token']\n"
        "    r1 = c.post('/api/auth/login', json={'demo_role': 'admin'}, headers={'X-CSRF-Token': pre})\n"
        "    assert r1.status_code == 401, f'demo_role leaked: {r1.status_code}'\n"
        "    r2 = c.post('/api/auth/login', json={'email': 'admin@b2tech.demo', 'password': 'AdminIntel!2026#Secure'}, headers={'X-CSRF-Token': pre})\n"
        "    assert r2.status_code == 401, f'hardcoded password leaked: {r2.status_code}'\n"
        "    print('C1_OK')\n"
    )
    proc = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"STDOUT: {proc.stdout}\nSTDERR: {proc.stderr}"
    assert "C1_OK" in proc.stdout


# [C-2] & [M-5] & [m-4] SQL AST firewall blocks UDFs, AI/ML/session vars, ground_truth substring, CTE shadowing, LIMIT 0
@pytest.mark.parametrize(
    "attack_sql",
    [
        "SELECT `example-gcp-project.marketing_intelligence_ground_truth.leak`() FROM fact_campaign_daily",
        "SELECT `other-proj`.other_ds.my_func(campaign_id) FROM fact_campaign_daily",
        "SELECT other_ds.my_func(campaign_id) FROM fact_campaign_daily",
        "SELECT AI.GENERATE('hello') FROM fact_campaign_daily",
        "SELECT ML.GENERATE_TEXT(MODEL `marketing_intelligence.fact_campaign_daily`, (SELECT campaign_id FROM fact_campaign_daily))",
        "SELECT SESSION_USER(), @@project_id FROM fact_campaign_daily",
        "SELECT * FROM secret_tbl JOIN (WITH secret_tbl AS (SELECT 1 AS id) SELECT id FROM secret_tbl) AS s ON TRUE",
        "WITH x AS (SELECT 1 AS a) SELECT * FROM x",
        "SELECT campaign_id FROM fact_campaign_daily LIMIT 0",
    ],
)
def test_c2_m5_sql_ast_firewall_blocks_advanced_bypasses(attack_sql: str):
    with pytest.raises(SQLSecurityError):
        validate_readonly_bigquery_sql(
            attack_sql,
            project_id="example-gcp-project",
            allowed_datasets=frozenset({"marketing_intelligence", "marketing_intelligence_demo"}),
            default_dataset="marketing_intelligence",
        )


# [M-1] +json media types & non-JSON Content-Type cannot bypass deep-JSON DoS guard
def test_m1_plus_json_deep_nesting_and_content_type_guard():
    with TestClient(app) as client:
        deep = '{"a":' * 1200 + "1" + "}" * 1200
        r_plus = client.post(
            "/api/auth/login",
            content=deep.encode("utf-8"),
            headers={"Content-Type": "application/vnd.api+json"},
        )
        assert r_plus.status_code == 400
        assert r_plus.headers["x-frame-options"] == "DENY"

        r_plain = client.post(
            "/api/auth/login",
            content=b"plain text",
            headers={"Content-Type": "text/plain"},
        )
        assert r_plain.status_code == 415


# [M-2] Non-empty malformed Authorization headers must NEVER fall back to cookie auth
@pytest.mark.parametrize("bad_auth", ["Bearer", "Bearer\tfoo", "Basic dXNlcjpwYXNz", "Bearer not.a.jwt"])
def test_m2_authorization_header_never_falls_back_to_cookie(bad_auth: str):
    with TestClient(app) as client:
        csrf = _login(client, "analyst")
        resp = client.post(
            "/api/workflows/run/daily",
            json={"trigger_source": "probe", "force": False},
            headers={"X-CSRF-Token": csrf, "Authorization": bad_auth},
        )
        assert resp.status_code == 401


# [M-3] Pub/Sub push handler enforces strict Pydantic schema and returns 400/422 (never 500)
def test_m3_pubsub_strict_schema_validation():
    with TestClient(app) as client:
        csrf = _login(client, "admin")
        # Unknown top-level field -> 422
        r_extra = client.post(
            "/api/workflows/pubsub",
            json={"message": {"data": ""}, "typo_field": 1},
            headers={"X-CSRF-Token": csrf},
        )
        assert r_extra.status_code == 422

        # Invalid base64 -> 400
        r_b64 = client.post(
            "/api/workflows/pubsub",
            json={"message": {"data": "!!!not-base64!!!"}},
            headers={"X-CSRF-Token": csrf},
        )
        assert r_b64.status_code == 400

        # Ground-truth dataset inside decoded payload -> 400
        gt_b64 = base64.b64encode(
            json.dumps({"cadence": "daily", "dataset": "marketing_intelligence_ground_truth"}).encode()
        ).decode()
        r_gt = client.post(
            "/api/workflows/pubsub",
            json={"message": {"data": gt_b64}},
            headers={"X-CSRF-Token": csrf},
        )
        assert r_gt.status_code == 400


# [m-3] Query-string percent-encoding & early-error security headers + 404 cardinality collapse
def test_m3_minor_percent_encoding_headers_and_404_cardinality():
    with TestClient(app) as client:
        r_bad_path = client.get("/api/%ZZ")
        assert r_bad_path.status_code == 400
        assert r_bad_path.headers["x-content-type-options"] == "nosniff"
        assert r_bad_path.headers["x-frame-options"] == "DENY"

        r_bad_qs = client.get("/api/campaigns?search=%E0%A4%A")
        assert r_bad_qs.status_code == 400
        assert r_bad_qs.headers["x-frame-options"] == "DENY"

        # 85 unique random 404 probes must collapse to "/*"
        for i in range(85):
            r404 = client.get(f"/probe-random-{i}")
            assert r404.status_code == 404
        snap = ROUTE_METRICS.snapshot()
        assert snap["tracked_routes"] <= 20
        assert snap["by_route"].get("/*", 0) >= 85


# [m-4] EvaluateExperimentRequest rejects successes > total & unknown experiment_id -> 404
def test_m4_experiment_evaluation_bounds_and_404():
    with TestClient(app) as client:
        csrf = _login(client, "analyst")
        r_bad = client.post(
            "/api/experiments/EXP-0001/evaluate",
            json={
                "control_successes": 500,
                "control_total": 100,
                "treatment_successes": 50,
                "treatment_total": 100,
            },
            headers={"X-CSRF-Token": csrf},
        )
        assert r_bad.status_code == 422

        r_missing = client.post(
            "/api/experiments/EXP-DOES-NOT-EXIST/evaluate",
            json={
                "control_successes": 10,
                "control_total": 100,
                "treatment_successes": 15,
                "treatment_total": 100,
            },
            headers={"X-CSRF-Token": csrf},
        )
        assert r_missing.status_code == 404

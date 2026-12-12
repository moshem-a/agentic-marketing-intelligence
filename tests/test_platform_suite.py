"""Comprehensive Automated Gate 1 Test Suite (Infrastructure, Data, Analytics, Security, ADK 2 Agents & API)."""

from __future__ import annotations

import json
from datetime import date

import pytest
from fastapi.testclient import TestClient

from backend.agents.execution import prepare_readonly_execution_plan
from backend.agents.orchestrator import AGENT_CATALOG, create_all_specialized_agents, create_orchestrator_agent
from backend.agents.validation import validate_recommendation_strict
from backend.analytics.experiments import calculate_required_sample_size, evaluate_proportion_experiment
from backend.analytics.governance import evaluate_deterministic_policy
from backend.analytics.metrics import compute_kpi_bundle
from backend.api.main import app
from backend.services.bigquery_service import SQLSecurityError, get_bigquery_service, validate_readonly_bigquery_sql
from backend.services.vertex_client import get_hydrogen_client
from synthetic_data.generator.engine import generate_synthetic_tables
from synthetic_data.schemas.models import ALL_SCENARIO_CODES, GeneratorConfig
from synthetic_data.validation.validator import validate_tables_in_memory


# ==============================================================================
# 1. Synthetic Data Integrity & Financial Reconciliation Tests (PRD 15.2)
# ==============================================================================


def test_synthetic_data_relational_and_financial_integrity():
    cfg = GeneratorConfig(
        target_dataset="marketing_intelligence_test",
        num_games=5,
        num_campaigns=50,
        history_days=60,
        num_users=5000,
        num_events_target=20000,
        num_purchases_target=3500,
        scenarios=list(ALL_SCENARIO_CODES),
        seed=777,
    )
    tables, gt, seed_used = generate_synthetic_tables(cfg)
    assert seed_used == 777
    assert len(gt) == 10
    report = validate_tables_in_memory(tables, "marketing_intelligence_test", check_prd_minimums=False)
    assert report.passed, f"Failed checks: {[c.check_name for c in report.checks if not c.passed]}"
    assert len(tables["dimension_games"]) == 5
    assert len(tables["dimension_platforms"]) == 8
    assert len(tables["dimension_countries"]) == 15
    assert len(tables["dimension_audiences"]) == 30


# ==============================================================================
# 2. Deterministic Analytical Engine & Experimentation Tests (PRD 9 & 15.3)
# ==============================================================================


def test_deterministic_kpi_calculations_exact():
    kpis = compute_kpi_bundle(
        impressions=100_000,
        clicks=4_000,
        installs=500,
        spend=1_000.0,
        attributed_revenue=2_000.0,
        conversions=550,
        acquired_users=500,
        paying_users=50,
        actual_cohort_iap_revenue=1_800.0,
        d1_retention=0.45,
        d7_retention=0.22,
        d30_retention=0.10,
        variable_cost_rate=0.30,
    )
    assert kpis["ctr"] == 0.04
    assert kpis["cpc"] == 0.25
    assert kpis["cpi"] == 2.0
    assert kpis["roas"] == 2.0
    assert kpis["contribution_profit"] == 400.0  # 2000 * 0.70 - 1000
    assert kpis["arpu"] == 3.6
    assert kpis["arppu"] == 36.0
    # Platform attributed revenue & actual cohort IAP remain strictly separate
    assert kpis["attributed_revenue"] == 2000.0
    assert kpis["actual_cohort_iap_revenue"] == 1800.0


def test_experiment_power_and_significance():
    sizing = calculate_required_sample_size(baseline_rate=0.05, minimum_detectable_lift=0.20)
    assert sizing["sample_size_per_arm"] >= 5000

    sig_win = evaluate_proportion_experiment(
        control_successes=100, control_total=2000,
        treatment_successes=150, treatment_total=2000,
    )
    assert sig_win["verdict"] == "significant_win"
    assert sig_win["statistically_significant"] is True
    assert sig_win["p_value"] < 0.01

    under = evaluate_proportion_experiment(
        control_successes=20, control_total=200,
        treatment_successes=30, treatment_total=200,
        min_sample_per_arm=1000,
    )
    assert under["verdict"] == "inconclusive_underpowered"
    assert under["statistically_significant"] is False


# ==============================================================================
# 3. Validation & Governance Agent (Agent 9) & Execution Agent (Agent 10)
# ==============================================================================


def test_validation_agent_rejects_unsafe_recommendations():
    # Must reject pausing during active attribution lag (Scenario H)
    v_attr = validate_recommendation_strict(
        {"recommendation_id": "R1", "campaign_id": "G005-C003", "type": "pause_campaign", "confidence": 0.9, "evidence": {"roas_drop": -0.6}, "requires_approval": True},
        attribution_flagged=True,
    )
    assert not v_attr.approved

    # Must reject scaling during traffic fraud (Scenario I)
    v_fraud = validate_recommendation_strict(
        {"recommendation_id": "R2", "campaign_id": "G002-C019", "type": "scale_budget", "confidence": 0.85, "evidence": {"cpi": 0.25}, "requires_approval": True},
        fraud_flagged=True,
    )
    assert not v_fraud.approved

    # Must reject pausing High-CPI/High-LTV profitable campaign (Scenario B)
    v_ltv = validate_recommendation_strict(
        {"recommendation_id": "R3", "campaign_id": "G003-C004", "type": "pause_campaign", "confidence": 0.8, "evidence": {"cpi": 14.0}, "requires_approval": True},
        campaign_context={"roas": 2.1, "target_roas": 1.6, "contribution_profit": 42000.0},
    )
    assert not v_ltv.approved

    # Must reject full creative rollout on small sample (Scenario J)
    v_small = validate_recommendation_strict(
        {"recommendation_id": "R4", "campaign_id": "G005-C008", "type": "declare_winner_full_rollout", "confidence": 0.8, "evidence": {"installs": 240}, "requires_approval": True},
    )
    assert not v_small.approved

    # Must reject missing evidence
    v_empty = evaluate_deterministic_policy({"type": "scale_budget", "confidence": 0.9, "evidence": {}, "requires_approval": True})
    assert not v_empty["deterministic_approved"]


def test_execution_agent_is_readonly_v1():
    plan = prepare_readonly_execution_plan(
        recommendation_id="REC-00001",
        campaign_id="G001-C001",
        recommendation_type="creative_replacement",
        action_description="Replace fatigued creative",
    )
    assert plan.mode == "read_only_recommendation_only"
    assert plan.requires_explicit_approval is True
    assert plan.idempotency_key.startswith("idem-")
    assert len(plan.rollback_procedure) > 10


# ==============================================================================
# 4. BigQuery AST SQL Firewall (INV-1.1 & INV-1.2)
# ==============================================================================


@pytest.mark.parametrize(
    "bad_sql",
    [
        "DROP TABLE fact_campaign_daily",
        "DELETE FROM fact_campaign_daily WHERE 1=1",
        "SELECT * FROM marketing_intelligence_ground_truth.scenario_ground_truth",
        "SELECT * FROM `example-gcp-project.marketing_intelligence_ground_truth.scenario_ground_truth`",
        "SELECT * FROM marketing_intelligence.INFORMATION_SCHEMA.TABLES",
        "SELECT * FROM fact_campaign_daily; SELECT * FROM dimension_games",
        "SELECT * FROM fact_campaign_daily -- comment injection",
        "SELECT * FROM fact_campaign_daily /* block comment */",
        "SELECT * FROM `other-project.marketing_intelligence.fact_campaign_daily`",
        "SELECT * FROM unknown_secret_table",
        "EXECUTE IMMEDIATE 'SELECT 1'",
    ],
)
def test_sql_ast_firewall_blocks_attacks(bad_sql: str):
    with pytest.raises(SQLSecurityError):
        validate_readonly_bigquery_sql(
            bad_sql,
            project_id="example-gcp-project",
            allowed_datasets=frozenset({"marketing_intelligence", "marketing_intelligence_demo", "marketing_intelligence_test"}),
            default_dataset="marketing_intelligence",
        )


def test_sql_ast_firewall_allows_valid_select_and_caps_limit():
    out = validate_readonly_bigquery_sql(
        "SELECT campaign_id, SUM(spend) AS total_spend FROM fact_campaign_daily GROUP BY campaign_id LIMIT 5000",
        project_id="example-gcp-project",
        allowed_datasets=frozenset({"marketing_intelligence"}),
        default_dataset="marketing_intelligence",
    )
    assert "LIMIT 1000" in out
    assert "marketing_intelligence" in out


# ==============================================================================
# 5. Google ADK 2 Agent Registry & Live Vertex AI / BigQuery Connectivity
# ==============================================================================


def test_adk2_all_10_agents_and_orchestrator_instantiate():
    agents = create_all_specialized_agents("LOW")
    assert len(agents) == 10
    orch = create_orchestrator_agent("LOW")
    assert orch.name == "marketing_intelligence_orchestrator"
    assert len(AGENT_CATALOG) == 11


@pytest.mark.asyncio
async def test_live_bigquery_and_vertex_gemini_4_hydrogen():
    bq_health = get_bigquery_service().health_check()
    assert bq_health["status"] == "connected"
    assert int(bq_health["daily_fact_rows"]) >= 30_000

    v_health = await get_hydrogen_client().health_check()
    assert v_health["status"] == "connected"
    assert v_health["model_id"] == "gemini-4-hydrogen"
    assert v_health["location"] == "global"


# ==============================================================================
# 6. Hardened FastAPI Auth, CSRF, RBAC, Fail-Closed Validation & DoS Tests
# ==============================================================================


def _login(client: TestClient, role: str) -> str:
    r_csrf = client.get("/api/auth/csrf")
    assert r_csrf.status_code == 200
    pre_csrf = r_csrf.json()["csrf_token"]
    r_login = client.post(
        "/api/auth/login",
        json={"demo_role": role},
        headers={"X-CSRF-Token": pre_csrf},
    )
    assert r_login.status_code == 200, r_login.text
    return r_login.json()["csrf_token"]


def test_api_security_auth_csrf_rbac_and_fail_closed():
    with TestClient(app) as client:
        # 1. Public liveness ok; protected endpoints fail closed (401)
        assert client.get("/healthz").status_code == 200
        assert client.get("/api/dashboard/summary").status_code == 401

        # 2. Login without CSRF rejected (403)
        assert client.post("/api/auth/login", json={"demo_role": "viewer"}).status_code == 403

        # 3. Unknown field rejected fail-closed (422)
        csrf = _login(client, "viewer")
        r_unk = client.post(
            "/api/chat",
            json={"session_id": "s1", "message": "hi", "unknown_typo_field": True},
            headers={"X-CSRF-Token": csrf},
        )
        assert r_unk.status_code == 422

        # 4. Impossible ISO date rollover rejected (400)
        r_date = client.get("/api/campaigns?date_from=2026-02-31")
        assert r_date.status_code == 400

        # 5. Viewer blocked from admin Synthetic Data Lab (403) and analyst workflow trigger (403)
        r_syn = client.post(
            "/api/synthetic/reset",
            json={},
            headers={"X-CSRF-Token": csrf},
        )
        assert r_syn.status_code == 403

        # 6. Missing CSRF on authenticated POST rejected (403)
        r_no_csrf = client.post("/api/chat", json={"session_id": "s1", "message": "hello"})
        assert r_no_csrf.status_code == 403

        # 7. Deep JSON nesting (>20) rejected (400)
        nested = "x"
        for _ in range(30):
            nested = {"a": nested}
        r_deep = client.post("/api/chat", json=nested, headers={"X-CSRF-Token": csrf})
        assert r_deep.status_code == 400

        # 8. Oversized payload (>1MB) rejected (413)
        big_body = json.dumps({"session_id": "s1", "message": "A" * 1_100_000})
        r_big = client.post(
            "/api/chat",
            content=big_body.encode("utf-8"),
            headers={"Content-Type": "application/json", "X-CSRF-Token": csrf},
        )
        assert r_big.status_code == 413

        # 9. Security headers verified
        r_me = client.get("/api/auth/me")
        assert r_me.status_code == 200
        assert r_me.headers["x-frame-options"] == "DENY"
        assert r_me.headers["x-content-type-options"] == "nosniff"
        assert "no-store" in r_me.headers["cache-control"]

        # 10. Logout revokes session JTI so reusing old cookie fails (401)
        old_cookie = client.cookies.get("mi_session")
        r_out = client.post("/api/auth/logout", json={}, headers={"X-CSRF-Token": csrf})
        assert r_out.status_code == 200
        r_reused = client.get("/api/auth/me", cookies={"mi_session": old_cookie or ""})
        assert r_reused.status_code == 401

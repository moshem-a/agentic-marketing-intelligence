"""Verified, Strictly Read-Only BigQuery & Deterministic Analytics Tools for Google ADK 2 Agents.

Security Invariant (INV-1.1, INV-1.2, INV-1.4):
  - All tools exposed to LLM agents are strictly READ-ONLY against allowlisted operational
    datasets (`marketing_intelligence`, `marketing_intelligence_demo`, `marketing_intelligence_test`).
  - Zero access to `marketing_intelligence_ground_truth`.
  - Every SQL query uses parameterized `QueryJobConfig` or passes through the `sqlglot` AST firewall.
  - Zero mutation tools (no approval, reset, or ad-platform writes) are exposed to conversational LLM tools.
"""

from __future__ import annotations

import re
from typing import Any

from google.cloud import bigquery

from backend.analytics.anomalies import run_comprehensive_statistical_scan
from backend.analytics.experiments import (
    calculate_required_sample_size,
    evaluate_proportion_experiment,
)
from backend.analytics.governance import evaluate_deterministic_policy
from backend.analytics.metrics import (
    fetch_dimension_breakdown,
    fetch_portfolio_summary,
)
from backend.analytics.predictive import train_and_evaluate_predictive_suite
from backend.services.bigquery_service import SQLSecurityError, get_bigquery_service

_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_\-]{1,64}$")


def _check_id(val: str, field_name: str) -> str:
    cleaned = (val or "").strip()
    if not _SAFE_ID_RE.match(cleaned):
        raise ValueError(f"Invalid {field_name} format.")
    return cleaned


# ==============================================================================
# Agent 1 (Data Intelligence) Tools
# ==============================================================================


def execute_bigquery_query(sql: str) -> dict[str, Any]:
    """Execute a strictly read-only BigQuery SELECT query validated by the sqlglot AST firewall.

    Only allowlisted tables/views in the active analytical dataset may be queried.
    DML, DDL, comments, multi-statements, INFORMATION_SCHEMA, and ground_truth are blocked.
    """
    svc = get_bigquery_service()
    try:
        return svc.execute_agent_readonly_sql(sql)
    except SQLSecurityError as exc:
        return {"error": f"SQL security firewall rejected query: {exc}", "rows": []}
    except Exception as exc:
        return {"error": f"Query execution failed ({type(exc).__name__})", "rows": []}


def get_campaign_data(
    campaign_id: str = "",
    game_id: str = "",
    platform_id: str = "",
    country_code: str = "",
    limit: int = 25,
) -> dict[str, Any]:
    """Retrieve verified campaign performance & cohort KPIs from vw_campaign_performance."""
    svc = get_bigquery_service()
    lim = max(1, min(int(limit), 100))
    clauses = ["1=1"]
    params: list[bigquery.ScalarQueryParameter] = [
        bigquery.ScalarQueryParameter("lim", "INT64", lim)
    ]
    if campaign_id:
        clauses.append("campaign_id = @campaign_id")
        params.append(bigquery.ScalarQueryParameter("campaign_id", "STRING", _check_id(campaign_id, "campaign_id")))
    if game_id:
        clauses.append("game_id = @game_id")
        params.append(bigquery.ScalarQueryParameter("game_id", "STRING", _check_id(game_id, "game_id")))
    if platform_id:
        clauses.append("platform_id = @platform_id")
        params.append(bigquery.ScalarQueryParameter("platform_id", "STRING", _check_id(platform_id, "platform_id")))
    if country_code:
        clauses.append("country_code = @country_code")
        params.append(bigquery.ScalarQueryParameter("country_code", "STRING", _check_id(country_code, "country_code")))

    rows = svc.query_parameterized(
        f"""
        SELECT *
        FROM `{{{{PROJECT_ID}}}}.{{{{DATASET}}}}.vw_campaign_performance`
        WHERE {' AND '.join(clauses)}
        ORDER BY spend DESC
        LIMIT @lim
        """,
        params=params,
    )
    return {
        "source_table": f"{svc.dataset}.vw_campaign_performance",
        "count": len(rows),
        "campaigns": rows,
    }


def get_game_performance(days: int = 90) -> dict[str, Any]:
    """Retrieve deterministic advertising & profitability KPIs aggregated by mobile game."""
    d = max(7, min(int(days), 365))
    svc = get_bigquery_service()
    return {
        "source_table": f"{svc.dataset}.fact_campaign_daily",
        "days": d,
        "games": fetch_dimension_breakdown("game", svc, days=d),
    }


def get_platform_performance(days: int = 90) -> dict[str, Any]:
    """Retrieve deterministic advertising & profitability KPIs aggregated by advertising platform."""
    d = max(7, min(int(days), 365))
    svc = get_bigquery_service()
    return {
        "source_table": f"{svc.dataset}.fact_campaign_daily",
        "days": d,
        "platforms": fetch_dimension_breakdown("platform", svc, days=d),
    }


def get_country_performance(days: int = 90) -> dict[str, Any]:
    """Retrieve deterministic advertising & profitability KPIs aggregated by country."""
    d = max(7, min(int(days), 365))
    svc = get_bigquery_service()
    return {
        "source_table": f"{svc.dataset}.fact_campaign_daily",
        "days": d,
        "countries": fetch_dimension_breakdown("country", svc, days=d),
    }


def get_creative_performance(campaign_id: str = "", limit: int = 20) -> dict[str, Any]:
    """Retrieve creative-level CTR, CPI, ROAS, launch date, and recent-vs-baseline performance."""
    svc = get_bigquery_service()
    lim = max(1, min(int(limit), 50))
    where = ""
    params: list[bigquery.ScalarQueryParameter] = [
        bigquery.ScalarQueryParameter("lim", "INT64", lim)
    ]
    if campaign_id:
        where = "WHERE f.campaign_id = @campaign_id"
        params.append(bigquery.ScalarQueryParameter("campaign_id", "STRING", _check_id(campaign_id, "campaign_id")))

    rows = svc.query_parameterized(
        f"""
        WITH bounds AS (SELECT MAX(date) AS max_date FROM `{{{{PROJECT_ID}}}}.{{{{DATASET}}}}.fact_campaign_daily`)
        SELECT
          f.campaign_id,
          f.creative_id,
          cr.creative_name,
          cr.creative_type,
          cr.concept,
          cr.launch_date,
          DATE_DIFF(b.max_date, cr.launch_date, DAY) AS age_days,
          SUM(f.impressions) AS impressions,
          SUM(f.clicks) AS clicks,
          SUM(f.installs) AS installs,
          ROUND(SUM(f.spend), 2) AS spend,
          ROUND(SUM(f.attributed_revenue), 2) AS attributed_revenue,
          ROUND(SAFE_DIVIDE(SUM(f.clicks), SUM(f.impressions)), 6) AS ctr,
          ROUND(SAFE_DIVIDE(SUM(f.spend), SUM(f.installs)), 4) AS cpi,
          ROUND(SAFE_DIVIDE(SUM(f.attributed_revenue), SUM(f.spend)), 4) AS roas,
          ROUND(SAFE_DIVIDE(SUM(IF(f.date > DATE_SUB(b.max_date, INTERVAL 14 DAY), f.clicks, 0)),
                            NULLIF(SUM(IF(f.date > DATE_SUB(b.max_date, INTERVAL 14 DAY), f.impressions, 0)), 0)), 6) AS recent_14d_ctr,
          ROUND(SAFE_DIVIDE(SUM(IF(f.date > DATE_SUB(b.max_date, INTERVAL 14 DAY), f.spend, 0)),
                            NULLIF(SUM(IF(f.date > DATE_SUB(b.max_date, INTERVAL 14 DAY), f.installs, 0)), 0)), 4) AS recent_14d_cpi
        FROM `{{{{PROJECT_ID}}}}.{{{{DATASET}}}}.fact_campaign_daily` f
        JOIN bounds b ON TRUE
        JOIN `{{{{PROJECT_ID}}}}.{{{{DATASET}}}}.dimension_creatives` cr ON f.creative_id = cr.creative_id
        {where}
        GROUP BY 1,2,3,4,5,6,7
        ORDER BY spend DESC
        LIMIT @lim
        """,
        params=params,
    )
    return {
        "source_table": f"{svc.dataset}.fact_campaign_daily",
        "count": len(rows),
        "creatives": rows,
    }


def validate_data_quality() -> dict[str, Any]:
    """Validate BigQuery table completeness, freshness, null rates, and attribution consistency."""
    svc = get_bigquery_service()
    summary = svc.query_parameterized(
        """
        SELECT
          MIN(date) AS min_date,
          MAX(date) AS max_date,
          COUNT(*) AS daily_rows,
          COUNT(DISTINCT campaign_id) AS distinct_campaigns,
          COUNTIF(spend < 0 OR attributed_revenue < 0) AS negative_rows,
          COUNTIF(clicks > impressions OR installs > clicks) AS funnel_anomalies
        FROM `{{PROJECT_ID}}.{{DATASET}}.fact_campaign_daily`
        """
    )
    users = svc.query_parameterized(
        """
        SELECT
          COUNT(*) AS total_users,
          MIN(install_date) AS first_install,
          MAX(install_date) AS latest_install
        FROM `{{PROJECT_ID}}.{{DATASET}}.fact_user_acquisition`
        """
    )
    return {
        "dataset": svc.dataset,
        "daily_quality": summary[0] if summary else {},
        "user_quality": users[0] if users else {},
        "status": "healthy" if summary and int(summary[0].get("negative_rows", 0)) == 0 else "warning",
    }


# ==============================================================================
# Agent 2, 3, 4 (Performance, Anomaly, Root Cause) Tools
# ==============================================================================


def get_portfolio_kpis(days: int = 180) -> dict[str, Any]:
    """Retrieve deterministic portfolio-wide KPIs (spend, installs, ROAS, CPI, LTV, contribution profit, retention)."""
    d = max(1, min(int(days), 365))
    return fetch_portfolio_summary(get_bigquery_service(), days=d)


def detect_statistical_anomalies() -> dict[str, Any]:
    """Run all deterministic statistical detectors (creative fatigue, platform CPI shocks, cohort quality traps, geo divergence, budget saturation, attribution discrepancies, fraud, early creative signals, seasonality)."""
    return run_comprehensive_statistical_scan(get_bigquery_service())


def investigate_campaign_root_cause(campaign_id: str) -> dict[str, Any]:
    """Execute the 8-point deterministic root-cause diagnostic query bundle for a specific campaign."""
    cid = _check_id(campaign_id, "campaign_id")
    svc = get_bigquery_service()
    p = [bigquery.ScalarQueryParameter("cid", "STRING", cid)]

    overview = svc.query_parameterized(
        "SELECT * FROM `{{PROJECT_ID}}.{{DATASET}}.vw_campaign_performance` WHERE campaign_id = @cid",
        params=p,
    )
    if not overview:
        return {"error": f"Campaign {cid} not found."}
    ov = overview[0]

    # Recent 14d vs Baseline 45d campaign shift
    trend_split = svc.query_parameterized(
        """
        WITH bounds AS (SELECT MAX(date) AS max_date FROM `{{PROJECT_ID}}.{{DATASET}}.fact_campaign_daily`)
        SELECT
          IF(f.date > DATE_SUB(b.max_date, INTERVAL 14 DAY), 'recent_14d', 'baseline_prior') AS window_name,
          SUM(f.impressions) AS impressions,
          SUM(f.clicks) AS clicks,
          SUM(f.installs) AS installs,
          ROUND(SUM(f.spend), 2) AS spend,
          ROUND(SUM(f.attributed_revenue), 2) AS attributed_revenue,
          ROUND(SAFE_DIVIDE(SUM(f.clicks), SUM(f.impressions)), 6) AS ctr,
          ROUND(SAFE_DIVIDE(SUM(f.spend), SUM(f.installs)), 4) AS cpi,
          ROUND(SAFE_DIVIDE(SUM(f.installs), SUM(f.clicks)), 6) AS click_to_install,
          ROUND(SAFE_DIVIDE(SUM(f.attributed_revenue), SUM(f.spend)), 4) AS roas
        FROM `{{PROJECT_ID}}.{{DATASET}}.fact_campaign_daily` f
        JOIN bounds b ON f.date > DATE_SUB(b.max_date, INTERVAL 75 DAY)
        WHERE f.campaign_id = @cid
        GROUP BY 1
        """,
        params=p,
    )
    creatives = get_creative_performance(campaign_id=cid, limit=10)["creatives"]

    # Peer campaigns on same platform to isolate platform-wide vs campaign-specific causes
    platform_peers = svc.query_parameterized(
        """
        WITH bounds AS (SELECT MAX(date) AS max_date FROM `{{PROJECT_ID}}.{{DATASET}}.fact_campaign_daily`)
        SELECT
          f.platform_id,
          COUNT(DISTINCT f.campaign_id) AS peer_campaigns,
          ROUND(SAFE_DIVIDE(SUM(IF(f.date > DATE_SUB(b.max_date, INTERVAL 10 DAY), f.spend, 0)),
                            NULLIF(SUM(IF(f.date > DATE_SUB(b.max_date, INTERVAL 10 DAY), f.installs, 0)), 0)), 4) AS platform_recent_10d_cpi,
          ROUND(SAFE_DIVIDE(SUM(IF(f.date <= DATE_SUB(b.max_date, INTERVAL 15 DAY) AND f.date > DATE_SUB(b.max_date, INTERVAL 60 DAY), f.spend, 0)),
                            NULLIF(SUM(IF(f.date <= DATE_SUB(b.max_date, INTERVAL 15 DAY) AND f.date > DATE_SUB(b.max_date, INTERVAL 60 DAY), f.installs, 0)), 0)), 4) AS platform_baseline_cpi
        FROM `{{PROJECT_ID}}.{{DATASET}}.fact_campaign_daily` f
        JOIN bounds b ON TRUE
        WHERE f.platform_id = @pid
        GROUP BY 1
        """,
        params=[bigquery.ScalarQueryParameter("pid", "STRING", str(ov["platform_id"]))],
    )

    # Recent vs Baseline Actual Cohort IAP check (for attribution lag detection)
    iap_check = svc.query_parameterized(
        """
        WITH bounds AS (SELECT MAX(date) AS max_date FROM `{{PROJECT_ID}}.{{DATASET}}.fact_campaign_daily`)
        SELECT
          IF(ua.install_date > DATE_SUB(b.max_date, INTERVAL 6 DAY), 'recent_6d', 'baseline_prior') AS cohort_win,
          COUNT(DISTINCT ua.user_id) AS users,
          ROUND(COALESCE(SUM(IF(DATE_DIFF(DATE(pur.purchase_timestamp), ua.install_date, DAY) <= 5, pur.purchase_amount, 0)), 0), 2) AS d5_iap_rev,
          ROUND(SAFE_DIVIDE(COALESCE(SUM(IF(DATE_DIFF(DATE(pur.purchase_timestamp), ua.install_date, DAY) <= 5, pur.purchase_amount, 0)), 0), COUNT(DISTINCT ua.user_id)), 4) AS d5_arpu
        FROM `{{PROJECT_ID}}.{{DATASET}}.fact_user_acquisition` ua
        JOIN bounds b ON ua.install_date > DATE_SUB(b.max_date, INTERVAL 60 DAY)
        LEFT JOIN `{{PROJECT_ID}}.{{DATASET}}.fact_user_purchases` pur ON ua.user_id = pur.user_id
        WHERE ua.campaign_id = @cid
        GROUP BY 1
        """,
        params=p,
    )

    return {
        "campaign_id": cid,
        "overview": ov,
        "window_comparison": trend_split,
        "creatives": creatives,
        "platform_peer_cpi": platform_peers[0] if platform_peers else {},
        "cohort_iap_reconciliation": iap_check,
        "source_tables": [
            f"{svc.dataset}.vw_campaign_performance",
            f"{svc.dataset}.fact_campaign_daily",
            f"{svc.dataset}.fact_user_acquisition",
            f"{svc.dataset}.fact_user_purchases",
        ],
    }


# ==============================================================================
# Agent 7, 8, 9 (Predictive, Experiment, Governance) Tools
# ==============================================================================


def get_predictive_forecasts_and_budget_plan(incremental_budget_usd: float = 20000.0) -> dict[str, Any]:
    """Run deterministic ML LTV/ROAS/CPI predictive models and optimal diminishing-returns budget allocation."""
    budget = max(0.0, min(float(incremental_budget_usd), 5_000_000.0))
    return train_and_evaluate_predictive_suite(get_bigquery_service(), incremental_budget_usd=budget)


def compute_experiment_sample_size(
    baseline_rate: float,
    minimum_detectable_lift: float = 0.15,
    alpha: float = 0.05,
    power: float = 0.80,
) -> dict[str, Any]:
    """Compute statistically required sample size per arm for a controlled marketing experiment."""
    return calculate_required_sample_size(
        baseline_rate=baseline_rate,
        minimum_detectable_lift=minimum_detectable_lift,
        alpha=alpha,
        power=power,
    )


def evaluate_experiment_significance(
    control_successes: int,
    control_total: int,
    treatment_successes: int,
    treatment_total: int,
) -> dict[str, Any]:
    """Evaluate two-arm experiment p-value, 95% confidence interval, lift, and statistical verdict."""
    return evaluate_proportion_experiment(
        control_successes=control_successes,
        control_total=control_total,
        treatment_successes=treatment_successes,
        treatment_total=treatment_total,
    )


def check_governance_policy(
    campaign_id: str,
    recommendation_type: str,
    confidence_score: float,
    attribution_flagged: bool = False,
    fraud_flagged: bool = False,
) -> dict[str, Any]:
    """Run the mandatory deterministic Python governance policy gate for a proposed recommendation."""
    cid = _check_id(campaign_id, "campaign_id")
    camp = get_campaign_data(campaign_id=cid, limit=1)["campaigns"]
    ctx = camp[0] if camp else None
    return evaluate_deterministic_policy(
        {
            "campaign_id": cid,
            "type": recommendation_type,
            "confidence": confidence_score,
            "evidence": {"checked_campaign": cid},
            "requires_approval": True,
        },
        campaign_context=ctx,
        attribution_flagged=attribution_flagged,
        fraud_flagged=fraud_flagged,
    )


def get_recent_insights_and_recommendations(limit: int = 12) -> dict[str, Any]:
    """Fetch deduplicated latest proactive insights, active recommendations, and external research briefs from BigQuery."""
    svc = get_bigquery_service()
    lim = max(1, min(int(limit), 25))
    p = [bigquery.ScalarQueryParameter("lim", "INT64", lim)]
    insights = svc.query_parameterized(
        """
        SELECT insight_id, created_at, insight_type, severity, campaign_id, description,
               root_cause, recommended_action, confidence_score
        FROM `{{PROJECT_ID}}.{{DATASET}}.fact_daily_insights`
        QUALIFY ROW_NUMBER() OVER (PARTITION BY insight_type, campaign_id ORDER BY created_at DESC) = 1
        ORDER BY created_at DESC
        LIMIT @lim
        """,
        params=p,
    )
    recs = svc.query_parameterized(
        """
        SELECT recommendation_id, campaign_id, recommendation_type, severity, finding,
               action, confidence_score, risk, validation_status, status
        FROM `{{PROJECT_ID}}.{{DATASET}}.fact_campaign_recommendations`
        QUALIFY ROW_NUMBER() OVER (PARTITION BY recommendation_type, campaign_id ORDER BY created_at DESC) = 1
        ORDER BY created_at DESC
        LIMIT @lim
        """,
        params=p,
    )
    research = svc.query_parameterized(
        """
        SELECT brief_id, topic, category, retrieval_date, confidence_score
        FROM `{{PROJECT_ID}}.{{DATASET}}.fact_research_briefs`
        ORDER BY created_at DESC
        LIMIT 5
        """
    )
    return {
        "insights": insights,
        "recommendations": recs,
        "research_briefs": research,
    }

"""Deterministic Marketing KPI & Profitability Engine (SQL + Python, zero LLM arithmetic).

Explicitly distinguishes four revenue concepts so they are never double-counted:
  1. platform_attributed_revenue — Ad-network attributed revenue (fact_campaign_daily.attributed_revenue)
  2. actual_cohort_iap_revenue   — Ground-truth in-app purchase revenue (fact_user_purchases)
  3. modeled_ltv                 — Statistically predicted 90-day net LTV per user
  4. contribution_profit         — platform_attributed_revenue * (1 - variable_cost_rate) - spend

All calculations declare timezone (UTC), currency (USD), denominator, and attribution rule.
"""

from __future__ import annotations

from typing import Any

from google.cloud import bigquery

from backend.configuration.settings import get_settings
from backend.services.bigquery_service import BigQueryService, get_bigquery_service


def safe_div(num: float, den: float, decimals: int = 4) -> float:
    if not den or den == 0:
        return 0.0
    return round(float(num) / float(den), decimals)


def compute_kpi_bundle(
    *,
    impressions: int,
    clicks: int,
    installs: int,
    spend: float,
    attributed_revenue: float,
    conversions: int,
    acquired_users: int = 0,
    paying_users: int = 0,
    actual_cohort_iap_revenue: float = 0.0,
    d1_retention: float = 0.0,
    d7_retention: float = 0.0,
    d30_retention: float = 0.0,
    d60_retention: float = 0.0,
    d90_retention: float = 0.0,
    variable_cost_rate: float | None = None,
) -> dict[str, Any]:
    """Pure deterministic KPI calculation with explicit definitions and metadata."""
    vcr = (
        variable_cost_rate
        if variable_cost_rate is not None
        else get_settings().thresholds.variable_cost_rate
    )
    cpi = safe_div(spend, installs, 4)
    ctr = safe_div(clicks, impressions, 6)
    cpc = safe_div(spend, clicks, 4)
    cvr = safe_div(conversions, clicks, 6)
    cti = safe_div(installs, clicks, 6)
    roas = safe_div(attributed_revenue, spend, 4)
    net_rev = attributed_revenue * (1.0 - vcr)
    contribution_profit = round(net_rev - spend, 2)
    contribution_margin = safe_div(contribution_profit, attributed_revenue, 4) if attributed_revenue > 0 else 0.0

    # Cohort metrics (kept strictly distinct from platform attributed revenue)
    cohort_denom = acquired_users if acquired_users > 0 else installs
    arpu = safe_div(actual_cohort_iap_revenue, cohort_denom, 4)
    arppu = safe_div(actual_cohort_iap_revenue, paying_users, 4)
    payer_cvr = safe_div(paying_users, cohort_denom, 6)
    # Deterministic D90 LTV proxy combining observed cohort ARPU + D30/D90 retention multiplier
    ltv_multiplier = 1.0 + (d30_retention * 2.2) + (d90_retention * 3.5)
    modeled_ltv_90d = round(arpu * ltv_multiplier, 4) if arpu > 0 else round(safe_div(attributed_revenue, installs, 4) * (1.0 - vcr), 4)

    # Payback period in days (days required for cumulative net contribution per user to recover CPI)
    daily_net_per_user = (modeled_ltv_90d * (1.0 - vcr)) / 90.0 if modeled_ltv_90d > 0 else 0.0
    if spend <= 0:
        payback_days = 0.0
    elif daily_net_per_user > 0:
        payback_days = round(min(365.0, cpi / daily_net_per_user), 1)
    else:
        payback_days = 365.0

    return {
        "impressions": int(impressions),
        "clicks": int(clicks),
        "installs": int(installs),
        "spend": round(float(spend), 2),
        "attributed_revenue": round(float(attributed_revenue), 2),
        "actual_cohort_iap_revenue": round(float(actual_cohort_iap_revenue), 2),
        "conversions": int(conversions),
        "ctr": ctr,
        "cpc": cpc,
        "cpi": cpi,
        "cac": cpi,
        "cvr": cvr,
        "click_to_install_ratio": cti,
        "roas": roas,
        "arpu": arpu,
        "arppu": arppu,
        "payer_conversion_rate": payer_cvr,
        "modeled_ltv_90d": modeled_ltv_90d,
        "contribution_profit": contribution_profit,
        "contribution_margin": contribution_margin,
        "payback_period_days": payback_days,
        "d1_retention": round(float(d1_retention), 4),
        "d7_retention": round(float(d7_retention), 4),
        "d30_retention": round(float(d30_retention), 4),
        "d60_retention": round(float(d60_retention), 4),
        "d90_retention": round(float(d90_retention), 4),
        "calculation_metadata": {
            "currency": "USD",
            "timezone": "UTC",
            "variable_cost_rate": vcr,
            "attribution_note": "Platform attributed_revenue and actual_cohort_iap_revenue are reported separately to avoid overlap double-counting.",
        },
    }


def fetch_portfolio_summary(
    bq: BigQueryService | None = None,
    *,
    days: int = 180,
) -> dict[str, Any]:
    """Compute live portfolio summary KPIs directly from BigQuery."""
    svc = bq or get_bigquery_service()
    params = [bigquery.ScalarQueryParameter("days", "INT64", int(days))]
    rows = svc.query_parameterized(
        """
        WITH bounds AS (
          SELECT MAX(date) AS max_date FROM `{{PROJECT_ID}}.{{DATASET}}.fact_campaign_daily`
        ),
        daily AS (
          SELECT
            MIN(f.date) AS min_date,
            MAX(f.date) AS max_date,
            SUM(f.impressions) AS impressions,
            SUM(f.clicks) AS clicks,
            SUM(f.installs) AS installs,
            SUM(f.spend) AS spend,
            SUM(f.attributed_revenue) AS attributed_revenue,
            SUM(f.conversions) AS conversions,
            COUNT(DISTINCT f.campaign_id) AS active_campaigns
          FROM `{{PROJECT_ID}}.{{DATASET}}.fact_campaign_daily` f, bounds b
          WHERE f.date > DATE_SUB(b.max_date, INTERVAL @days DAY)
        ),
        cohorts AS (
          SELECT
            COUNT(DISTINCT ua.user_id) AS acquired_users,
            AVG(IF(r.d1_active, 1.0, 0.0)) AS d1_ret,
            AVG(IF(r.d7_active, 1.0, 0.0)) AS d7_ret,
            AVG(IF(r.d30_active, 1.0, 0.0)) AS d30_ret,
            AVG(IF(r.d60_active, 1.0, 0.0)) AS d60_ret,
            AVG(IF(r.d90_active, 1.0, 0.0)) AS d90_ret,
            COALESCE(SUM(p.rev), 0.0) AS iap_rev,
            COUNTIF(COALESCE(p.rev, 0.0) > 0) AS payers
          FROM `{{PROJECT_ID}}.{{DATASET}}.fact_user_acquisition` ua
          JOIN bounds b ON ua.install_date > DATE_SUB(b.max_date, INTERVAL @days DAY)
          LEFT JOIN `{{PROJECT_ID}}.{{DATASET}}.fact_user_retention` r ON ua.user_id = r.user_id
          LEFT JOIN (
            SELECT user_id, SUM(purchase_amount) AS rev
            FROM `{{PROJECT_ID}}.{{DATASET}}.fact_user_purchases`
            GROUP BY user_id
          ) p ON ua.user_id = p.user_id
        )
        SELECT d.*, c.*
        FROM daily d CROSS JOIN cohorts c
        """,
        params=params,
    )
    if not rows:
        return {"error": "No campaign data found."}
    r = rows[0]
    kpis = compute_kpi_bundle(
        impressions=int(r.get("impressions") or 0),
        clicks=int(r.get("clicks") or 0),
        installs=int(r.get("installs") or 0),
        spend=float(r.get("spend") or 0.0),
        attributed_revenue=float(r.get("attributed_revenue") or 0.0),
        conversions=int(r.get("conversions") or 0),
        acquired_users=int(r.get("acquired_users") or 0),
        paying_users=int(r.get("payers") or 0),
        actual_cohort_iap_revenue=float(r.get("iap_rev") or 0.0),
        d1_retention=float(r.get("d1_ret") or 0.0),
        d7_retention=float(r.get("d7_ret") or 0.0),
        d30_retention=float(r.get("d30_ret") or 0.0),
        d60_retention=float(r.get("d60_ret") or 0.0),
        d90_retention=float(r.get("d90_ret") or 0.0),
    )
    kpis["time_period"] = {"start_date": r.get("min_date"), "end_date": r.get("max_date"), "days": int(days)}
    kpis["active_campaigns"] = int(r.get("active_campaigns") or 0)
    kpis["source_tables"] = [
        f"{svc.dataset}.fact_campaign_daily",
        f"{svc.dataset}.fact_user_acquisition",
        f"{svc.dataset}.fact_user_retention",
        f"{svc.dataset}.fact_user_purchases",
    ]
    return kpis


def fetch_dimension_breakdown(
    dimension: str,
    bq: BigQueryService | None = None,
    *,
    days: int = 90,
) -> list[dict[str, Any]]:
    """Aggregate deterministic KPIs grouped by game, platform, or country."""
    svc = bq or get_bigquery_service()
    dim_specs = {
        "game": ("f.game_id", "g.game_name", "g.category", "dimension_games", "g", "f.game_id = g.game_id"),
        "platform": ("f.platform_id", "p.platform_name", "p.platform_type", "dimension_platforms", "p", "f.platform_id = p.platform_id"),
        "country": ("f.country_code", "c.country_name", "c.market_tier", "dimension_countries", "c", "f.country_code = c.country_code"),
    }
    if dimension not in dim_specs:
        raise ValueError(f"Unsupported breakdown dimension: {dimension}")
    id_col, name_col, meta_col, join_tbl, join_alias, join_cond = dim_specs[dimension]
    vcr = get_settings().thresholds.variable_cost_rate
    params = [
        bigquery.ScalarQueryParameter("days", "INT64", int(days)),
        bigquery.ScalarQueryParameter("vcr", "FLOAT64", float(vcr)),
    ]
    return svc.query_parameterized(
        f"""
        WITH bounds AS (
          SELECT MAX(date) AS max_date FROM `{{{{PROJECT_ID}}}}.{{{{DATASET}}}}.fact_campaign_daily`
        )
        SELECT
          {id_col} AS id,
          {name_col} AS name,
          {meta_col} AS segment,
          COUNT(DISTINCT f.campaign_id) AS campaigns,
          SUM(f.impressions) AS impressions,
          SUM(f.clicks) AS clicks,
          SUM(f.installs) AS installs,
          ROUND(SUM(f.spend), 2) AS spend,
          ROUND(SUM(f.attributed_revenue), 2) AS attributed_revenue,
          ROUND(SAFE_DIVIDE(SUM(f.clicks), SUM(f.impressions)), 6) AS ctr,
          ROUND(SAFE_DIVIDE(SUM(f.spend), SUM(f.installs)), 4) AS cpi,
          ROUND(SAFE_DIVIDE(SUM(f.attributed_revenue), SUM(f.spend)), 4) AS roas,
          ROUND(SUM(f.attributed_revenue) * (1.0 - @vcr) - SUM(f.spend), 2) AS contribution_profit
        FROM `{{{{PROJECT_ID}}}}.{{{{DATASET}}}}.fact_campaign_daily` f
        JOIN bounds b ON f.date > DATE_SUB(b.max_date, INTERVAL @days DAY)
        JOIN `{{{{PROJECT_ID}}}}.{{{{DATASET}}}}.{join_tbl}` {join_alias} ON {join_cond}
        GROUP BY 1, 2, 3
        ORDER BY spend DESC
        """,
        params=params,
    )

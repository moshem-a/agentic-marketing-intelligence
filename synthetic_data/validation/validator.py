"""Referential integrity, timeline, and financial consistency validator for synthetic datasets."""

from __future__ import annotations

import pandas as pd

from synthetic_data.schemas.models import ValidationCheck, ValidationReport


def validate_tables_in_memory(
    tables: dict[str, pd.DataFrame],
    dataset_name: str,
    check_prd_minimums: bool = True,
) -> ValidationReport:
    """Validate all relational foreign keys, user timelines, and financial reconciliation rules."""
    checks: list[ValidationCheck] = []
    counts = {name: int(len(df)) for name, df in tables.items()}

    def add(name: str, ok: bool, expected: str, actual: str, details: str = "") -> None:
        checks.append(
            ValidationCheck(
                check_name=name, passed=bool(ok), expected=expected, actual=actual, details=details
            )
        )

    # 1. Minimum record counts (when validating full default dataset)
    if check_prd_minimums:
        mins = {
            "dimension_games": 5,
            "dimension_platforms": 8,
            "dimension_countries": 15,
            "dimension_campaigns": 100,
            "dimension_ad_groups": 300,
            "dimension_creatives": 500,
            "dimension_audiences": 30,
            "fact_user_acquisition": 50_000,
            "fact_user_events": 150_000,
            "fact_user_purchases": 30_000,
        }
        for tbl, min_n in mins.items():
            actual_n = counts.get(tbl, 0)
            add(f"min_count_{tbl}", actual_n >= min_n, f">= {min_n}", str(actual_n))

    # 2. Foreign key integrity across all dimensions and facts
    games_ids = set(tables["dimension_games"]["game_id"])
    plat_ids = set(tables["dimension_platforms"]["platform_id"])
    country_ids = set(tables["dimension_countries"]["country_code"])
    aud_ids = set(tables["dimension_audiences"]["audience_id"])
    camp_ids = set(tables["dimension_campaigns"]["campaign_id"])
    creative_ids = set(tables["dimension_creatives"]["creative_id"])
    user_ids = set(tables["fact_user_acquisition"]["user_id"])

    df_c = tables["dimension_campaigns"]
    add("fk_campaigns_games", set(df_c["game_id"]).issubset(games_ids), "0 orphans", str(len(set(df_c["game_id"]) - games_ids)))
    add("fk_campaigns_platforms", set(df_c["platform_id"]).issubset(plat_ids), "0 orphans", str(len(set(df_c["platform_id"]) - plat_ids)))
    add("fk_campaigns_countries", set(df_c["country_code"]).issubset(country_ids), "0 orphans", str(len(set(df_c["country_code"]) - country_ids)))

    df_ag = tables["dimension_ad_groups"]
    add("fk_ad_groups_campaigns", set(df_ag["campaign_id"]).issubset(camp_ids), "0 orphans", str(len(set(df_ag["campaign_id"]) - camp_ids)))
    add("fk_ad_groups_audiences", set(df_ag["audience_id"]).issubset(aud_ids), "0 orphans", str(len(set(df_ag["audience_id"]) - aud_ids)))

    df_cr = tables["dimension_creatives"]
    add("fk_creatives_campaigns", set(df_cr["campaign_id"]).issubset(camp_ids), "0 orphans", str(len(set(df_cr["campaign_id"]) - camp_ids)))

    df_daily = tables["fact_campaign_daily"]
    add("fk_daily_campaigns", set(df_daily["campaign_id"]).issubset(camp_ids), "0 orphans", str(len(set(df_daily["campaign_id"]) - camp_ids)))
    add("fk_daily_creatives", set(df_daily["creative_id"]).issubset(creative_ids), "0 orphans", str(len(set(df_daily["creative_id"]) - creative_ids)))

    df_ua = tables["fact_user_acquisition"]
    add("fk_users_campaigns", set(df_ua["campaign_id"]).issubset(camp_ids), "0 orphans", str(len(set(df_ua["campaign_id"]) - camp_ids)))
    add("fk_users_creatives", set(df_ua["creative_id"]).issubset(creative_ids), "0 orphans", str(len(set(df_ua["creative_id"]) - creative_ids)))

    df_ret = tables["fact_user_retention"]
    add("fk_retention_users_1to1", set(df_ret["user_id"]) == user_ids, "Exact 1:1 match", f"users={len(user_ids)}, retention={len(df_ret)}")

    df_ev = tables["fact_user_events"]
    add("fk_events_users", set(df_ev["user_id"]).issubset(user_ids), "0 orphans", str(len(set(df_ev["user_id"]) - user_ids)))

    df_pur = tables["fact_user_purchases"]
    add("fk_purchases_users", set(df_pur["user_id"]).issubset(user_ids), "0 orphans", str(len(set(df_pur["user_id"]) - user_ids)))

    # 3. Timeline consistency: event_timestamp >= install_date & purchase_timestamp >= install_date
    ua_dates = df_ua.set_index("user_id")["install_date"]
    ev_inst = df_ev["user_id"].map(ua_dates)
    ev_dates = pd.to_datetime(df_ev["event_timestamp"]).dt.date
    ev_violations = int((ev_dates < ev_inst).sum())
    add("timeline_events_after_install", ev_violations == 0, "0 violations", str(ev_violations))

    pur_inst = df_pur["user_id"].map(ua_dates)
    pur_dates = pd.to_datetime(df_pur["purchase_timestamp"]).dt.date
    pur_violations = int((pur_dates < pur_inst).sum())
    add("timeline_purchases_after_install", pur_violations == 0, "0 violations", str(pur_violations))

    # 4. Financial & funnel invariants
    funnel_bad = int(((df_daily["clicks"] > df_daily["impressions"]) | (df_daily["installs"] > df_daily["clicks"])).sum())
    add("funnel_impressions_gte_clicks_gte_installs", funnel_bad == 0, "0 violations", str(funnel_bad))

    neg_fin = int(((df_daily["spend"] < 0) | (df_daily["attributed_revenue"] < 0)).sum())
    add("non_negative_spend_and_revenue", neg_fin == 0, "0 negative rows", str(neg_fin))

    org_spend = float(df_daily.loc[df_daily["platform_id"] == "P08", "spend"].sum())
    add("organic_spend_is_zero", org_spend == 0.0, "0.0", f"{org_spend:.2f}")

    # 5. Historical coverage (days)
    unique_days = int(df_daily["date"].nunique())
    add("history_days_populated", unique_days >= 30, ">= 30 days", f"{unique_days} days")

    # 6. Null checks on required keys
    null_spend = int(df_daily["spend"].isna().sum())
    null_pur = int(df_pur["purchase_amount"].isna().sum())
    add("no_null_financial_values", (null_spend + null_pur) == 0, "0 nulls", str(null_spend + null_pur))

    passed_n = sum(1 for c in checks if c.passed)
    failed_n = len(checks) - passed_n
    return ValidationReport(
        dataset=dataset_name,
        passed=failed_n == 0,
        total_checks=len(checks),
        passed_checks=passed_n,
        failed_checks=failed_n,
        table_counts=counts,
        checks=checks,
    )

-- Verified Analytical Views (Single Source of Truth)
-- All revenue streams are kept explicitly separated to prevent double-counting:
--   1. platform_attributed_revenue (fact_campaign_daily.attributed_revenue)
--   2. actual_cohort_iap_revenue   (fact_user_purchases joined to fact_user_acquisition)
--   3. contribution_profit         (platform_attributed_revenue * (1 - 0.30 store fee) - spend)
-- Timezone: UTC | Currency: USD

CREATE OR REPLACE VIEW `{{PROJECT_ID}}.{{DATASET}}.vw_campaign_performance` AS
WITH daily_agg AS (
  SELECT
    campaign_id,
    MIN(date) AS first_date,
    MAX(date) AS last_date,
    COUNT(DISTINCT date) AS active_days,
    SUM(impressions) AS impressions,
    SUM(clicks) AS clicks,
    SUM(installs) AS installs,
    SUM(spend) AS spend,
    SUM(attributed_revenue) AS attributed_revenue,
    SUM(conversions) AS conversions,
    SUM(video_views) AS video_views,
    SUM(purchases) AS platform_purchases
  FROM `{{PROJECT_ID}}.{{DATASET}}.fact_campaign_daily`
  GROUP BY campaign_id
),
cohort_agg AS (
  SELECT
    ua.campaign_id,
    COUNT(DISTINCT ua.user_id) AS acquired_users,
    AVG(IF(r.d1_active, 1.0, 0.0)) AS d1_retention,
    AVG(IF(r.d7_active, 1.0, 0.0)) AS d7_retention,
    AVG(IF(r.d30_active, 1.0, 0.0)) AS d30_retention,
    AVG(IF(r.d60_active, 1.0, 0.0)) AS d60_retention,
    AVG(IF(r.d90_active, 1.0, 0.0)) AS d90_retention,
    COALESCE(SUM(p.total_user_iap), 0.0) AS actual_cohort_iap_revenue,
    COUNTIF(COALESCE(p.total_user_iap, 0.0) > 0) AS paying_users
  FROM `{{PROJECT_ID}}.{{DATASET}}.fact_user_acquisition` ua
  LEFT JOIN `{{PROJECT_ID}}.{{DATASET}}.fact_user_retention` r
    ON ua.user_id = r.user_id
  LEFT JOIN (
    SELECT user_id, SUM(purchase_amount) AS total_user_iap
    FROM `{{PROJECT_ID}}.{{DATASET}}.fact_user_purchases`
    GROUP BY user_id
  ) p
    ON ua.user_id = p.user_id
  GROUP BY ua.campaign_id
)
SELECT
  c.campaign_id,
  c.campaign_name,
  c.game_id,
  g.game_name,
  g.category AS game_category,
  c.platform_id,
  pl.platform_name,
  pl.platform_type,
  c.country_code,
  co.country_name,
  co.region,
  co.market_tier,
  c.status,
  c.daily_budget,
  c.bidding_strategy,
  c.target_roas,
  d.first_date,
  d.last_date,
  d.active_days,
  COALESCE(d.impressions, 0) AS impressions,
  COALESCE(d.clicks, 0) AS clicks,
  COALESCE(d.installs, 0) AS installs,
  ROUND(COALESCE(d.spend, 0.0), 2) AS spend,
  ROUND(COALESCE(d.attributed_revenue, 0.0), 2) AS attributed_revenue,
  COALESCE(d.conversions, 0) AS conversions,
  COALESCE(d.platform_purchases, 0) AS platform_purchases,
  ROUND(SAFE_DIVIDE(d.clicks, d.impressions), 6) AS ctr,
  ROUND(SAFE_DIVIDE(d.spend, d.clicks), 4) AS cpc,
  ROUND(SAFE_DIVIDE(d.spend, d.installs), 4) AS cpi,
  ROUND(SAFE_DIVIDE(d.conversions, d.clicks), 6) AS cvr,
  ROUND(SAFE_DIVIDE(d.installs, d.clicks), 6) AS click_to_install_ratio,
  ROUND(SAFE_DIVIDE(d.attributed_revenue, d.spend), 4) AS roas,
  ROUND(COALESCE(d.attributed_revenue, 0.0) * 0.70 - COALESCE(d.spend, 0.0), 2) AS contribution_profit,
  COALESCE(ch.acquired_users, 0) AS acquired_users,
  COALESCE(ch.paying_users, 0) AS paying_users,
  ROUND(COALESCE(ch.actual_cohort_iap_revenue, 0.0), 2) AS actual_cohort_iap_revenue,
  ROUND(SAFE_DIVIDE(ch.actual_cohort_iap_revenue, ch.acquired_users), 4) AS cohort_arpu,
  ROUND(SAFE_DIVIDE(ch.actual_cohort_iap_revenue, ch.paying_users), 4) AS cohort_arppu,
  ROUND(SAFE_DIVIDE(ch.paying_users, ch.acquired_users), 6) AS payer_conversion_rate,
  ROUND(COALESCE(ch.d1_retention, 0.0), 4) AS d1_retention,
  ROUND(COALESCE(ch.d7_retention, 0.0), 4) AS d7_retention,
  ROUND(COALESCE(ch.d30_retention, 0.0), 4) AS d30_retention,
  ROUND(COALESCE(ch.d60_retention, 0.0), 4) AS d60_retention,
  ROUND(COALESCE(ch.d90_retention, 0.0), 4) AS d90_retention
FROM `{{PROJECT_ID}}.{{DATASET}}.dimension_campaigns` c
JOIN `{{PROJECT_ID}}.{{DATASET}}.dimension_games` g ON c.game_id = g.game_id
JOIN `{{PROJECT_ID}}.{{DATASET}}.dimension_platforms` pl ON c.platform_id = pl.platform_id
JOIN `{{PROJECT_ID}}.{{DATASET}}.dimension_countries` co ON c.country_code = co.country_code
LEFT JOIN daily_agg d ON c.campaign_id = d.campaign_id
LEFT JOIN cohort_agg ch ON c.campaign_id = ch.campaign_id;

CREATE OR REPLACE VIEW `{{PROJECT_ID}}.{{DATASET}}.vw_daily_portfolio_trends` AS
SELECT
  date,
  SUM(impressions) AS impressions,
  SUM(clicks) AS clicks,
  SUM(installs) AS installs,
  ROUND(SUM(spend), 2) AS spend,
  ROUND(SUM(attributed_revenue), 2) AS attributed_revenue,
  SUM(purchases) AS purchases,
  ROUND(SAFE_DIVIDE(SUM(clicks), SUM(impressions)), 6) AS ctr,
  ROUND(SAFE_DIVIDE(SUM(spend), SUM(installs)), 4) AS cpi,
  ROUND(SAFE_DIVIDE(SUM(attributed_revenue), SUM(spend)), 4) AS roas,
  ROUND(SUM(attributed_revenue) * 0.70 - SUM(spend), 2) AS contribution_profit
FROM `{{PROJECT_ID}}.{{DATASET}}.fact_campaign_daily`
GROUP BY date
ORDER BY date;

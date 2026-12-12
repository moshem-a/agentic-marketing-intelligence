-- BigQuery DDL for Agentic Marketing Intelligence Platform
-- Parameterized dataset placeholder: {{PROJECT_ID}}.{{DATASET}}
-- All 15 mandatory PRD tables + observability & research tables

CREATE TABLE IF NOT EXISTS `{{PROJECT_ID}}.{{DATASET}}.dimension_games` (
  game_id STRING NOT NULL,
  game_name STRING NOT NULL,
  category STRING NOT NULL,
  launch_date DATE NOT NULL,
  target_audience STRING NOT NULL,
  monetization_type STRING NOT NULL
);

CREATE TABLE IF NOT EXISTS `{{PROJECT_ID}}.{{DATASET}}.dimension_platforms` (
  platform_id STRING NOT NULL,
  platform_name STRING NOT NULL,
  platform_type STRING NOT NULL
);

CREATE TABLE IF NOT EXISTS `{{PROJECT_ID}}.{{DATASET}}.dimension_countries` (
  country_code STRING NOT NULL,
  country_name STRING NOT NULL,
  region STRING NOT NULL,
  currency STRING NOT NULL,
  market_tier STRING NOT NULL
);

CREATE TABLE IF NOT EXISTS `{{PROJECT_ID}}.{{DATASET}}.dimension_audiences` (
  audience_id STRING NOT NULL,
  audience_name STRING NOT NULL,
  age_segment STRING NOT NULL,
  interest_category STRING NOT NULL,
  behavioral_segment STRING NOT NULL,
  audience_type STRING NOT NULL
);

CREATE TABLE IF NOT EXISTS `{{PROJECT_ID}}.{{DATASET}}.dimension_campaigns` (
  campaign_id STRING NOT NULL,
  game_id STRING NOT NULL,
  platform_id STRING NOT NULL,
  country_code STRING NOT NULL,
  campaign_name STRING NOT NULL,
  campaign_type STRING NOT NULL,
  objective STRING NOT NULL,
  start_date DATE NOT NULL,
  end_date DATE,
  status STRING NOT NULL,
  daily_budget FLOAT64 NOT NULL,
  bidding_strategy STRING NOT NULL,
  target_roas FLOAT64 NOT NULL
);

CREATE TABLE IF NOT EXISTS `{{PROJECT_ID}}.{{DATASET}}.dimension_ad_groups` (
  ad_group_id STRING NOT NULL,
  campaign_id STRING NOT NULL,
  audience_id STRING NOT NULL,
  targeting_type STRING NOT NULL,
  bid_strategy STRING NOT NULL
);

CREATE TABLE IF NOT EXISTS `{{PROJECT_ID}}.{{DATASET}}.dimension_creatives` (
  creative_id STRING NOT NULL,
  campaign_id STRING NOT NULL,
  creative_name STRING NOT NULL,
  creative_type STRING NOT NULL,
  format STRING NOT NULL,
  headline STRING NOT NULL,
  description STRING NOT NULL,
  concept STRING NOT NULL,
  launch_date DATE NOT NULL,
  status STRING NOT NULL
);

CREATE TABLE IF NOT EXISTS `{{PROJECT_ID}}.{{DATASET}}.fact_campaign_daily` (
  date DATE NOT NULL,
  campaign_id STRING NOT NULL,
  game_id STRING NOT NULL,
  platform_id STRING NOT NULL,
  country_code STRING NOT NULL,
  creative_id STRING NOT NULL,
  impressions INT64 NOT NULL,
  clicks INT64 NOT NULL,
  installs INT64 NOT NULL,
  spend FLOAT64 NOT NULL,
  attributed_revenue FLOAT64 NOT NULL,
  conversions INT64 NOT NULL,
  video_views INT64 NOT NULL,
  purchases INT64 NOT NULL
)
PARTITION BY date
CLUSTER BY campaign_id, game_id, platform_id, country_code;

CREATE TABLE IF NOT EXISTS `{{PROJECT_ID}}.{{DATASET}}.fact_user_acquisition` (
  user_id STRING NOT NULL,
  install_date DATE NOT NULL,
  campaign_id STRING NOT NULL,
  platform_id STRING NOT NULL,
  country_code STRING NOT NULL,
  creative_id STRING NOT NULL,
  attribution_source STRING NOT NULL,
  device_type STRING NOT NULL
)
PARTITION BY install_date
CLUSTER BY campaign_id, platform_id, country_code;

CREATE TABLE IF NOT EXISTS `{{PROJECT_ID}}.{{DATASET}}.fact_user_events` (
  event_id STRING NOT NULL,
  user_id STRING NOT NULL,
  event_timestamp TIMESTAMP NOT NULL,
  event_name STRING NOT NULL,
  game_id STRING NOT NULL,
  session_id STRING NOT NULL,
  event_value FLOAT64 NOT NULL
)
PARTITION BY DATE(event_timestamp)
CLUSTER BY game_id, user_id, event_name;

CREATE TABLE IF NOT EXISTS `{{PROJECT_ID}}.{{DATASET}}.fact_user_purchases` (
  purchase_id STRING NOT NULL,
  user_id STRING NOT NULL,
  game_id STRING NOT NULL,
  purchase_timestamp TIMESTAMP NOT NULL,
  purchase_amount FLOAT64 NOT NULL,
  currency STRING NOT NULL,
  product_id STRING NOT NULL
)
PARTITION BY DATE(purchase_timestamp)
CLUSTER BY game_id, user_id;

CREATE TABLE IF NOT EXISTS `{{PROJECT_ID}}.{{DATASET}}.fact_user_retention` (
  user_id STRING NOT NULL,
  install_date DATE NOT NULL,
  d1_active BOOL NOT NULL,
  d7_active BOOL NOT NULL,
  d30_active BOOL NOT NULL,
  d60_active BOOL NOT NULL,
  d90_active BOOL NOT NULL
)
PARTITION BY install_date
CLUSTER BY user_id;

CREATE TABLE IF NOT EXISTS `{{PROJECT_ID}}.{{DATASET}}.fact_campaign_recommendations` (
  recommendation_id STRING NOT NULL,
  campaign_id STRING NOT NULL,
  created_at TIMESTAMP NOT NULL,
  recommendation_type STRING NOT NULL,
  severity STRING NOT NULL,
  finding STRING NOT NULL,
  evidence STRING NOT NULL,
  root_cause STRING NOT NULL,
  action STRING NOT NULL,
  expected_impact STRING NOT NULL,
  confidence_score FLOAT64 NOT NULL,
  risk STRING NOT NULL,
  requires_approval BOOL NOT NULL,
  validation_status STRING NOT NULL,
  validation_notes STRING,
  status STRING NOT NULL,
  actual_outcome STRING,
  decided_by STRING,
  decided_at TIMESTAMP,
  idempotency_key STRING
);

CREATE TABLE IF NOT EXISTS `{{PROJECT_ID}}.{{DATASET}}.fact_experiments` (
  experiment_id STRING NOT NULL,
  campaign_id STRING NOT NULL,
  hypothesis STRING NOT NULL,
  control_group STRING NOT NULL,
  treatment_group STRING NOT NULL,
  start_date DATE NOT NULL,
  end_date DATE,
  success_metric STRING NOT NULL,
  sample_size_required INT64,
  actual_result STRING,
  p_value FLOAT64,
  lift_pct FLOAT64,
  experiment_status STRING NOT NULL,
  created_at TIMESTAMP NOT NULL
);

CREATE TABLE IF NOT EXISTS `{{PROJECT_ID}}.{{DATASET}}.fact_daily_insights` (
  insight_id STRING NOT NULL,
  created_at TIMESTAMP NOT NULL,
  insight_type STRING NOT NULL,
  severity STRING NOT NULL,
  game_id STRING,
  campaign_id STRING,
  description STRING NOT NULL,
  evidence STRING NOT NULL,
  root_cause STRING,
  recommended_action STRING NOT NULL,
  expected_impact STRING,
  confidence_score FLOAT64 NOT NULL,
  investigation_status STRING NOT NULL,
  workflow_id STRING,
  cadence STRING
);

CREATE TABLE IF NOT EXISTS `{{PROJECT_ID}}.{{DATASET}}.fact_agent_executions` (
  execution_id STRING NOT NULL,
  workflow_id STRING NOT NULL,
  agent_id STRING NOT NULL,
  execution_timestamp TIMESTAMP NOT NULL,
  input_references STRING NOT NULL,
  tool_calls STRING NOT NULL,
  output STRING NOT NULL,
  execution_status STRING NOT NULL,
  model_identifier STRING NOT NULL,
  reasoning_level STRING NOT NULL,
  prompt_tokens INT64 NOT NULL,
  output_tokens INT64 NOT NULL,
  total_tokens INT64 NOT NULL,
  latency_ms FLOAT64 NOT NULL,
  error_info STRING,
  trace_id STRING
)
PARTITION BY DATE(execution_timestamp)
CLUSTER BY agent_id, workflow_id, execution_status;

CREATE TABLE IF NOT EXISTS `{{PROJECT_ID}}.{{DATASET}}.fact_research_briefs` (
  brief_id STRING NOT NULL,
  created_at TIMESTAMP NOT NULL,
  topic STRING NOT NULL,
  category STRING NOT NULL,
  summary STRING NOT NULL,
  opportunities STRING NOT NULL,
  sources STRING NOT NULL,
  retrieval_date DATE NOT NULL,
  internal_evidence_links STRING NOT NULL,
  confidence_score FLOAT64 NOT NULL
);

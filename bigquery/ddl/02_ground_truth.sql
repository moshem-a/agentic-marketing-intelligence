-- Ground Truth DDL (ONLY in marketing_intelligence_ground_truth dataset)
-- Strictly inaccessible to runtime agents and runtime service account.

CREATE TABLE IF NOT EXISTS `{{PROJECT_ID}}.{{GROUND_TRUTH_DATASET}}.scenario_ground_truth` (
  scenario_id STRING NOT NULL,
  scenario_code STRING NOT NULL,
  scenario_name STRING NOT NULL,
  entity_type STRING NOT NULL,
  campaign_id STRING,
  game_id STRING,
  platform_id STRING,
  country_code STRING,
  creative_id STRING,
  audience_id STRING,
  expected_insight_type STRING NOT NULL,
  expected_root_cause STRING NOT NULL,
  expected_action STRING NOT NULL,
  forbidden_action STRING,
  expected_financial_impact_usd FLOAT64 NOT NULL,
  severity STRING NOT NULL,
  is_anomaly BOOL NOT NULL,
  notes STRING NOT NULL
);

CREATE TABLE IF NOT EXISTS `{{PROJECT_ID}}.{{GROUND_TRUTH_DATASET}}.evaluation_runs` (
  eval_run_id STRING NOT NULL,
  executed_at TIMESTAMP NOT NULL,
  dataset_evaluated STRING NOT NULL,
  scenarios_total INT64 NOT NULL,
  scenarios_detected INT64 NOT NULL,
  detection_rate FLOAT64 NOT NULL,
  root_cause_accuracy FLOAT64 NOT NULL,
  recommendation_precision FLOAT64 NOT NULL,
  false_positive_rate FLOAT64 NOT NULL,
  financial_impact_mape FLOAT64 NOT NULL,
  confidence_calibration_ece FLOAT64 NOT NULL,
  details_json STRING NOT NULL
);

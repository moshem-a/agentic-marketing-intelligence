# ADR-001: Agentic Marketing Intelligence Platform Architecture

**Status:** Accepted  
**Date:** 2026-12-12  
**Target Environment:** Google Cloud Platform (`<GCP_PROJECT_ID>`)  
**Primary Model:** `gemini-4-hydrogen` via Vertex AI (`location="global"`)

---

## 1. Architectural Separation: Cognitive Layer vs. Cloud Infrastructure

1. **Data Warehouse (Single Source of Truth — BigQuery `US`):**
   - Four isolated datasets:
     - `marketing_intelligence` (primary active analytical dataset)
     - `marketing_intelligence_demo` (admin-resettable sandbox via Synthetic Data Lab)
     - `marketing_intelligence_test` (automated test dataset)
     - `marketing_intelligence_ground_truth` (**strictly isolated** — zero IAM access for runtime SA and blocked in SQL validator; accessible only by the offline evaluation harness)
   - All 15 mandatory tables (`dimension_games`, `dimension_platforms`, `dimension_countries`, `dimension_campaigns`, `dimension_ad_groups`, `dimension_audiences`, `dimension_creatives`, `fact_campaign_daily`, `fact_user_acquisition`, `fact_user_events`, `fact_user_purchases`, `fact_user_retention`, `fact_campaign_recommendations`, `fact_experiments`, `fact_daily_insights`) plus `fact_agent_executions` (end-to-end agent observability audit log) and `fact_research_briefs` (external research citations separated from internal BigQuery metrics).
   - Analytical views (`bigquery/views/`) enforce canonical denominators, attribution windows, currency normalization (`USD`), and strict separation of:
     1. Advertising-platform attributed revenue (`fact_campaign_daily.attributed_revenue`)
     2. In-app purchase revenue (`fact_user_purchases.purchase_amount`)
     3. Modeled LTV (`backend/analytics/predictive.py`)
     4. Actual cohort revenue (cohort-joined `fact_user_acquisition` + `fact_user_purchases`)

2. **Deterministic Analytical Engine (`backend/analytics/`):**
   - Pure SQL + Python (`numpy`, `scipy`, `scikit-learn`, `pandas`) deterministic calculation modules.
   - Zero LLM arithmetic: Gemini 4 Hydrogen invokes verified tool functions and synthesizes explanations, hypotheses, and structured recommendations strictly from returned tool payloads.
   - Configurable thresholds loaded from `backend/configuration/gcp_config.json` (never hardcoded).
   - Statistical Anomaly Detection: Rolling Z-score, Modified Z-score (MAD/IQR), week-over-week seasonal baseline decomposition, linear trend slope detection, creative fatigue curve detector, fraud click-to-install + D1 retention anomaly detector, and attribution lag/discrepancy detector.
   - Predictive Models (`scikit-learn` / `scipy`): Regularized Ridge/GradientBoosting LTV predictor (D90 LTV from D1/D7/D30 features + platform/country/game), time-series seasonal + trend ROAS/CPI forecaster, survival/logistic Retention & Churn predictor, creative fatigue decay estimator, campaign success classifier, and diminishing-returns (concave log/Hill curve) marginal ROAS budget optimizer. All models report out-of-sample backtest metrics (MAE, RMSE, MAPE, R²) against historical actuals.
   - Experimentation Engine: Power analysis / sample-size calculator (two-proportion z-test & Welch's t-test), statistical significance evaluator (p-value, 95% CI, lift), and outcome tracking.

3. **Multi-Agent Cognitive Orchestration (`backend/agents/` — Google ADK + `google-genai`):**
   - Central `MarketingIntelligenceOrchestrator` built with **Google ADK** (`google.adk.agents.LlmAgent`, `Runner`, `InMemorySessionService`) coordinating all 10 specialized agents via typed Pydantic structured outputs and verified BigQuery/Analytics tools:
     1. `DataIntelligenceAgent` (LOW/MEDIUM)
     2. `CampaignPerformanceAnalyst` (MEDIUM)
     3. `ProactiveAnomalyDetectionAgent` (MEDIUM)
     4. `RootCauseInvestigationAgent` (HIGH)
     5. `CampaignOptimizationAgent` (HIGH)
     6. `ResearchAgent` (MEDIUM, external research clearly tagged with source URL & retrieval date, strictly separated from internal BQ metrics)
     7. `PredictiveIntelligenceAgent` (MEDIUM/HIGH, wraps deterministic ML models)
     8. `ExperimentLearningAgent` (MEDIUM/HIGH)
     9. `ValidationGovernanceAgent` (HIGH/XHIGH — independent critic able to REJECT unsupported recommendations for attribution immaturity, insufficient sample size, budget rule violations, or metric inconsistency)
     10. `ActionExecutionAgent` (LOW/MEDIUM — v1 strictly read-only / recommendation-only; prepares idempotent change plans with approval gates, RBAC checks, budget/action limits, audit logs, and rollback specs)
   - Every Gemini 4 Hydrogen request routes through `VertexHydrogenClient` (`google-genai`, `vertexai=True`, `location="global"`, `model="gemini-4-hydrogen"`) supporting configurable `ThinkingLevel` (`LOW`, `MEDIUM`, `HIGH`, `XHIGH`), structured JSON schema enforcement, token accounting, latency measurement, and Cloud Trace span recording.

4. **Backend API & BFF Security (`backend/api/` — FastAPI):**
   - Stateless HMAC-SHA256 signed session tokens in hardened `HttpOnly`, `SameSite=Lax`, `Secure` (on HTTPS) cookies (`__Host-mi_session` on HTTPS / `mi_session` on localhost) + Synchronizer/Double-Submit CSRF token validation on all mutating routes (`POST`/`PATCH`).
   - Role-Based Access Control (`viewer`, `analyst`, `admin`):
     - `viewer`: read-only dashboards, campaigns, insights, recommendations, chat.
     - `analyst`: chat, trigger analysis workflows, approve/reject recommendations, create experiments, run research.
     - `admin`: Synthetic Data Lab generation/reset, system governance, full audit view.
   - Note on live demo usability: Provides a clean one-click role sign-in modal (selecting Analyst/Admin/Viewer demo credentials validated server-side with `scrypt` hashed credentials and CSRF protection — zero unauthenticated mutation endpoints!).
   - Strict Pydantic models with `extra="forbid"`, payload size limit (`1 MB`), deep JSON nesting guard, route-collapsed metrics (preventing cardinality DoS), per-IP token-bucket rate limiter, parameterized BigQuery SQL with table/dataset allowlist and `maximum_bytes_billed` cost guard, strict CSP, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Permissions-Policy`, and explicit CORS allowlist.

5. **Proactive Autonomous Workflows (`backend/workflows/`):**
   - Four idempotent workflows (`hourly`, `daily`, `weekly`, `monthly`) keyed by `(workflow_type, window_bucket)` to guarantee idempotency on retry.
   - Triggered live via **Cloud Scheduler -> Pub/Sub / HTTP OIDC -> Cloud Run** (`POST /api/workflows/run/{cadence}`), plus manual trigger from the Proactive Insights UI for interactive verification.

6. **Frontend Application (`frontend/` — React + Next.js App Router):**
   - Server-side BFF proxy route handlers (`/api/bff/[...path]`) forward cookies and CSRF tokens securely to the FastAPI backend so backend service URLs and internal headers stay off the browser.
   - Nine full interactive views: Dashboard, AI Analyst Chat, Campaign Explorer (with campaign drill-down), Proactive Insights, Recommendations Center, Research Center, Experiments Center, Synthetic Data Lab, and System Health.
   - Built with semantic HTML5, accessible native `<dialog>` confirmation modals, responsive CSS tables, dark/light executive styling, React auto-escaping (zero `dangerouslySetInnerHTML`), and Recharts interactive visualizations.

7. **Cloud Deployment (`infrastructure/` — Cloud Run `us-central1`):**
   - Two Cloud Run services (or unified BFF + Backend pair):
     - `marketing-intel-api` (FastAPI + Google ADK + BigQuery + Vertex AI) running as dedicated least-privilege SA `marketing-intel-sa@<GCP_PROJECT_ID>.iam.gserviceaccount.com`.
     - `marketing-intel-web` (Next.js App Router BFF + UI) calling `marketing-intel-api` over HTTPS.
   - Cloud Build builds non-root multi-stage images into Artifact Registry (`us-central1`).
   - Cloud Scheduler + Pub/Sub execute real hourly/daily/weekly/monthly workflows.
   - Full Terraform IaC (`infrastructure/terraform/`) and Cloud Workflows YAML (`infrastructure/cloud_run/workflows.yaml`) included for reproducible infrastructure-as-code.

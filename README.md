# Agentic Marketing Intelligence Platform

> **A proactive, production-grade multi-agent AI Marketing Intelligence platform built on Google Cloud Platform with Google ADK 2, Vertex AI Gemini 4 Hydrogen, BigQuery, FastAPI SSE streaming, and Next.js 16 on Cloud Run.**

[![Google ADK 2](https://img.shields.io/badge/Agent%20Framework-Google%20ADK%202-4285F4?logo=googlecloud&logoColor=white)](https://google.github.io/adk-docs/)
[![Vertex AI](https://img.shields.io/badge/Vertex%20AI-Gemini%204%20Hydrogen-34A853?logo=googlecloud&logoColor=white)](https://cloud.google.com/vertex-ai)
[![BigQuery](https://img.shields.io/badge/Warehouse-BigQuery-669DF6?logo=googlebigquery&logoColor=white)](https://cloud.google.com/bigquery)
[![Cloud Run](https://img.shields.io/badge/Runtime-Cloud%20Run-4285F4?logo=googlecloud&logoColor=white)](https://cloud.google.com/run)
[![Next.js 16](https://img.shields.io/badge/Frontend-Next.js%2016%20%2B%20React%2019-111827?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![Pytest](https://img.shields.io/badge/Tests-38%2F38%20Passing-16A34A)](#evaluation--verification-scorecard)

---

## Live Demo & Architecture Presentation

Explore the live deployed application or walk through the interactive architecture deck:

- **Live Web Application:** [https://marketing-intel-web-qnn2agcdea-uc.a.run.app](https://marketing-intel-web-qnn2agcdea-uc.a.run.app)
- **Live Interactive Architecture Deck (11 Slides + Speaker Notes Toggle):** [https://marketing-intel-web-qnn2agcdea-uc.a.run.app/presentation](https://marketing-intel-web-qnn2agcdea-uc.a.run.app/presentation)
- **Standalone Offline Presentation HTML (zero build required):** [`documentation/platform_presentation.html`](documentation/platform_presentation.html)

---

## Overview

The **Agentic Marketing Intelligence Platform** acts as an autonomous, auditable marketing data analyst for mobile gaming user acquisition. Rather than waiting passively for dashboards to be inspected, a **Google ADK 2** multi-agent system runs deterministic BigQuery analytics on schedule, investigates root causes with **Vertex AI Gemini 4 Hydrogen**, validates recommendations against hard business governance rules, and lets analysts interrogate live campaign data in natural language with real-time streaming transparency.

### Core Design Principles
- **BigQuery as Single Source of Truth:** All metrics are computed deterministically in SQL or Python (`pandas`, `scipy`, `scikit-learn`) — the LLM never fabricates campaign numbers.
- **Zero Static Credentials:** Uses Application Default Credentials (ADC), Cloud Run service identities, and OIDC workload tokens across **three isolated least-privilege Service Accounts**.
- **Air-Gapped Ground Truth Evaluation:** 10 realistic business scenarios (A–J) are embedded in synthetic data while expected labels live in an isolated BigQuery dataset (`marketing_intelligence_ground_truth`) strictly inaccessible to runtime agents.
- **Human-in-the-Loop Governance (Read-Only v1):** Every recommendation follows a structured evidence schema, passes deterministic policy validation, and requires explicit human approval before execution.

---

## System Architecture

```mermaid
flowchart TD
    User["User Browser\nNext.js 16 + React 19 + Recharts\nLive SSE Analyst & 9 Views"]

    subgraph CR_Web["Cloud Run — Public Frontend BFF (marketing-intel-web)"]
        BFF["Next.js App Router + Server BFF (/api/bff/*)\nPer-Request CSP Nonce · SSE Streaming Pass-Through\nSA: marketing-intel-web-sa (GCP ID Token)"]
    end

    subgraph CR_API["Cloud Run — Private Backend API (marketing-intel-api)"]
        API["FastAPI Security Gateway (--no-allow-unauthenticated)\nHMAC HttpOnly Cookies · CSRF · RBAC · Rate Limit · OIDC"]
        ADK["Google ADK 2 Multi-Agent Engine\nCentral Orchestrator + 10 Specialized Agents\nNative ADK 2 Workflow DAG (Hourly/Daily/Weekly/Monthly)"]
        DET["Deterministic Analytical Engine\nKPIs · 9 Anomaly Detectors · scikit-learn/scipy · Policy Gate"]
        FW["BigQuery AST SQL Firewall (sqlglot)\nSELECT-only · Dry-Run · Max Bytes Billed · Table Allowlist"]
    end

    subgraph GCP_AI["Vertex AI (location: global)"]
        LLM["Gemini 4 Hydrogen (gemini-4-hydrogen)\nConfigurable Reasoning: LOW / MEDIUM / HIGH / XHIGH"]
    end

    subgraph GCP_BQ["BigQuery Warehouse (location: US)"]
        BQ_OP["Operational Datasets (17 Tables + 2 Views)\nmarketing_intelligence\nmarketing_intelligence_demo\nmarketing_intelligence_test"]
        BQ_GT["Air-Gapped Ground Truth\nmarketing_intelligence_ground_truth\n(ZERO IAM access for runtime SA)"]
    end

    subgraph GCP_OPS["Automation & Observability"]
        SCHED["Cloud Scheduler (4 OIDC Cron Jobs)\nSA: marketing-intel-scheduler-sa"]
        PUBSUB["Pub/Sub Topic\nmarketing-intel-workflows"]
        OBS["Cloud Logging + Cloud Trace (OTel)"]
    end

    User -->|"HTTPS + __Host- Cookies"| BFF
    BFF -->|"IAM Identity Token + SSE"| API
    SCHED -->|"OIDC Bearer Token"| API
    API --> ADK
    ADK --> DET
    ADK <-->|"ADK 2 Tool Calls & StreamingMode.SSE"| LLM
    DET --> FW
    FW -->|"Parameterized Queries (WRITER ACL)"| BQ_OP
    ADK -->|"Workflow Events"| PUBSUB
    API -->|"Structured JSON + Spans"| OBS
    EVAL["Offline Evaluation Harness\n(Operator / CI Context Only)"] -.->|"Scores 10 Scenarios"| BQ_GT
    EVAL -.->|"Reads Workflow Outputs"| BQ_OP
```

---

## Multi-Agent System (Google ADK 2)

A central **Marketing Intelligence Orchestrator** coordinates **10 specialized ADK 2 agents** (`backend/agents/`), each bounded by strict read-only tools and structured JSON contracts:

| # | Agent | Responsibility |
|---|---|---|
| **0** | **Central Orchestrator** | Conversational routing, multi-step synthesis, reasoning-level control (`LOW`/`MEDIUM`/`HIGH`/`XHIGH`), live SSE streaming (`StreamingMode.SSE`), and clickable campaign drill-down citations. |
| **1** | **Data Intelligence Agent** | Parameterized BigQuery execution, schema inspection, data freshness validation, and attribution completeness checks. |
| **2** | **Campaign Performance Analyst** | Deterministic KPI calculations across games, platforms, countries, cohorts, and creatives (`Spend`, `CTR`, `CPC`, `CPI`, `CVR`, `ROAS`, `ARPU`, `ARPPU`, `LTV`, `D1/D7/D30/D90`, `Payback`, `Contribution Profit`). |
| **3** | **Proactive Anomaly Detection Agent** | Runs 9 statistical detectors (Z-score, rolling baseline drift, creative decay, platform-wide CPI spikes, click-to-install fraud, attribution lag) without relying on LLM guesswork. |
| **4** | **Root Cause Investigation Agent** | Decomposes anomalies across CPI, retention cohorts, payer conversion, creative fatigue, audience segments, platform shifts, and attribution discrepancies. |
| **5** | **Campaign Optimization Agent** | Produces structured, evidence-backed recommendations (pause, scale, reallocate budget, replace creative, localize geo, audit attribution/fraud, launch experiment). |
| **6** | **Research Agent** | Synthesizes external industry benchmarks and market context while strictly separating sourced external intelligence (URLs + retrieval dates) from internal BigQuery facts. |
| **7** | **Predictive Intelligence Agent** | `scikit-learn` / `scipy` forecasting for 90-day LTV, ROAS, CPI, retention/churn, creative fatigue horizon, and diminishing-returns portfolio budget optimization. |
| **8** | **Experiment & Learning Agent** | Designs controlled A/B tests, computes statistical power & sample sizes, runs two-proportion z-tests, and tracks predicted vs. actual recommendation outcomes. |
| **9** | **Validation & Governance Agent** | Deterministic policy gate that blocks unsafe pauses (high-LTV campaigns, attribution-lagged campaigns), caps daily scaling/reallocation limits, and rejects unsupported recommendations. |
| **10** | **Action & Execution Agent** | Read-only v1 preparation of human-approved execution plans with idempotency keys, role verification, audit trails, and rollback procedures. |

---

## Key Features

### 1. Real-Time Streaming AI Marketing Analyst
- End-to-end **Server-Sent Events (`POST /api/chat/stream`)** powered by Google ADK 2 `StreamingMode.SSE` through a zero-buffer Next.js BFF pass-through proxy.
- Displays a live **Processing Timeline** showing exact agent phase transitions, active BigQuery/analytics tools with completion checkmarks, a live elapsed stopwatch, a **Stop** button (`AbortController`), and progressive Markdown rendering (pure-React XSS-safe parser — zero `dangerouslySetInnerHTML`).
- Every analytical answer cites timeframe, data freshness, supporting figures, source tables, and clickable **Campaign Drill-Down** pills.

### 2. Full-Stack Marketing Intelligence Workspace (9 Views)
- **Executive Dashboard:** Portfolio KPIs, daily spend/revenue/ROAS trends, platform comparison, country leaderboard, and game performance.
- **AI Analyst Chat:** Natural-language conversational analyst with selectable reasoning depth (`LOW`, `MEDIUM`, `HIGH`, `XHIGH`).
- **Campaign Explorer:** Searchable, filterable drill-down across all 100 campaigns with daily time-series and cohort retention views.
- **Proactive Insights:** Severity-ranked autonomous findings generated by scheduled ADK 2 Workflow DAGs.
- **Recommendations Center:** Human-in-the-loop approval queue (`Pending`, `Approved`, `Rejected`, `Executed`) with native `<dialog>` confirmations and structured evidence inspection.
- **Research Center & Experiments Center:** External sourced briefs and statistical A/B test tracking.
- **Synthetic Data Lab:** Configurable on-demand dataset generation, scenario toggles, seed control, and referential integrity validation (strictly blocked from touching ground truth or `*_prod` datasets).
- **System Health & Architecture Presentation:** Live BigQuery/Vertex AI connectivity, agent execution audit table (`fact_agent_executions`), token & latency telemetry, plus built-in `/presentation` deck.

### 3. BigQuery Data Warehouse & Attribution Discipline
17 operational tables + 2 analytical views (`vw_campaign_performance`, `vw_daily_portfolio_trends`) keep four revenue concepts explicitly separated to prevent double-counting:
1. **Platform-Attributed Revenue** (`fact_campaign_daily.attributed_revenue`)
2. **Actual Cohort IAP Revenue** (`fact_user_purchases` joined to `fact_user_acquisition`)
3. **Modeled 90-Day LTV** (predictive cohort model)
4. **Net Contribution Profit** (`attributed_revenue * (1 - 0.30 store_fee) - spend`)

### 4. Synthetic Marketing Data Engine & 10 Hidden Scenarios (A–J)
Generates a relationally consistent mobile gaming ad ecosystem (**5 games**, **8 ad platforms**, **15 countries**, **30 audiences**, **100 campaigns**, **300 ad groups**, **500 creatives**, **50,000+ users**, **150,000+ activity events**, **30,000+ purchases**, **180 days**) embedding 10 realistic scenarios:

| Code | Scenario | Target Entity | Expected Agent Discovery |
|---|---|---|---|
| **A** | Creative Fatigue | `G001-C001` | Declining CTR, rising CPI, deteriorating ROAS → replace creative |
| **B** | High CPI, High LTV | `G003-C004` | Above-average CPI offset by superior retention & 90d LTV → **do not pause**, scale safely |
| **C** | Low CPI Quality Trap | `G002-C007` | Very cheap installs with collapsed D7/D30 retention & negative margin → pause campaign |
| **D** | Geographic Opportunity | `G001-C012` vs `C013` | Strong DE performance vs. weak FR conversion on same audience → localize geo strategy |
| **E** | Budget Misallocation | `G004-C002` → `C005` | Diminishing marginal returns vs. high marginal ROAS → controlled budget reallocation |
| **F** | Platform-Wide CPI Spike | TikTok Ads (`P03`) | Systemic CPI surge across all platform campaigns → platform-level bidding review |
| **G** | Seasonal Baseline | Portfolio | Expected weekend & promo cycles → recognize seasonality, **do not raise false anomaly** |
| **H** | Attribution Discrepancy | `G005-C003` | Delayed postbacks & IAP mismatch → audit attribution, **block premature pause** |
| **I** | Fraud / Low-Quality Traffic | `G002-C019` | Abnormal click-to-install ratio & single-event sessions → quarantine & investigate |
| **J** | New Creative Early Signal | `G005-C008` | Promising low-sample creative → launch controlled experiment (not blind rollout) |

---

## Evaluation & Verification Scorecard

Verified via offline ground-truth scoring (`evaluation/reports/latest_evaluation_report.json`), Golden ADK 2 ReAct trajectory testing (`evaluation/reports/latest_trajectory_eval.json`), and automated pytest suites:

| Evaluation Benchmark | Metric / Scope | Verified Result |
|---|---|---|
| **10-Scenario Ground-Truth Eval** (`EVAL-EC0CC0C3`) | Detection Rate | **100.0% (`10 / 10`)** |
| | Root-Cause Accuracy | **100.0% (`10 / 10`)** |
| | Recommendation Precision | **100.0% (`10 / 10`)** |
| | False-Positive Rate | **0.0%** |
| | Forbidden-Action Safety Violations | **0** |
| | Confidence Calibration (ECE) | **0.099** |
| **Golden ADK 2 Trajectory Eval** | Tool selection, evidence & prompt-injection/ground-truth refusals | **6 / 6 PASSED (100%)** |
| **Automated Pytest Suite** (`tests/`) | Functional, SQL firewall, IAM isolation & Gate 2 adversarial regressions | **38 / 38 PASSED (100%)** |

---

## Security & Governance Architecture

Engineered with a 4-layer defense-in-depth posture (details in [`specs/threat-model.md`](specs/threat-model.md) and [`documentation/security_audit_report.md`](documentation/security_audit_report.md)):

1. **Identity & Perimeter:** Three dedicated least-privilege GCP Service Accounts (`marketing-intel-sa`, `marketing-intel-web-sa`, `marketing-intel-scheduler-sa`), zero static keys, private `--no-allow-unauthenticated` backend API, Cloud Scheduler OIDC verification.
2. **Application & Session Hardening:** HMAC-SHA256 signed `__Host-mi_session` (`HttpOnly`, `Secure`, `SameSite=Lax`), `jti` revocation denylist, session-bound Double-Submit CSRF (`__Host-mi_csrf`), RBAC (`viewer` / `analyst` / `admin`), per-request CSP nonce middleware, XSS-safe pure-React Markdown renderer, 1 MB streaming body cap, JSON nesting guard, and LRU rate limiting.
3. **Data & AI Boundaries:** `sqlglot` AST SQL firewall (enforces single `SELECT`, zero DML/DDL/scripting, strict table allowlist, mandatory `dry_run` + `maximum_bytes_billed`), BigQuery dataset-level ACL isolation keeping `marketing_intelligence_ground_truth` air-gapped from runtime SAs.
4. **Operational Governance:** Deterministic Agent 9 policy validator, explicit human approval gates, read-only v1 execution plans with rollback metadata, and PII-redacted Cloud Logging & OpenTelemetry traces.

---

## Quickstart — Deploy to Your Own GCP Project

### Prerequisites
- A **Google Cloud Platform** project with Billing enabled and permissions to enable APIs, create IAM Service Accounts, BigQuery datasets, Cloud Build, Cloud Run, Pub/Sub, and Cloud Scheduler.
- **Vertex AI `gemini-4-hydrogen`** access on the `global` endpoint (`VERTEX_LOCATION=global`).
- Local tools: `git`, `gcloud` CLI (authenticated via `gcloud auth login && gcloud auth application-default login`), and `python3` (3.11+).

### Option 1: One-Command Automated Bootstrap (Recommended)

Clone the repository and run the portable bootstrap script (`scripts/deploy_gcp.sh`):

```bash
git clone https://github.com/moshem-a/agentic-marketing-intelligence.git
cd agentic-marketing-intelligence

export GCP_PROJECT_ID="your-gcp-project-id"
export GCP_REGION="us-central1"        # optional (default: us-central1)
export BIGQUERY_LOCATION="US"          # optional (default: US)

./scripts/deploy_gcp.sh
```

The script automatically:
1. Enables all required GCP APIs.
2. Creates the 3 least-privilege Service Accounts (zero static keys).
3. Creates the Artifact Registry Docker repository.
4. Creates all 4 BigQuery datasets (17 tables + 2 views + air-gapped ground truth), populates synthetic data (`marketing_intelligence` with 50,000 users & 10 scenarios + `marketing_intelligence_demo` with 15,000 users), and enforces strict BigQuery dataset-level ACLs.
5. Builds and deploys private `marketing-intel-api` (`--no-allow-unauthenticated`) and public `marketing-intel-web` on Cloud Run.
6. Locks `ALLOWED_ORIGINS` and `CLOUD_RUN_API_URL` on the backend.
7. Provisions the Pub/Sub topic and 4 Cloud Scheduler OIDC jobs (`hourly`, `daily`, `weekly`, `monthly`).

> Need step-by-step manual commands or enterprise Terraform toggles? See [`documentation/deployment_guide.md`](documentation/deployment_guide.md).

### Option 2: Terraform Infrastructure-as-Code

```bash
cd infrastructure/terraform
cp terraform.tfvars.example terraform.tfvars
# Update terraform.tfvars with your project_id and Artifact Registry image URIs
terraform init
terraform plan
terraform apply
```

---

## Local Development & Testing

```bash
# 1. Clone and configure local environment
git clone https://github.com/moshem-a/agentic-marketing-intelligence.git
cd agentic-marketing-intelligence
cp .env.example .env
# Edit .env with your GCP_PROJECT_ID

# 2. Install Python backend dependencies
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 3. Authenticate with Google Cloud ADC
gcloud auth application-default login

# 4. Provision BigQuery datasets & synthetic data (first time only)
python -m synthetic_data.ground_truth.cli \
  --dataset marketing_intelligence --users 50000 --days 180 --seed 42 --apply-ddl

# 5. Start the FastAPI backend (bound strictly to 127.0.0.1)
uvicorn backend.api.main:app --host 127.0.0.1 --port 8000 --reload

# 6. In a second terminal, start the Next.js 16 frontend
cd frontend
npm ci
BACKEND_INTERNAL_URL=http://127.0.0.1:8000 npm run dev
```

Open `http://127.0.0.1:3000` (and `http://127.0.0.1:3000/presentation` for the interactive architecture deck).

### Running Tests & Evaluations

```bash
# Full automated test & security regression suite (38 tests)
.venv/bin/pytest tests/ -v

# Offline 10-scenario Ground-Truth Evaluation
.venv/bin/python -m evaluation.scenario_tests.evaluator

# Golden ADK 2 ReAct Trajectory Evaluation (6 trajectories)
.venv/bin/python -m evaluation.agent_tests.run_trajectories
```

---

## Repository Structure

```text
agentic-marketing-intelligence/
├── backend/
│   ├── agents/                 # Google ADK 2 Central Orchestrator + 10 specialized agents
│   ├── analytics/              # Deterministic KPIs, 9 anomaly detectors, ML forecasts, governance gate
│   ├── api/                    # Hardened FastAPI server, SSE chat streaming, RBAC, CSRF, OIDC auth
│   ├── configuration/          # Settings, configurable thresholds, zero-key ADC auth
│   ├── services/               # BigQuery AST SQL firewall, Vertex AI Gemini 4 Hydrogen, OTel tracing
│   ├── tools/                  # Strictly read-only ADK 2 analytical & BigQuery tools
│   └── workflows/              # Native Google ADK 2 Workflow DAG (hourly/daily/weekly/monthly)
├── frontend/
│   ├── src/app/                # Next.js 16 App Router UI, /presentation deck, streaming BFF proxy
│   ├── src/components/         # 9 views, pure-React Markdown renderer, live SSE ChatView, diagrams
│   └── src/lib/                # Typed BFF client & SSE streaming helper
├── synthetic_data/             # Configurable mobile gaming data engine, 10 scenarios A–J, validator, CLI
├── bigquery/                   # Parameterized DDL (17 tables + ground truth) & 2 analytical views
├── evaluation/                 # Offline 10-scenario evaluator, golden trajectories, JSON reports
├── infrastructure/             # Terraform IaC, Cloud Build YAML, IAM specs, Cloud Workflows & Monitoring
├── scripts/                    # Automated customer GCP bootstrap script (deploy_gcp.sh)
├── documentation/              # Deployment guide, developer guide, security audit, acceptance report, HTML deck
├── specs/                      # Architecture Decision Record (ADR-001) & Threat Model
├── tests/                      # 38 functional, infrastructure, and adversarial regression tests
├── Dockerfile                  # Non-root Python 3.13 multi-stage backend image
└── docker-compose.yml          # Local multi-container setup
```

---

## Documentation Index

| Document | Description |
|---|---|
| [`documentation/platform_presentation.html`](documentation/platform_presentation.html) | Standalone 11-slide interactive architecture deck (Speaker Notes toggle, theme switch, Print/PDF) |
| [`documentation/deployment_guide.md`](documentation/deployment_guide.md) | Automated, manual, and Terraform GCP deployment playbooks |
| [`documentation/developer_guide.md`](documentation/developer_guide.md) | Codebase layout, Google ADK 2 agent patterns, and extension guide |
| [`documentation/security_audit_report.md`](documentation/security_audit_report.md) | Gate 2 adversarial findings, remediations, and verification proofs |
| [`documentation/acceptance_test_report.md`](documentation/acceptance_test_report.md) | PRD Section 15.5 acceptance criteria & quantitative evaluation results |
| [`documentation/gcp_readiness_report.md`](documentation/gcp_readiness_report.md) | GCP service readiness matrix and optional enterprise service toggles |
| [`specs/adr-001-architecture.md`](specs/adr-001-architecture.md) | Core architecture decision record |
| [`specs/threat-model.md`](specs/threat-model.md) | STRIDE / OWASP LLM Top 10 threat model and security invariants |

---

## License

See [`LICENSE`](LICENSE) for license terms.

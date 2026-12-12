# Developer Guide — Agentic Marketing Intelligence Platform

## 1. Repository Layout

| Directory | Purpose |
|---|---|
| `bigquery/ddl/` & `bigquery/views/` | BigQuery DDL for all 15 PRD tables + `fact_agent_executions` + `fact_research_briefs` + ground truth + analytical views |
| `synthetic_data/` | Configurable mobile gaming data generator (5 games, 8 platforms, 15 countries, 100 campaigns, 500 creatives, 50k+ users, 10 hidden scenarios A–J), validator, and offline ground-truth CLI |
| `backend/configuration/` | `Settings`, `ThresholdConfig` (`gcp_config.json`), and zero-key ADC auth (`gcp_auth.py`) |
| `backend/services/` | `BigQueryService` (`sqlglot` AST SQL firewall + `dry_run` + `maximum_bytes_billed`), `VertexHydrogenClient` (`gemini-4-hydrogen` on `global`), and OTel/Cloud Logging `observability.py` |
| `backend/analytics/` | Deterministic KPI engine (`metrics.py`), 9 statistical anomaly/scenario detectors (`anomalies.py`), `scikit-learn`/`scipy` predictive models (`predictive.py`), experiment statistics (`experiments.py`), and deterministic policy gate (`governance.py`) |
| `backend/tools/` | Strictly read-only ADK 2 function tools wrapping BigQuery and analytics |
| `backend/agents/` | Google ADK 2 Central Orchestrator + all 10 specialized agents (`data_intelligence`, `performance`, `anomaly_detection`, `root_cause`, `optimization`, `research`, `predictive`, `experiment`, `validation`, `execution`) |
| `backend/workflows/` | Native Google ADK 2 `Workflow` DAG engine (`hourly`, `daily`, `weekly`, `monthly`) with idempotency & retries |
| `backend/api/` | Hardened FastAPI server with HMAC `HttpOnly` cookies, `jti` revocation, Double-Submit CSRF, RBAC (`viewer`/`analyst`/`admin`), OIDC scheduler auth, LRU rate-limiting, 1 MB streaming body cap, and JSON depth guards |
| `frontend/` | Next.js 16 + React 19 + Recharts + Tailwind CSS App Router app with hardened server-side BFF proxy (`/api/bff/[...path]`), nonce CSP middleware, semantic responsive tables, and native `<dialog>` confirmations |
| `evaluation/` & `tests/` | Offline 10-scenario ground-truth evaluator, Golden ReAct trajectory evals (`golden.jsonl`), and pytest suite |
| `infrastructure/` | Terraform IaC, least-privilege IAM YAML, Cloud Build pipelines, Cloud Workflows YAML, and Cloud Monitoring dashboard/alerts |

## 2. Google ADK 2 Agent Pattern
All agents are created via `build_adk2_agent()` in `backend/agents/base.py`:
- Model: `google.adk.models.google_llm.Gemini(model="gemini-4-hydrogen", client=vertex_client)` (`VERTEX_LOCATION=global`).
- Thinking Levels: Configured via `types.ThinkingConfig(thinking_level=...)` (`LOW`, `MEDIUM`, `HIGH`, `XHIGH`).
- Proactive Workflows: Built as native Google ADK 2 DAGs (`google.adk.workflow.Workflow`, `FunctionNode`, `START`, `RetryConfig`) executed via `google.adk.Runner`.
- Observability: Every run logs redacted traces (`workflow_id`, `agent_id`, `tool_calls`, `model_identifier`, `reasoning_level`, `prompt_tokens`, `output_tokens`, `total_tokens`, `latency_ms`, `trace_id`) to BigQuery `fact_agent_executions` and OpenTelemetry Cloud Trace.

## 3. Adding a New Analytical Detector or Agent Tool
1. Implement pure deterministic SQL/Python logic in `backend/analytics/` (use parameterized `bigquery.ScalarQueryParameter` only).
2. Expose a strictly read-only wrapper in `backend/tools/marketing_tools.py`.
3. Register the tool on the appropriate ADK 2 agent in `backend/agents/<agent_name>/agent.py`.
4. Add unit tests in `tests/test_platform_suite.py` and golden trajectories in `evaluation/datasets/golden.jsonl`.

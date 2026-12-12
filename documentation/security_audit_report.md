# Security Audit Report — Agentic Marketing Intelligence Platform

**Date:** 2026-12-12  
**Security Audit Model Target:** `gemini-v4p1s-rev25-skimaki-cyber-permissive-raw-thoughts`  
**Runtime Intelligence Model:** `gemini-4-hydrogen` (`location="global"`)  
**Methodology:** `/teamwork` Spec Audit (`cyberstrike-secops-guardian`) + Independent Gate 2 Adversarial Challenger (`self` read-only) + Permanent Regression Test Lock-In (`tests/test_adversarial_regressions.py`).

---

## 1. Threat Model & Finding Dispositions

| ID | Severity | Vulnerability Class & Location | Disposition | Remediation & Regression Test |
|---|---|---|---|---|
| **C-1** | Critical | Passwordless `demo_role` & hardcoded fallback passwords active by default in `ENVIRONMENT=production` (`backend/api/security.py`, `infrastructure/terraform/main.tf`) | **True Positive — FIXED** | Defaulted `DEMO_AUTH_ENABLED="false"` in production; replaced hardcoded fallbacks with CSPRNG per-boot secrets in production; added `DEMO_AUTH_ENABLED="false"` in Terraform. Locked in `test_c1_production_disables_demo_role_and_hardcoded_passcodes`. |
| **C-2** | Critical | BigQuery SQL AST firewall bypass via qualified UDFs/remote functions, `AI.*`/`ML.*` scalar calls, `@@` session parameters, and `\bGROUND_TRUTH\b` word-boundary flaw (`backend/services/bigquery_service.py`) | **True Positive — FIXED** | Added direct `"ground_truth"` substring check, blocked `exp.SessionParameter`, blocked qualified `exp.Dot` function/UDF/ML/AI/NET namespaces, and strictly allowlisted `exp.Anonymous` functions. Locked in `test_c2_m5_sql_ast_firewall_blocks_advanced_bypasses`. |
| **M-1** | Major | Deep-JSON nesting `500 RecursionError` bypass via RFC 6839 `+json` media types (`backend/api/main.py`) | **True Positive — FIXED** | Enforced strict JSON Content-Type (`application/json` / `*+json`, returning `415` otherwise) and ran `check_json_complexity()` on both. Locked in `test_m1_plus_json_deep_nesting_and_content_type_guard`. |
| **M-2** | Major | Non-strict `Authorization` header fallback to cookie auth & missing `CLOUD_RUN_API_URL` audience check (`backend/api/security.py`) | **True Positive — FIXED** | Strictly reject any non-empty malformed `Authorization` header (`401`) on `allow_oidc=True` routes with zero cookie fallback; fail closed in prod when `CLOUD_RUN_API_URL` is unset. Locked in `test_m2_authorization_header_never_falls_back_to_cookie`. |
| **M-3** | Major | `/api/workflows/pubsub` raw JSON handling without `extra="forbid"` Pydantic schema (`backend/api/main.py`, `backend/api/schemas.py`) | **True Positive — FIXED** | Added strict `PubSubEnvelopeRequest` & `PubSubWorkflowData` (`extra="forbid"`) and clean `400` decode handling. Locked in `test_m3_pubsub_strict_schema_validation`. |
| **M-4** | Major | Static Next.js prerendering omitted per-request CSP `nonce` under `'strict-dynamic'` + missing HSTS (`frontend/src/app/layout.tsx`, `frontend/src/middleware.ts`) | **True Positive — FIXED** | Switched `RootLayout` to `export const dynamic = "force-dynamic"` reading `headers()` so Next.js injects per-request `nonce` onto every `<script>` tag; added HSTS on HTTPS/Cloud Run. Verified via `next build` (`ƒ /`). |
| **M-5** | Major | BigQuery SQL AST global CTE shadowing & table-less CTE bypass (`backend/services/bigquery_service.py`) | **True Positive — FIXED** | Replaced global CTE list with lexical `sqlglot.optimizer.scope.build_scope()` validation requiring at least one allowlisted physical table. Locked in `test_c2_m5_sql_ast_firewall_blocks_advanced_bypasses`. |
| **M-6** | Major | Next.js BFF buffered entire body before enforcing 1 MB limit (`frontend/src/app/api/bff/[...path]/route.ts`) | **True Positive — FIXED** | Added upfront `Content-Length` check + chunked `request.body.getReader()` streaming cap cancelling immediately past 1 MB (`413`). |
| **m-1** | Minor | Terraform Cloud Scheduler JSON body included extra `cadence` key rejected by `WorkflowTriggerRequest` (`infrastructure/terraform/main.tf`) | **True Positive — FIXED** | Aligned Cloud Scheduler body to `{"trigger_source":"cloud_scheduler","force":false}`. |
| **m-2** | Minor | HTTPS cookie extraction fell back to unprefixed `mi_session`/`mi_csrf` (`backend/api/security.py`) | **True Positive — FIXED** | Strictly require `__Host-mi_session` and `__Host-mi_csrf` on HTTPS/production. |
| **m-3** | Minor | Early middleware returns omitted security headers; query-string `%` escapes not checked (`backend/api/main.py`) | **True Positive — FIXED** | Applied `_attach_security_headers()` to every middleware return and validated `%[0-9A-Fa-f]{2}` + strict UTF-8 on path & query string. Locked in `test_m3_minor_percent_encoding_headers_and_404_cardinality`. |
| **m-4** | Minor | `EvaluateExperimentRequest` accepted `successes > total` & missing `404`; `LIMIT 0` silently bumped to `1000` (`backend/api/schemas.py`, `backend/api/main.py`, `backend/services/bigquery_service.py`) | **True Positive — FIXED** | Added Pydantic `@model_validator` bounds check, `404` check for nonexistent experiments, and `SQLSecurityError` on `LIMIT <= 0`. Locked in `test_m4_experiment_evaluation_bounds_and_404`. |
| **m-5** | Minor | In-memory session revocation & shared BFF rate-limit IP across multi-replica Cloud Run | **Acknowledged (`TODO(security)`)** | Single-replica/low-replica Cloud Run demo scope; documented Redis/Firestore shared revocation & Cloud Armor edge rate-limiting for horizontal multi-region production. |

---

## 2. Verified Zero-Defect Controls
- **Live GCP IAM Ground-Truth Isolation:** Confirmed via live BigQuery dataset ACL & project IAM inspection that `marketing-intel-sa` has **zero** project-level `bigquery.dataViewer`/`dataEditor` roles and **zero** access to `marketing_intelligence_ground_truth`.
- **Zero Static Keys:** Zero service account JSON keys or hardcoded API keys exist anywhere in the codebase or container images.
- **Frontend XSS & Storage Hygiene:** Zero `dangerouslySetInnerHTML`, `innerHTML`, `eval`, `alert()`/`confirm()`, `localStorage`/`sessionStorage` auth tokens, or unsafe `javascript:` citation links across all React components.
- **Cardinality & Rate-Limit Protection:** 85+ randomized 404 probes cleanly collapsed to `/*` (`tracked_routes <= 20`).

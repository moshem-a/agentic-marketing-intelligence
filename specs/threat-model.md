# Security Threat Model — Agentic Marketing Intelligence Platform

**Date:** 2026-12-12  
**Security Audit Model Target:** `gemini-v4p1s-rev25-skimaki-cyber-permissive-raw-thoughts`

## 1. Component Overview
A multi-agent Marketing Intelligence platform running on Google Cloud Run (`us-central1`), reading analytical data from BigQuery (`US`) and invoking Vertex AI `gemini-4-hydrogen` (`global`). Consumers are marketing analysts, executives (`viewer`/`analyst`), platform admins (`admin`), and Google Cloud Scheduler / Pub/Sub service identities.

## 2. Entry Points and Untrusted Inputs
| Entry Point | Type | Trusted? | Validation & Controls |
|---|---|---|---|
| `POST /api/auth/login`, `/logout`, `/me` | HTTP JSON | No | Strict Pydantic (`extra="forbid"`), `scrypt` hashed credentials, CSRF token issuance, rate limiting |
| `POST /api/chat` | HTTP JSON | No | Auth required, CSRF validated, length/depth bounded, prompt-injection delimiters, read-only SQL allowlist |
| `GET /api/dashboard/*`, `/api/campaigns/*`, `/api/insights/*` | HTTP Query | No | Auth required, allowlisted enum/regex filters, strict ISO date validation (no rollover), parameterized BigQuery SQL |
| `POST /api/recommendations/{id}/decision` | HTTP JSON | No | Auth (`analyst`/`admin`), CSRF validated, state transition check, idempotency key, immutable audit record |
| `POST /api/workflows/run/{cadence}` | HTTP JSON / Pub/Sub push | Conditional | Auth (`analyst`/`admin`) + CSRF OR verified GCP OIDC JWT from Cloud Scheduler/Pub/Sub SA |
| `POST /api/synthetic/generate`, `/reset` | HTTP JSON | No | Auth (`admin` ONLY), CSRF validated, strict bounds on counts/seed, **never touches `_prod` dataset** |
| External Research Results (Agent 6) | External data | No | Tagged `source_type="external"`, treated as untrusted text (never executed as SQL/HTML), sanitized on render |
| BigQuery Text Columns (campaign/creative names) | DB rows | No | Treated as untrusted data in LLM prompts (delimited JSON) and React auto-escaped in UI |

## 3. Trust Boundaries & Auth Assumptions
- **Browser -> Next.js BFF -> FastAPI Backend:** Authenticated via HMAC-SHA256 signed `HttpOnly`, `SameSite=Lax`, `Secure` (HTTPS) session cookie (`__Host-mi_session` on HTTPS) + Double-Submit CSRF header `X-CSRF-Token`.
- **FastAPI Backend -> BigQuery & Vertex AI:** Zero-key Application Default Credentials (ADC) via dedicated least-privilege runtime SA `marketing-intel-sa@<GCP_PROJECT_ID>.iam.gserviceaccount.com`.
- **Ground-Truth Isolation Boundary:** `marketing_intelligence_ground_truth` is **strictly outside** the runtime trust zone — neither the runtime SA IAM policy nor the SQL query validator allows access. Only the offline evaluation harness (using separate admin/eval credentials) may read ground truth.
- **No Autonomous External Ad Mutation:** Agent 10 (`ActionExecutionAgent`) is strictly read-only / recommendation-only in v1; all change plans require explicit human approval and write only to internal audit tables.

## 4. Sensitive Data Paths & Privileged Actions
- **Session Signing Secret:** Multi-tier resolution (Secret Manager if enabled -> `APP_SESSION_SECRET` env var -> ephemeral CSPRNG fallback with warning in non-prod; fails closed in production if missing). Never logged or hardcoded.
- **BigQuery Query Execution (`backend/tools/bigquery_tools.py`):** Only `SELECT` statements against allowlisted datasets (`marketing_intelligence`, `marketing_intelligence_demo`, `marketing_intelligence_test`), parameterized via `QueryJobConfig(query_parameters=...)`, capped with `maximum_bytes_billed`, rejecting DML/DDL/multi-statement semicolons/comments/`ground_truth`.
- **Synthetic Data Generation (`POST /api/synthetic/generate`):** Admin-only, restricted to `marketing_intelligence`, `marketing_intelligence_demo`, `marketing_intelligence_test` — hard-blocked against any `*_prod` or `*_ground_truth` overwrite via API (ground truth written only by explicit generator flag for test/demo evaluation).

## 5. Priority Review Areas
1. **SQL Injection & Ground-Truth Leakage** in `DataIntelligenceAgent` and `bigquery_tools.py`.
2. **Prompt Injection via Chat or Synthetic Creative Text** attempting to override Validation Agent or trigger unauthorized actions.
3. **Auth / CSRF / RBAC Bypass** on recommendation approval, workflow triggers, and Synthetic Data Lab endpoints.
4. **DoS & Fail-Closed Guards**: Payload size limits (`413`), JSON recursion depth (`400`), unknown field rejection (`extra="forbid"`), malformed ISO date rejection, cardinality-safe metrics, and per-IP rate limiting (`429`).
5. **Frontend XSS & CSP**: Zero `dangerouslySetInnerHTML`, strict `Content-Security-Policy`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, and zero sensitive tokens in `localStorage`/`sessionStorage`.

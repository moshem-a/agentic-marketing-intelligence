# GCP Infrastructure Readiness & Pre-Flight Checklist

Verify these prerequisites before deploying the **Agentic Marketing Intelligence Platform** into a target Google Cloud project.

---

## 1. Authentication & Service Account Architecture

| Identity | Purpose | Required Permissions |
|---|---|---|
| Provisioning Operator (`gcloud auth login` + ADC) | One-time bootstrap (`scripts/deploy_gcp.sh` / Terraform) | Project Owner/Editor + IAM Security Admin |
| `marketing-intel-sa@<GCP_PROJECT_ID>.iam.gserviceaccount.com` | Cloud Run Backend (`marketing-intel-api`) | `roles/bigquery.jobUser`, `roles/aiplatform.user`, `roles/cloudtrace.agent`, `roles/logging.logWriter`, `roles/pubsub.publisher`; BigQuery dataset `WRITER` ONLY on operational datasets (**ZERO** access to `marketing_intelligence_ground_truth`) |
| `marketing-intel-web-sa@<GCP_PROJECT_ID>.iam.gserviceaccount.com` | Cloud Run Frontend BFF (`marketing-intel-web`) | `roles/run.invoker` on `marketing-intel-api`, `roles/logging.logWriter`, `roles/cloudtrace.agent` (**ZERO** BigQuery / Vertex AI access) |
| `marketing-intel-scheduler-sa@<GCP_PROJECT_ID>.iam.gserviceaccount.com` | Cloud Scheduler OIDC & Pub/Sub | `roles/run.invoker` on `marketing-intel-api`, `roles/pubsub.publisher` on `marketing-intel-workflows` |

> **Zero-Key Invariant:** Never create or download static JSON service account keys. All Cloud Run workloads authenticate via Workload Identity / Metadata Server Application Default Credentials (ADC).

---

## 2. Vertex AI & Gemini 4 Hydrogen Endpoint Requirement

| Endpoint | Model ID | Requirement |
|---|---|---|
| `https://aiplatform.googleapis.com` (`VERTEX_LOCATION=global`) | `gemini-4-hydrogen` | **Required.** Supports all four reasoning levels (`LOW`, `MEDIUM`, `HIGH`, `XHIGH`), structured JSON output, tool calling, streaming SSE, and Google Search grounding. |
| Regional endpoints (e.g., `us-central1`) | `gemini-4-hydrogen` | Not hosted regionally (returns HTTP 404). Always configure `VERTEX_LOCATION=global`. |

---

## 3. Required & Optional GCP Services

| Service | API Endpoint | Requirement | Notes |
|---|---|---|---|
| **BigQuery** | `bigquery.googleapis.com` | Required | Hosts `marketing_intelligence`, `_demo`, `_test`, and isolated `_ground_truth` (`US`) |
| **BigQuery Storage API** | `bigquerystorage.googleapis.com` | Required | Fast analytical reads & bulk synthetic data loads |
| **Vertex AI** | `aiplatform.googleapis.com` | Required | `gemini-4-hydrogen` inference (`global`) |
| **Cloud Run** | `run.googleapis.com` | Required | Hosts `marketing-intel-web` (BFF) and private `marketing-intel-api` |
| **Cloud Build** | `cloudbuild.googleapis.com` | Required | Remote container image builds (no local Docker required) |
| **Artifact Registry** | `artifactregistry.googleapis.com` | Required | Stores container images |
| **Pub/Sub** | `pubsub.googleapis.com` | Required | Event-driven autonomous workflow bus |
| **Cloud Scheduler** | `cloudscheduler.googleapis.com` | Required | Hourly, Daily, Weekly, and Monthly OIDC workflow triggers |
| **Cloud Logging & Trace** | `logging.googleapis.com`, `cloudtrace.googleapis.com` | Required | Structured JSON logs & OpenTelemetry spans |
| **IAM** | `iam.googleapis.com` | Required | Least-privilege service accounts & dataset ACLs |
| **Secret Manager** | `secretmanager.googleapis.com` | Optional (Recommended) | Stores `APP_SESSION_SECRET`; toggled via Terraform `enable_secret_manager=true` |
| **Cloud Workflows** | `workflows.googleapis.com` | Optional | Managed workflow orchestration alternative; toggled via `enable_workflows=true` |
| **Cloud Monitoring** | `monitoring.googleapis.com` | Optional | Automated dashboards & alerts (`infrastructure/monitoring/`); toggled via `enable_monitoring=true` |

---

## 4. Target Environment Variables

| Variable | Recommended Default |
|---|---|
| `GCP_PROJECT_ID` | `<your-gcp-project-id>` |
| `GCP_REGION` | `us-central1` |
| `VERTEX_LOCATION` | `global` |
| `BIGQUERY_LOCATION` | `US` |
| `BIGQUERY_DATASET` | `marketing_intelligence` |
| `VERTEX_MODEL_ID` | `gemini-4-hydrogen` |
| `CLOUD_RUN_REGION` | `us-central1` |
| `ENVIRONMENT` | `production` (Cloud Run) / `local` (dev) |

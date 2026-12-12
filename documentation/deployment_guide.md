# Deployment Guide — Google Cloud Platform (Customer Environment)

Deploy the entire **Agentic Marketing Intelligence Platform** into any Google Cloud Platform (GCP) project using **zero static service account keys**, least-privilege IAM, BigQuery, Vertex AI (`gemini-4-hydrogen`), Cloud Run, Pub/Sub, and Cloud Scheduler.

---

## Prerequisites

1. A Google Cloud project with **Billing enabled** and Owner/Editor + IAM Admin permissions for initial provisioning.
2. Installed CLI tools:
   - `gcloud` CLI authenticated (`gcloud auth login && gcloud auth application-default login`)
   - `python3` (3.11+)
   - Optional: `terraform` (1.6+) if deploying via IaC in `infrastructure/terraform/`
3. Access to **Vertex AI `gemini-4-hydrogen`** on the **`global`** endpoint (`VERTEX_LOCATION=global`).

---

## Option A — Automated Customer Bootstrap (`scripts/deploy_gcp.sh`)

Run the end-to-end bootstrap script to provision APIs, least-privilege service accounts, all 4 BigQuery datasets (with air-gapped Ground Truth), synthetic marketing data (50,000 users, 100 campaigns, 10 hidden scenarios), Cloud Build images, Cloud Run services, Pub/Sub, and 4 Cloud Scheduler OIDC jobs:

```bash
export GCP_PROJECT_ID="your-gcp-project-id"
export GCP_REGION="us-central1"
export BIGQUERY_LOCATION="US"

./scripts/deploy_gcp.sh
```

At completion, the script prints your live **Frontend Web URL** (`marketing-intel-web`) and confirms private IAM gating on `marketing-intel-api`.

---

## Option B — Step-by-Step Manual Deployment

### 1. Set Environment Variables

```bash
export GCP_PROJECT_ID="your-gcp-project-id"
export GCP_REGION="us-central1"
export BIGQUERY_LOCATION="US"
export REPO_NAME="cloud-run-source-deploy"
```

### 2. Enable Required GCP APIs

```bash
gcloud services enable \
  bigquery.googleapis.com \
  bigquerystorage.googleapis.com \
  aiplatform.googleapis.com \
  run.googleapis.com \
  cloudbuild.googleapis.com \
  artifactregistry.googleapis.com \
  pubsub.googleapis.com \
  cloudscheduler.googleapis.com \
  logging.googleapis.com \
  cloudtrace.googleapis.com \
  iam.googleapis.com \
  --project="${GCP_PROJECT_ID}"
```

### 3. Provision Three Isolated Least-Privilege Service Accounts (Zero Static Keys)

See `infrastructure/iam/least_privilege_policy.yaml` for the exact role specification:

```bash
# Create 3 dedicated service accounts
for sa in marketing-intel-sa marketing-intel-web-sa marketing-intel-scheduler-sa; do
  gcloud iam service-accounts create "${sa}" --project="${GCP_PROJECT_ID}" || true
done

# Backend API runtime SA (zero project-wide BigQuery dataViewer — dataset-level ACLs only)
for role in roles/bigquery.jobUser roles/aiplatform.user roles/cloudtrace.agent roles/logging.logWriter roles/pubsub.publisher; do
  gcloud projects add-iam-policy-binding "${GCP_PROJECT_ID}" \
    --member="serviceAccount:marketing-intel-sa@${GCP_PROJECT_ID}.iam.gserviceaccount.com" \
    --role="${role}"
done

# Frontend BFF SA (logging + trace only; run.invoker granted on marketing-intel-api below)
for role in roles/cloudtrace.agent roles/logging.logWriter; do
  gcloud projects add-iam-policy-binding "${GCP_PROJECT_ID}" \
    --member="serviceAccount:marketing-intel-web-sa@${GCP_PROJECT_ID}.iam.gserviceaccount.com" \
    --role="${role}"
done

# Scheduler OIDC SA
gcloud projects add-iam-policy-binding "${GCP_PROJECT_ID}" \
  --member="serviceAccount:marketing-intel-scheduler-sa@${GCP_PROJECT_ID}.iam.gserviceaccount.com" \
  --role="roles/logging.logWriter"
```

### 4. Provision BigQuery Datasets, Tables, Views & Synthetic Data

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Populate primary dataset (50,000 users, 100 campaigns, 180d, Scenarios A-J) + air-gapped Ground Truth
GCP_PROJECT_ID="${GCP_PROJECT_ID}" python -m synthetic_data.ground_truth.cli \
  --dataset marketing_intelligence \
  --users 50000 --days 180 --seed 42 --apply-ddl

# Populate isolated demo dataset (15,000 users)
GCP_PROJECT_ID="${GCP_PROJECT_ID}" python -m synthetic_data.ground_truth.cli \
  --dataset marketing_intelligence_demo \
  --users 15000 --days 180 --seed 101 --apply-ddl --no-ground-truth
```

Grant `WRITER` to `marketing-intel-sa@${GCP_PROJECT_ID}.iam.gserviceaccount.com` ONLY on `marketing_intelligence`, `marketing_intelligence_demo`, and `marketing_intelligence_test` — **never** on `marketing_intelligence_ground_truth`.

### 5. Build & Deploy Backend (`marketing-intel-api`) and Frontend BFF (`marketing-intel-web`)

```bash
# Ensure Artifact Registry repository exists
gcloud artifacts repositories create "${REPO_NAME}" \
  --repository-format=docker --location="${GCP_REGION}" --project="${GCP_PROJECT_ID}" || true

# Build & deploy private backend API (--no-allow-unauthenticated)
gcloud builds submit --config=infrastructure/cloud_run/cloudbuild.api.yaml \
  --project="${GCP_PROJECT_ID}" --substitutions="_REGION=${GCP_REGION},_REPO=${REPO_NAME},_TAG=v1" .

SESSION_SECRET=$(python3 -c "import secrets; print(secrets.token_hex(32))")
gcloud run deploy marketing-intel-api \
  --project="${GCP_PROJECT_ID}" \
  --region="${GCP_REGION}" \
  --image="${GCP_REGION}-docker.pkg.dev/${GCP_PROJECT_ID}/${REPO_NAME}/marketing-intel-api:v1" \
  --service-account="marketing-intel-sa@${GCP_PROJECT_ID}.iam.gserviceaccount.com" \
  --no-allow-unauthenticated \
  --cpu=2 --memory=2Gi --concurrency=80 --timeout=300 \
  --set-env-vars="ENVIRONMENT=production,GCP_PROJECT_ID=${GCP_PROJECT_ID},GCP_REGION=${GCP_REGION},CLOUD_RUN_REGION=${GCP_REGION},VERTEX_LOCATION=global,VERTEX_MODEL_ID=gemini-4-hydrogen,GOOGLE_GENAI_USE_VERTEXAI=true,GOOGLE_CLOUD_PROJECT=${GCP_PROJECT_ID},GOOGLE_CLOUD_LOCATION=global,BIGQUERY_LOCATION=${BIGQUERY_LOCATION},BIGQUERY_DATASET=marketing_intelligence,DEMO_AUTH_ENABLED=true,APP_SESSION_SECRET=${SESSION_SECRET}"

# Grant IAM run.invoker ONLY to web BFF SA and scheduler SA
for sa in marketing-intel-web-sa marketing-intel-scheduler-sa; do
  gcloud run services add-iam-policy-binding marketing-intel-api \
    --region="${GCP_REGION}" --project="${GCP_PROJECT_ID}" \
    --member="serviceAccount:${sa}@${GCP_PROJECT_ID}.iam.gserviceaccount.com" \
    --role="roles/run.invoker"
done

# Build & deploy Next.js 16 Frontend BFF
(cd frontend && gcloud builds submit --config=../infrastructure/cloud_run/cloudbuild.web.yaml \
  --project="${GCP_PROJECT_ID}" --substitutions="_REGION=${GCP_REGION},_REPO=${REPO_NAME},_TAG=v1" .)

API_URL=$(gcloud run services describe marketing-intel-api --region="${GCP_REGION}" --project="${GCP_PROJECT_ID}" --format='value(status.url)')
gcloud run deploy marketing-intel-web \
  --project="${GCP_PROJECT_ID}" \
  --region="${GCP_REGION}" \
  --image="${GCP_REGION}-docker.pkg.dev/${GCP_PROJECT_ID}/${REPO_NAME}/marketing-intel-web:v1" \
  --service-account="marketing-intel-web-sa@${GCP_PROJECT_ID}.iam.gserviceaccount.com" \
  --allow-unauthenticated \
  --cpu=1 --memory=1Gi --concurrency=80 --timeout=300 \
  --set-env-vars="NODE_ENV=production,ENVIRONMENT=production,BACKEND_INTERNAL_URL=${API_URL}"

# Bind exact ALLOWED_ORIGINS and CLOUD_RUN_API_URL on backend API
WEB_URL=$(gcloud run services describe marketing-intel-web --region="${GCP_REGION}" --project="${GCP_PROJECT_ID}" --format='value(status.url)')
gcloud run services update marketing-intel-api \
  --region="${GCP_REGION}" --project="${GCP_PROJECT_ID}" \
  --update-env-vars="ALLOWED_ORIGINS=${WEB_URL},CLOUD_RUN_API_URL=${API_URL}"
```

### 6. Configure Pub/Sub & 4 Autonomous Cloud Scheduler OIDC Jobs

```bash
gcloud pubsub topics create marketing-intel-workflows --project="${GCP_PROJECT_ID}" || true

for spec in "hourly:0 * * * *" "daily:0 7 * * *" "weekly:0 8 * * 1" "monthly:0 9 1 * *"; do
  CADENCE="${spec%%:*}"
  CRON="${spec#*:}"
  gcloud scheduler jobs create http "marketing-intel-workflow-${CADENCE}" \
    --project="${GCP_PROJECT_ID}" --location="${GCP_REGION}" \
    --schedule="${CRON}" --time-zone="UTC" \
    --uri="${API_URL}/api/workflows/run/${CADENCE}" \
    --http-method=POST \
    --headers="Content-Type=application/json" \
    --message-body='{"dataset":"marketing_intelligence"}' \
    --oidc-service-account-email="marketing-intel-scheduler-sa@${GCP_PROJECT_ID}.iam.gserviceaccount.com" \
    --oidc-token-audience="${API_URL}" || true
done
```

---

## Option C — Terraform Infrastructure-as-Code (`infrastructure/terraform/`)

```bash
cd infrastructure/terraform
cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars with your GCP_PROJECT_ID and Artifact Registry image URIs
terraform init
terraform plan
terraform apply
```

Optional enterprise modules (`enable_secret_manager`, `enable_workflows`, `enable_monitoring`) can be toggled cleanly in `terraform.tfvars`.

#!/usr/bin/env bash
# ==============================================================================
# Agentic Marketing Intelligence Platform — Customer GCP Bootstrap Script
# ==============================================================================
# Provisions the complete platform in any Google Cloud Platform (GCP) project:
#   1. Enables required GCP APIs
#   2. Creates 3 least-privilege Service Accounts (zero static JSON keys)
#   3. Creates Artifact Registry Docker repo
#   4. Creates 4 BigQuery datasets (17 operational tables + 2 views + air-gapped
#      Ground Truth), populates synthetic data, and enforces dataset-level ACLs
#   5. Builds & deploys private backend Cloud Run service (marketing-intel-api)
#   6. Builds & deploys public Next.js 16 BFF Cloud Run service (marketing-intel-web)
#   7. Creates Pub/Sub topic and 4 Cloud Scheduler OIDC jobs (hourly/daily/weekly/monthly)
#
# Usage:
#   export GCP_PROJECT_ID="your-gcp-project-id"
#   export GCP_REGION="us-central1"           # optional (default: us-central1)
#   export BIGQUERY_LOCATION="US"             # optional (default: US)
#   ./scripts/deploy_gcp.sh
# ==============================================================================

set -euo pipefail

# ── Configuration ─────────────────────────────────────────────────────────────
GCP_PROJECT_ID="${GCP_PROJECT_ID:-$(gcloud config get-value project 2>/dev/null || true)}"
GCP_REGION="${GCP_REGION:-us-central1}"
BIGQUERY_LOCATION="${BIGQUERY_LOCATION:-US}"
REPO_NAME="${REPO_NAME:-cloud-run-source-deploy}"
IMAGE_TAG="${IMAGE_TAG:-v1}"
VERTEX_LOCATION="${VERTEX_LOCATION:-global}"
VERTEX_MODEL_ID="${VERTEX_MODEL_ID:-gemini-4-hydrogen}"
SKIP_DATA_LOAD="${SKIP_DATA_LOAD:-false}"

if [[ -z "${GCP_PROJECT_ID}" || "${GCP_PROJECT_ID}" == "(unset)" ]]; then
  echo "ERROR: GCP_PROJECT_ID is required. Export it or configure gcloud first:" >&2
  echo "  export GCP_PROJECT_ID=\"your-gcp-project-id\"" >&2
  exit 1
fi

for cmd in gcloud python3; do
  if ! command -v "${cmd}" >/dev/null 2>&1; then
    echo "ERROR: Required CLI '${cmd}' was not found on PATH." >&2
    exit 1
  fi
done

API_SA="marketing-intel-sa@${GCP_PROJECT_ID}.iam.gserviceaccount.com"
WEB_SA="marketing-intel-web-sa@${GCP_PROJECT_ID}.iam.gserviceaccount.com"
SCHED_SA="marketing-intel-scheduler-sa@${GCP_PROJECT_ID}.iam.gserviceaccount.com"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${REPO_ROOT}"

echo "======================================================================"
echo " Agentic Marketing Intelligence Platform — GCP Deployment"
echo "======================================================================"
echo " Project:           ${GCP_PROJECT_ID}"
echo " Cloud Run Region:  ${GCP_REGION}"
echo " BigQuery Location: ${BIGQUERY_LOCATION}"
echo " Vertex AI Model:   ${VERTEX_MODEL_ID} (${VERTEX_LOCATION})"
echo " Artifact Repo:     ${REPO_NAME}:${IMAGE_TAG}"
echo "======================================================================"

# ── Step 1: Enable Required GCP APIs ──────────────────────────────────────────
echo "[1/8] Enabling required GCP APIs..."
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

# ── Step 2: Provision Three Isolated Least-Privilege Service Accounts ─────────
echo "[2/8] Provisioning least-privilege service accounts (zero static keys)..."
create_sa() {
  local sa_id="$1"
  local display="$2"
  if ! gcloud iam service-accounts describe "${sa_id}@${GCP_PROJECT_ID}.iam.gserviceaccount.com" \
      --project="${GCP_PROJECT_ID}" >/dev/null 2>&1; then
    gcloud iam service-accounts create "${sa_id}" \
      --display-name="${display}" \
      --project="${GCP_PROJECT_ID}"
  fi
}

create_sa "marketing-intel-sa" "Marketing Intelligence API Runtime SA"
create_sa "marketing-intel-web-sa" "Marketing Intelligence Web BFF SA"
create_sa "marketing-intel-scheduler-sa" "Marketing Intelligence Scheduler OIDC SA"

# Wait briefly for IAM propagation on brand-new service accounts
sleep 3

# Backend runtime SA: NO project-wide BigQuery dataViewer (dataset ACLs enforced in Step 4)
for role in \
  roles/bigquery.jobUser \
  roles/aiplatform.user \
  roles/cloudtrace.agent \
  roles/logging.logWriter \
  roles/pubsub.publisher; do
  gcloud projects add-iam-policy-binding "${GCP_PROJECT_ID}" \
    --member="serviceAccount:${API_SA}" \
    --role="${role}" \
    --condition=None \
    --quiet >/dev/null
done

# Frontend BFF SA: tracing & logging only (run.invoker bound per-service in Step 5)
for role in roles/cloudtrace.agent roles/logging.logWriter; do
  gcloud projects add-iam-policy-binding "${GCP_PROJECT_ID}" \
    --member="serviceAccount:${WEB_SA}" \
    --role="${role}" \
    --condition=None \
    --quiet >/dev/null
done

# Scheduler SA: logging only (run.invoker bound per-service in Step 5)
gcloud projects add-iam-policy-binding "${GCP_PROJECT_ID}" \
  --member="serviceAccount:${SCHED_SA}" \
  --role="roles/logging.logWriter" \
  --condition=None \
  --quiet >/dev/null

# ── Step 3: Ensure Artifact Registry Repository ───────────────────────────────
echo "[3/8] Ensuring Artifact Registry repository '${REPO_NAME}' exists..."
if ! gcloud artifacts repositories describe "${REPO_NAME}" \
    --location="${GCP_REGION}" --project="${GCP_PROJECT_ID}" >/dev/null 2>&1; then
  gcloud artifacts repositories create "${REPO_NAME}" \
    --repository-format=docker \
    --location="${GCP_REGION}" \
    --description="Agentic Marketing Intelligence container images" \
    --project="${GCP_PROJECT_ID}"
fi

# ── Step 4: Provision BigQuery Datasets, Synthetic Data & Dataset-Level ACLs ──
echo "[4/8] Setting up Python environment, BigQuery schemas, synthetic data, and dataset ACLs..."
if [[ ! -d "${REPO_ROOT}/.venv" ]]; then
  python3 -m venv "${REPO_ROOT}/.venv"
fi
"${REPO_ROOT}/.venv/bin/pip" install --quiet --upgrade pip
"${REPO_ROOT}/.venv/bin/pip" install --quiet -r "${REPO_ROOT}/requirements.txt"

if [[ "${SKIP_DATA_LOAD}" != "true" ]]; then
  echo "  -> Creating & populating primary dataset 'marketing_intelligence' (50,000 users, 100 campaigns, Scenarios A-J) + air-gapped ground truth..."
  GCP_PROJECT_ID="${GCP_PROJECT_ID}" \
  BIGQUERY_LOCATION="${BIGQUERY_LOCATION}" \
  "${REPO_ROOT}/.venv/bin/python" -m synthetic_data.ground_truth.cli \
    --dataset marketing_intelligence \
    --users 50000 --campaigns 100 --days 180 --seed 42 \
    --apply-ddl --ground-truth

  echo "  -> Creating & populating isolated demo dataset 'marketing_intelligence_demo' (15,000 users)..."
  GCP_PROJECT_ID="${GCP_PROJECT_ID}" \
  BIGQUERY_LOCATION="${BIGQUERY_LOCATION}" \
  "${REPO_ROOT}/.venv/bin/python" -m synthetic_data.ground_truth.cli \
    --dataset marketing_intelligence_demo \
    --users 15000 --campaigns 100 --days 180 --seed 101 \
    --apply-ddl --no-ground-truth

  echo "  -> Creating empty test schema 'marketing_intelligence_test'..."
  GCP_PROJECT_ID="${GCP_PROJECT_ID}" \
  BIGQUERY_LOCATION="${BIGQUERY_LOCATION}" \
  "${REPO_ROOT}/.venv/bin/python" -m synthetic_data.ground_truth.cli \
    --dataset marketing_intelligence_test \
    --only-ddl --no-ground-truth
else
  echo "  -> SKIP_DATA_LOAD=true; skipping synthetic dataset generation."
fi

echo "  -> Enforcing BigQuery dataset ACL isolation (granting WRITER only on operational datasets; zero access on ground truth)..."
GCP_PROJECT_ID="${GCP_PROJECT_ID}" \
BIGQUERY_LOCATION="${BIGQUERY_LOCATION}" \
API_SA_EMAIL="${API_SA}" \
"${REPO_ROOT}/.venv/bin/python" - <<'PY'
import os
from google.cloud import bigquery

project_id = os.environ["GCP_PROJECT_ID"]
location = os.environ["BIGQUERY_LOCATION"]
api_sa = os.environ["API_SA_EMAIL"]

client = bigquery.Client(project=project_id, location=location)

for ds_name in ("marketing_intelligence", "marketing_intelligence_demo", "marketing_intelligence_test"):
    ds = client.get_dataset(f"{project_id}.{ds_name}")
    entries = list(ds.access_entries)
    target = bigquery.AccessEntry(role="WRITER", entity_type="userByEmail", entity_id=api_sa)
    if not any(e.entity_id == api_sa and e.role == "WRITER" for e in entries):
        entries.append(target)
        ds.access_entries = entries
        client.update_dataset(ds, ["access_entries"])
        print(f"    Granted WRITER to {api_sa} on {ds_name}")
    else:
        print(f"    Verified WRITER on {ds_name}")

# Explicitly strip API SA from ground truth if ever present
gt_ref = f"{project_id}.marketing_intelligence_ground_truth"
gt_ds = client.get_dataset(gt_ref)
filtered = [e for e in gt_ds.access_entries if e.entity_id != api_sa]
if len(filtered) != len(gt_ds.access_entries):
    gt_ds.access_entries = filtered
    client.update_dataset(gt_ds, ["access_entries"])
    print(f"    Removed {api_sa} from marketing_intelligence_ground_truth")
else:
    print("    Verified air-gapped isolation on marketing_intelligence_ground_truth")
PY

# ── Step 5: Build & Deploy Private Backend API (marketing-intel-api) ──────────
echo "[5/8] Building & deploying private backend API (marketing-intel-api)..."
gcloud builds submit \
  --config="infrastructure/cloud_run/cloudbuild.api.yaml" \
  --project="${GCP_PROJECT_ID}" \
  --substitutions="_REGION=${GCP_REGION},_REPO=${REPO_NAME},_TAG=${IMAGE_TAG}" \
  .

SESSION_SECRET="${APP_SESSION_SECRET:-$(python3 -c 'import secrets; print(secrets.token_hex(32))')}"
API_IMAGE="${GCP_REGION}-docker.pkg.dev/${GCP_PROJECT_ID}/${REPO_NAME}/marketing-intel-api:${IMAGE_TAG}"

gcloud run deploy marketing-intel-api \
  --project="${GCP_PROJECT_ID}" \
  --region="${GCP_REGION}" \
  --image="${API_IMAGE}" \
  --service-account="${API_SA}" \
  --no-allow-unauthenticated \
  --cpu=2 --memory=2Gi --concurrency=80 --timeout=300 \
  --min-instances=0 --max-instances=5 \
  --set-env-vars="ENVIRONMENT=production,GCP_PROJECT_ID=${GCP_PROJECT_ID},GCP_REGION=${GCP_REGION},CLOUD_RUN_REGION=${GCP_REGION},VERTEX_LOCATION=${VERTEX_LOCATION},VERTEX_MODEL_ID=${VERTEX_MODEL_ID},GOOGLE_GENAI_USE_VERTEXAI=true,GOOGLE_CLOUD_PROJECT=${GCP_PROJECT_ID},GOOGLE_CLOUD_LOCATION=${VERTEX_LOCATION},BIGQUERY_LOCATION=${BIGQUERY_LOCATION},BIGQUERY_DATASET=marketing_intelligence,DEMO_AUTH_ENABLED=true,APP_SESSION_SECRET=${SESSION_SECRET}"

for invoker in "${WEB_SA}" "${SCHED_SA}"; do
  gcloud run services add-iam-policy-binding marketing-intel-api \
    --region="${GCP_REGION}" \
    --project="${GCP_PROJECT_ID}" \
    --member="serviceAccount:${invoker}" \
    --role="roles/run.invoker" \
    --quiet >/dev/null
done

API_URL="$(gcloud run services describe marketing-intel-api \
  --region="${GCP_REGION}" --project="${GCP_PROJECT_ID}" --format='value(status.url)')"
echo "  -> Private Backend API deployed: ${API_URL}"

# ── Step 6: Build & Deploy Frontend BFF (marketing-intel-web) ─────────────────
echo "[6/8] Building & deploying Next.js 16 Frontend BFF (marketing-intel-web)..."
(
  cd "${REPO_ROOT}/frontend"
  gcloud builds submit \
    --config="../infrastructure/cloud_run/cloudbuild.web.yaml" \
    --project="${GCP_PROJECT_ID}" \
    --substitutions="_REGION=${GCP_REGION},_REPO=${REPO_NAME},_TAG=${IMAGE_TAG}" \
    .
)

WEB_IMAGE="${GCP_REGION}-docker.pkg.dev/${GCP_PROJECT_ID}/${REPO_NAME}/marketing-intel-web:${IMAGE_TAG}"

gcloud run deploy marketing-intel-web \
  --project="${GCP_PROJECT_ID}" \
  --region="${GCP_REGION}" \
  --image="${WEB_IMAGE}" \
  --service-account="${WEB_SA}" \
  --allow-unauthenticated \
  --cpu=1 --memory=1Gi --concurrency=80 --timeout=300 \
  --min-instances=0 --max-instances=5 \
  --set-env-vars="NODE_ENV=production,ENVIRONMENT=production,BACKEND_INTERNAL_URL=${API_URL}"

WEB_URL="$(gcloud run services describe marketing-intel-web \
  --region="${GCP_REGION}" --project="${GCP_PROJECT_ID}" --format='value(status.url)')"
echo "  -> Frontend Web BFF deployed: ${WEB_URL}"

# ── Step 7: Lock Exact CORS Origin & OIDC Audience on Backend API ─────────────
echo "[7/8] Updating ALLOWED_ORIGINS and CLOUD_RUN_API_URL on marketing-intel-api..."
gcloud run services update marketing-intel-api \
  --region="${GCP_REGION}" \
  --project="${GCP_PROJECT_ID}" \
  --update-env-vars="ALLOWED_ORIGINS=${WEB_URL},CLOUD_RUN_API_URL=${API_URL}" \
  --quiet

# ── Step 8: Configure Pub/Sub Topic & 4 Cloud Scheduler OIDC Jobs ─────────────
echo "[8/8] Provisioning Pub/Sub topic & 4 autonomous Cloud Scheduler OIDC jobs..."
if ! gcloud pubsub topics describe marketing-intel-workflows --project="${GCP_PROJECT_ID}" >/dev/null 2>&1; then
  gcloud pubsub topics create marketing-intel-workflows --project="${GCP_PROJECT_ID}"
fi

for spec in \
  "hourly:0 * * * *" \
  "daily:0 7 * * *" \
  "weekly:0 8 * * 1" \
  "monthly:0 9 1 * *"; do
  CADENCE="${spec%%:*}"
  CRON="${spec#*:}"
  JOB_NAME="marketing-intel-workflow-${CADENCE}"

  if gcloud scheduler jobs describe "${JOB_NAME}" \
      --location="${GCP_REGION}" --project="${GCP_PROJECT_ID}" >/dev/null 2>&1; then
    gcloud scheduler jobs update http "${JOB_NAME}" \
      --project="${GCP_PROJECT_ID}" --location="${GCP_REGION}" \
      --schedule="${CRON}" --time-zone="UTC" \
      --uri="${API_URL}/api/workflows/run/${CADENCE}" \
      --http-method=POST \
      --headers="Content-Type=application/json" \
      --message-body='{"dataset":"marketing_intelligence"}' \
      --oidc-service-account-email="${SCHED_SA}" \
      --oidc-token-audience="${API_URL}" \
      --quiet >/dev/null
  else
    gcloud scheduler jobs create http "${JOB_NAME}" \
      --project="${GCP_PROJECT_ID}" --location="${GCP_REGION}" \
      --schedule="${CRON}" --time-zone="UTC" \
      --uri="${API_URL}/api/workflows/run/${CADENCE}" \
      --http-method=POST \
      --headers="Content-Type=application/json" \
      --message-body='{"dataset":"marketing_intelligence"}' \
      --oidc-service-account-email="${SCHED_SA}" \
      --oidc-token-audience="${API_URL}" \
      --quiet >/dev/null
  fi
  echo "  -> Configured Cloud Scheduler job: ${JOB_NAME} (${CRON} UTC)"
done

echo ""
echo "======================================================================"
echo " Deployment Complete!"
echo "======================================================================"
echo " Live Web Application:        ${WEB_URL}"
echo " Interactive Architecture:    ${WEB_URL}/presentation"
echo " Private Backend API (IAM):   ${API_URL}"
echo ""
echo " Quick verification:"
echo "   1. Open ${WEB_URL} in your browser and select a workspace role."
echo "   2. Ask the AI Analyst: 'Which campaigns should we stop and why?'"
echo "   3. Run offline evaluation against hidden ground truth:"
echo "      GCP_PROJECT_ID=${GCP_PROJECT_ID} .venv/bin/python -m evaluation.scenario_tests.evaluator"
echo "======================================================================"

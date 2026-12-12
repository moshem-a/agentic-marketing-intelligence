terraform {
  required_version = ">= 1.7.0"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = ">= 5.40.0, < 7.0.0"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

locals {
  common_labels = {
    app         = "marketing-intelligence-platform"
    environment = var.environment
    managed_by  = "terraform"
    model       = "gemini-4-hydrogen"
  }

  # ZERO project-level BigQuery dataViewer/dataEditor roles!
  api_sa_project_roles = toset([
    "roles/bigquery.jobUser",
    "roles/aiplatform.user",
    "roles/cloudtrace.agent",
    "roles/logging.logWriter",
    "roles/pubsub.publisher",
  ])

  web_sa_project_roles = toset([
    "roles/cloudtrace.agent",
    "roles/logging.logWriter",
  ])

  scheduler_sa_project_roles = toset([
    "roles/logging.logWriter",
  ])

  workflow_schedules = {
    hourly = {
      schedule    = "0 * * * *"
      description = "Hourly proactive anomaly & fraud monitoring workflow"
    }
    daily = {
      schedule    = "0 7 * * *"
      description = "Daily executive performance digest, creative fatigue & ROAS analysis"
    }
    weekly = {
      schedule    = "0 8 * * 1"
      description = "Weekly cohort LTV, attribution lag, and budget optimization workflow"
    }
    monthly = {
      schedule    = "0 9 1 * *"
      description = "Monthly strategic forecast, experiment portfolio, and channel mix review"
    }
  }
}

resource "google_service_account" "api_runtime" {
  account_id   = "marketing-intel-sa"
  display_name = "Marketing Intelligence API Runtime SA"
  description  = "Least-privilege runtime SA for marketing-intel-api (zero access to ground_truth)."
}

resource "google_service_account" "web_runtime" {
  account_id   = "marketing-intel-web-sa"
  display_name = "Marketing Intelligence Web BFF Runtime SA"
  description  = "Least-privilege runtime SA for marketing-intel-web Next.js BFF; zero BigQuery/Vertex access."
}

resource "google_service_account" "scheduler" {
  account_id   = "marketing-intel-scheduler-sa"
  display_name = "Marketing Intelligence Scheduler & Pub/Sub Invoker SA"
  description  = "Dedicated OIDC identity for Cloud Scheduler, Pub/Sub push delivery, and Cloud Workflows."
}

resource "google_project_iam_member" "api_runtime_roles" {
  for_each = local.api_sa_project_roles
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${google_service_account.api_runtime.email}"
}

resource "google_project_iam_member" "web_runtime_roles" {
  for_each = local.web_sa_project_roles
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${google_service_account.web_runtime.email}"
}

resource "google_project_iam_member" "scheduler_roles" {
  for_each = local.scheduler_sa_project_roles
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${google_service_account.scheduler.email}"
}

resource "google_bigquery_dataset" "primary" {
  dataset_id    = "marketing_intelligence"
  friendly_name = "Marketing Intelligence (Primary)"
  location      = var.bigquery_location
  labels        = local.common_labels
  access {
    role          = "OWNER"
    special_group = "projectOwners"
  }
  access {
    role          = "roles/bigquery.dataEditor"
    user_by_email = google_service_account.api_runtime.email
  }
}

resource "google_bigquery_dataset" "demo" {
  dataset_id    = "marketing_intelligence_demo"
  friendly_name = "Marketing Intelligence (Demo Sandbox)"
  location      = var.bigquery_location
  labels        = merge(local.common_labels, { tier = "demo" })
  access {
    role          = "OWNER"
    special_group = "projectOwners"
  }
  access {
    role          = "roles/bigquery.dataEditor"
    user_by_email = google_service_account.api_runtime.email
  }
}

resource "google_bigquery_dataset" "test" {
  dataset_id    = "marketing_intelligence_test"
  friendly_name = "Marketing Intelligence (Test)"
  location      = var.bigquery_location
  labels        = merge(local.common_labels, { tier = "test" })
  access {
    role          = "OWNER"
    special_group = "projectOwners"
  }
  access {
    role          = "roles/bigquery.dataEditor"
    user_by_email = google_service_account.api_runtime.email
  }
}

# Strictly isolated ground-truth dataset: ZERO runtime SA bindings
resource "google_bigquery_dataset" "ground_truth" {
  dataset_id    = "marketing_intelligence_ground_truth"
  friendly_name = "Marketing Intelligence (Isolated Ground Truth)"
  location      = var.bigquery_location
  labels        = merge(local.common_labels, { tier = "isolated-ground-truth" })
  access {
    role          = "OWNER"
    special_group = "projectOwners"
  }
  dynamic "access" {
    for_each = var.eval_harness_principal != "" ? [var.eval_harness_principal] : []
    content {
      role          = "roles/bigquery.dataViewer"
      user_by_email = access.value
    }
  }
}

resource "google_secret_manager_secret" "app_session_secret" {
  count     = var.enable_secret_manager ? 1 : 0
  secret_id = "marketing-intel-app-session-secret"
  labels    = local.common_labels
  replication {
    auto {}
  }
}

resource "google_secret_manager_secret_iam_member" "api_session_secret_accessor" {
  count     = var.enable_secret_manager ? 1 : 0
  project   = var.project_id
  secret_id = google_secret_manager_secret.app_session_secret[0].secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.api_runtime.email}"
}

resource "google_pubsub_topic" "workflows_dlq" {
  name   = "${var.pubsub_workflow_topic}-dlq"
  labels = local.common_labels
}

resource "google_pubsub_topic" "workflows" {
  name   = var.pubsub_workflow_topic
  labels = local.common_labels
}

resource "google_pubsub_topic_iam_member" "scheduler_publishes_workflows" {
  project = var.project_id
  topic   = google_pubsub_topic.workflows.name
  role    = "roles/pubsub.publisher"
  member  = "serviceAccount:${google_service_account.scheduler.email}"
}

resource "google_cloud_run_v2_service" "api" {
  name                = "marketing-intel-api"
  location            = var.region
  ingress             = "INGRESS_TRAFFIC_ALL"
  deletion_protection = false
  labels              = local.common_labels

  template {
    service_account                  = google_service_account.api_runtime.email
    max_instance_request_concurrency = 80
    timeout                          = "300s"

    scaling {
      min_instance_count = var.api_min_instances
      max_instance_count = var.api_max_instances
    }

    containers {
      image = var.api_image
      ports { container_port = 8080 }
      resources {
        limits            = { cpu = "2", memory = "2Gi" }
        cpu_idle          = true
        startup_cpu_boost = true
      }

      env { name = "GCP_PROJECT_ID" value = var.project_id }
      env { name = "GCP_REGION" value = var.region }
      env { name = "CLOUD_RUN_REGION" value = var.region }
      env { name = "VERTEX_LOCATION" value = var.vertex_location }
      env { name = "VERTEX_MODEL_ID" value = var.vertex_model_id }
      env { name = "GOOGLE_GENAI_USE_VERTEXAI" value = "true" }
      env { name = "GOOGLE_CLOUD_PROJECT" value = var.project_id }
      env { name = "GOOGLE_CLOUD_LOCATION" value = var.vertex_location }
      env { name = "BIGQUERY_LOCATION" value = var.bigquery_location }
      env { name = "BIGQUERY_DATASET" value = google_bigquery_dataset.primary.dataset_id }
      env { name = "BIGQUERY_DEMO_DATASET" value = google_bigquery_dataset.demo.dataset_id }
      env { name = "BIGQUERY_TEST_DATASET" value = google_bigquery_dataset.test.dataset_id }
      env { name = "ENVIRONMENT" value = var.environment }
      env { name = "DEMO_AUTH_ENABLED" value = "false" }
      env { name = "RUNTIME_SERVICE_ACCOUNT" value = google_service_account.api_runtime.email }
      env { name = "PUBSUB_WORKFLOW_TOPIC" value = google_pubsub_topic.workflows.name }
      env { name = "BQ_MAX_BYTES_BILLED" value = tostring(var.bq_max_bytes_billed) }

      dynamic "env" {
        for_each = var.enable_secret_manager ? [1] : []
        content {
          name = "APP_SESSION_SECRET"
          value_source {
            secret_key_ref {
              secret  = google_secret_manager_secret.app_session_secret[0].secret_id
              version = "latest"
            }
          }
        }
      }

      startup_probe {
        initial_delay_seconds = 5
        timeout_seconds       = 5
        period_seconds        = 10
        failure_threshold     = 6
        http_get { path = var.api_health_path port = 8080 }
      }
      liveness_probe {
        timeout_seconds   = 5
        period_seconds    = 30
        failure_threshold = 3
        http_get { path = var.api_health_path port = 8080 }
      }
    }
  }
}

resource "google_cloud_run_v2_service" "web" {
  name                = "marketing-intel-web"
  location            = var.region
  ingress             = "INGRESS_TRAFFIC_ALL"
  deletion_protection = false
  labels              = local.common_labels

  template {
    service_account                  = google_service_account.web_runtime.email
    max_instance_request_concurrency = 80
    timeout                          = "120s"
    scaling {
      min_instance_count = var.web_min_instances
      max_instance_count = var.web_max_instances
    }
    containers {
      image = var.web_image
      ports { container_port = 3000 }
      resources {
        limits            = { cpu = "1", memory = "1Gi" }
        cpu_idle          = true
        startup_cpu_boost = true
      }
      env { name = "NODE_ENV" value = "production" }
      env { name = "ENVIRONMENT" value = var.environment }
      env { name = "BACKEND_INTERNAL_URL" value = google_cloud_run_v2_service.api.uri }
    }
  }
}

resource "google_cloud_run_v2_service_iam_member" "web_invokes_api" {
  project  = var.project_id
  location = google_cloud_run_v2_service.api.location
  name     = google_cloud_run_v2_service.api.name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.web_runtime.email}"
}

resource "google_cloud_run_v2_service_iam_member" "scheduler_invokes_api" {
  project  = var.project_id
  location = google_cloud_run_v2_service.api.location
  name     = google_cloud_run_v2_service.api.name
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.scheduler.email}"
}

resource "google_cloud_run_v2_service_iam_member" "web_public_invoker" {
  count    = var.allow_unauthenticated_web ? 1 : 0
  project  = var.project_id
  location = google_cloud_run_v2_service.web.location
  name     = google_cloud_run_v2_service.web.name
  role     = "roles/run.invoker"
  member   = "allUsers"
}

resource "google_pubsub_subscription" "workflows_push" {
  name                 = "${var.pubsub_workflow_topic}-push"
  topic                = google_pubsub_topic.workflows.id
  ack_deadline_seconds = 300
  labels               = local.common_labels
  push_config {
    push_endpoint = "${google_cloud_run_v2_service.api.uri}/api/workflows/pubsub"
    oidc_token {
      service_account_email = google_service_account.scheduler.email
      audience              = google_cloud_run_v2_service.api.uri
    }
  }
  dead_letter_policy {
    dead_letter_topic     = google_pubsub_topic.workflows_dlq.id
    max_delivery_attempts = 5
  }
}

resource "google_cloud_scheduler_job" "autonomous_workflows" {
  for_each         = local.workflow_schedules
  name             = "marketing-intel-workflow-${each.key}"
  description      = each.value.description
  region           = var.region
  schedule         = each.value.schedule
  time_zone        = "Etc/UTC"
  attempt_deadline = "320s"
  retry_config {
    retry_count          = 3
    min_backoff_duration = "10s"
    max_backoff_duration = "300s"
    max_doublings        = 3
  }
  http_target {
    http_method = "POST"
    uri         = "${google_cloud_run_v2_service.api.uri}/api/workflows/run/${each.key}"
    headers     = { "Content-Type" = "application/json" }
    body        = base64encode(jsonencode({ trigger_source = "cloud_scheduler", force = false }))
    oidc_token {
      service_account_email = google_service_account.scheduler.email
      audience              = google_cloud_run_v2_service.api.uri
    }
  }
}

resource "google_workflows_workflow" "autonomous_orchestrator" {
  count           = var.enable_workflows ? 1 : 0
  name            = "marketing-intel-autonomous-orchestrator"
  region          = var.region
  service_account = google_service_account.scheduler.id
  source_contents = file("${path.module}/../cloud_run/workflows.yaml")
}

resource "google_monitoring_dashboard" "marketing_intel" {
  count          = var.enable_monitoring ? 1 : 0
  dashboard_json = jsonencode(jsondecode(file("${path.module}/../monitoring/alerts_and_dashboard.json")).dashboard)
}

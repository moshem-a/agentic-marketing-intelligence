variable "project_id" {
  description = "Target Google Cloud project ID."
  type        = string
}

variable "region" {
  description = "Primary GCP compute region for Cloud Run, Artifact Registry, and Cloud Scheduler."
  type        = string
  default     = "us-central1"
}

variable "bigquery_location" {
  description = "BigQuery multi-region location for all analytical datasets."
  type        = string
  default     = "US"
}

variable "environment" {
  description = "Deployment environment label (production, staging, dev)."
  type        = string
  default     = "production"

  validation {
    condition     = contains(["production", "staging", "dev"], var.environment)
    error_message = "environment must be one of: production, staging, dev."
  }
}

variable "vertex_location" {
  description = "Vertex AI endpoint location. Gemini 4 Hydrogen requires 'global'."
  type        = string
  default     = "global"

  validation {
    condition     = var.vertex_location == "global"
    error_message = "Gemini 4 Hydrogen is hosted on the Vertex AI 'global' endpoint."
  }
}

variable "vertex_model_id" {
  description = "Primary Vertex AI Gemini v4+ model identifier."
  type        = string
  default     = "gemini-4-hydrogen"
}

variable "api_image" {
  description = "Artifact Registry container image URI for marketing-intel-api."
  type        = string
}

variable "web_image" {
  description = "Artifact Registry container image URI for marketing-intel-web."
  type        = string
}

variable "api_health_path" {
  description = "HTTP liveness probe path exposed by marketing-intel-api."
  type        = string
  default     = "/healthz"
}

variable "api_min_instances" {
  type    = number
  default = 0
}

variable "api_max_instances" {
  type    = number
  default = 10
}

variable "web_min_instances" {
  type    = number
  default = 0
}

variable "web_max_instances" {
  type    = number
  default = 10
}

variable "bq_max_bytes_billed" {
  type    = number
  default = 500000000
}

variable "pubsub_workflow_topic" {
  type    = string
  default = "marketing-intel-workflows"
}

variable "allowed_origins" {
  type    = string
  default = ""
}

variable "allow_unauthenticated_web" {
  type    = bool
  default = true
}

variable "allow_unauthenticated_api" {
  type    = bool
  default = false
}

variable "eval_harness_principal" {
  description = "Offline evaluation principal allowed read access to marketing_intelligence_ground_truth. NEVER marketing-intel-sa."
  type        = string
  default     = ""

  validation {
    condition     = !can(regex("marketing-intel-sa@", var.eval_harness_principal))
    error_message = "Security invariant violated: marketing-intel-sa must NEVER access marketing_intelligence_ground_truth."
  }
}

# Phase 0 Disabled-API Feature Toggles (documented in documentation/gcp_readiness_report.md)
variable "enable_secret_manager" {
  type    = bool
  default = false
}

variable "enable_workflows" {
  type    = bool
  default = false
}

variable "enable_monitoring" {
  type    = bool
  default = false
}

variable "notification_channels" {
  type    = list(string)
  default = []
}

output "api_service_url" {
  value = google_cloud_run_v2_service.api.uri
}
output "web_service_url" {
  value = google_cloud_run_v2_service.web.uri
}
output "service_accounts" {
  value = {
    api_runtime = google_service_account.api_runtime.email
    web_runtime = google_service_account.web_runtime.email
    scheduler   = google_service_account.scheduler.email
  }
}
output "bigquery_datasets" {
  value = {
    primary               = google_bigquery_dataset.primary.dataset_id
    demo                  = google_bigquery_dataset.demo.dataset_id
    test                  = google_bigquery_dataset.test.dataset_id
    isolated_ground_truth = google_bigquery_dataset.ground_truth.dataset_id
  }
}
output "pubsub_topics" {
  value = {
    workflows = google_pubsub_topic.workflows.id
    dlq       = google_pubsub_topic.workflows_dlq.id
  }
}
output "scheduler_jobs" {
  value = { for k, job in google_cloud_scheduler_job.autonomous_workflows : k => job.name }
}

output "service_account_email" {
  description = "Least-privilege runtime service account for TripBuddy."
  value       = google_service_account.agent_runtime.email
}

output "artifact_registry_repo" {
  description = "Artifact Registry repository name."
  value       = google_artifact_registry_repository.tripbuddy.name
}

output "cloud_run_service_uri" {
  description = "Deployed Cloud Run service URL."
  value       = google_cloud_run_v2_service.tripbuddy.uri
}

output "secret_manager_secret_id" {
  description = "Secret Manager resource ID for the Gemini API key."
  value       = google_secret_manager_secret.gemini_api_key.id
}

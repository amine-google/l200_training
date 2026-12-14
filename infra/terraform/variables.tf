variable "project_id" {
  description = "Google Cloud project ID for deploying TripBuddy."
  type        = string
}

variable "region" {
  description = "Google Cloud region for Cloud Run, Vertex AI, and Artifact Registry."
  type        = string
  default     = "us-central1"
}

variable "service_name" {
  description = "Logical name of the TripBuddy service."
  type        = string
  default     = "tripbuddy-agent"
}

variable "container_image" {
  description = "Container image URI built and pushed to Artifact Registry."
  type        = string
  default     = "us-central1-docker.pkg.dev/example-project/tripbuddy/tripbuddy-agent:latest"
}

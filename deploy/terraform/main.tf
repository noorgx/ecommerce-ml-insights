# Google Cloud Run: private scoring API, public Streamlit app, images in Artifact Registry.
# Validated in CI; not applied (paid). Both services scale to zero when idle.
terraform {
  required_version = ">= 1.9"
  required_providers {
    google = { source = "hashicorp/google", version = "~> 8.12" }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

resource "google_project_service" "apis" {
  for_each           = toset(["run.googleapis.com", "artifactregistry.googleapis.com", "iam.googleapis.com"])
  service            = each.value
  disable_on_destroy = false
}

resource "google_artifact_registry_repository" "images" {
  repository_id = "shopml"
  format        = "DOCKER"
  location      = var.region
  cleanup_policies {
    id     = "keep-last-10"
    action = "KEEP"
    most_recent_versions { keep_count = 10 }
  }
  depends_on = [google_project_service.apis]
}

resource "google_service_account" "api" {
  account_id   = "shopml-api"
  display_name = "shopml scoring API"
}

resource "google_service_account" "app" {
  account_id   = "shopml-app"
  display_name = "shopml Streamlit app"
}

locals {
  registry = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.images.repository_id}"
}

resource "google_cloud_run_v2_service" "api" {
  name                = "shopml-api"
  location            = var.region
  ingress             = "INGRESS_TRAFFIC_ALL"
  deletion_protection = false

  template {
    service_account                  = google_service_account.api.email
    max_instance_request_concurrency = 40
    scaling {
      min_instance_count = 0
      max_instance_count = var.api_max_instances
    }
    containers {
      image = "${local.registry}/api:${var.image_tag}"
      ports { container_port = 8000 }
      resources {
        limits            = { cpu = "1", memory = "1Gi" }
        cpu_idle          = true
        startup_cpu_boost = true
      }
      startup_probe {
        http_get { path = "/health" }
        period_seconds    = 3
        failure_threshold = 20
      }
      liveness_probe {
        http_get { path = "/health" }
        period_seconds = 30
      }
    }
  }
  depends_on = [google_project_service.apis]
}

resource "google_cloud_run_v2_service" "app" {
  name                = "shopml-app"
  location            = var.region
  ingress             = "INGRESS_TRAFFIC_ALL"
  deletion_protection = false

  template {
    service_account  = google_service_account.app.email
    session_affinity = true # Streamlit keeps a websocket per session
    scaling {
      min_instance_count = 0
      max_instance_count = 3
    }
    containers {
      image = "${local.registry}/app:${var.image_tag}"
      ports { container_port = 8501 }
      env {
        name  = "SHOPML_API_URL"
        value = google_cloud_run_v2_service.api.uri
      }
      resources {
        limits   = { cpu = "1", memory = "1Gi" }
        cpu_idle = true
      }
    }
  }
}

# The API is private: only the app's service account may call it.
resource "google_cloud_run_v2_service_iam_member" "app_calls_api" {
  name     = google_cloud_run_v2_service.api.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.app.email}"
}

resource "google_cloud_run_v2_service_iam_member" "app_public" {
  count    = var.app_public ? 1 : 0
  name     = google_cloud_run_v2_service.app.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "allUsers"
}

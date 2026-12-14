output "api_url" {
  value = google_cloud_run_v2_service.api.uri
}

output "app_url" {
  value = google_cloud_run_v2_service.app.uri
}

output "registry" {
  value = local.registry
}

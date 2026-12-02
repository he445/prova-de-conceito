output "service_url" {
  description = "Endereço do web app."
  value       = google_cloud_run_v2_service.qa.uri
}

output "image_repository" {
  description = "Onde a entrega contínua publica as imagens."
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.qa.repository_id}/qa-digitalizacao"
}

output "github_variables" {
  description = "Variáveis do repositório no GitHub (Settings > Secrets and variables > Actions > Variables)."
  value = {
    GCP_PROJECT_ID       = var.project_id
    GCP_REGION           = var.region
    GCP_SERVICE          = google_cloud_run_v2_service.qa.name
    GCP_IMAGE_REPOSITORY = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.qa.repository_id}/qa-digitalizacao"
    GCP_WIF_PROVIDER     = google_iam_workload_identity_pool_provider.github.name
    GCP_DEPLOY_SA        = google_service_account.deploy.email
    GCP_SQL_INSTANCE     = google_sql_database_instance.qa.name
  }
}

output "database_connection_name" {
  description = "Conexão do Cloud SQL (para o Cloud SQL Auth Proxy na manutenção)."
  value       = google_sql_database_instance.qa.connection_name
}

output "buckets" {
  description = "Buckets por papel; a digitalizadora grava em lotes."
  value       = { for k, b in google_storage_bucket.qa : k => b.name }
}

output "api_token_secret" {
  description = "Segredo com o token de acesso que os conferentes digitam na entrada."
  value       = google_secret_manager_secret.qa["api-token"].secret_id
}

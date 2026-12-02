# Contas de serviço com o mínimo de permissão (ADR-0035).

# Quem roda o motor no Cloud Run.
resource "google_service_account" "run" {
  account_id   = "${local.prefix}-motor"
  display_name = "Motor do QA de digitalização (Cloud Run)"
}

# Quem implanta pela entrega contínua (GitHub Actions, sem chave: Workload Identity).
resource "google_service_account" "deploy" {
  account_id   = "${local.prefix}-deploy"
  display_name = "Implantação do QA de digitalização (GitHub Actions)"
}

resource "google_project_iam_member" "run" {
  for_each = toset([
    "roles/cloudsql.client",       # conexão nativa do Cloud Run com o Cloud SQL
    "roles/logging.logWriter",     # log em JSON
    "roles/monitoring.metricWriter",
    "roles/cloudtrace.agent",
  ])

  project = var.project_id
  role    = each.value
  member  = "serviceAccount:${google_service_account.run.email}"
}

# Backup do Cloud SQL antes de cada implantação, sem dar ao deploy a edição do banco.
resource "google_project_iam_custom_role" "deploy_backup" {
  role_id     = replace("${local.prefix}_backup_antes_da_implantacao", "-", "_")
  title       = "Backup do QA antes da implantação"
  description = "Criar e consultar backups do Cloud SQL do QA."
  permissions = [
    "cloudsql.backupRuns.create",
    "cloudsql.backupRuns.get",
    "cloudsql.backupRuns.list",
    "cloudsql.instances.get",
  ]
}

resource "google_project_iam_member" "deploy_backup" {
  project = var.project_id
  role    = google_project_iam_custom_role.deploy_backup.id
  member  = "serviceAccount:${google_service_account.deploy.email}"
}

resource "google_artifact_registry_repository_iam_member" "deploy_push" {
  location   = google_artifact_registry_repository.qa.location
  repository = google_artifact_registry_repository.qa.name
  role       = "roles/artifactregistry.writer"
  member     = "serviceAccount:${google_service_account.deploy.email}"
}

resource "google_artifact_registry_repository_iam_member" "run_pull" {
  location   = google_artifact_registry_repository.qa.location
  repository = google_artifact_registry_repository.qa.name
  role       = "roles/artifactregistry.reader"
  member     = "serviceAccount:${google_service_account.run.email}"
}

resource "google_cloud_run_v2_service_iam_member" "deploy" {
  name     = google_cloud_run_v2_service.qa.name
  location = google_cloud_run_v2_service.qa.location
  role     = "roles/run.developer"
  member   = "serviceAccount:${google_service_account.deploy.email}"
}

# O deploy cria revisões que rodam como a conta do motor.
resource "google_service_account_iam_member" "deploy_acts_as_run" {
  service_account_id = google_service_account.run.name
  role               = "roles/iam.serviceAccountUser"
  member             = "serviceAccount:${google_service_account.deploy.email}"
}

resource "google_cloud_run_v2_service_iam_member" "public" {
  count = var.public_access ? 1 : 0

  name     = google_cloud_run_v2_service.qa.name
  location = google_cloud_run_v2_service.qa.location
  role     = "roles/run.invoker"
  member   = "allUsers"
}

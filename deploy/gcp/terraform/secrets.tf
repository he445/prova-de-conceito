# Segredos no Secret Manager, replicados só na região (dados no Brasil). O Cloud Run os
# lê como variáveis de ambiente na abertura de cada instância. O valor também fica no
# estado do Terraform: o bucket do estado é privado e versionado (ADR-0035).

resource "random_password" "api_token" {
  length  = 48
  special = false
}

resource "random_password" "db" {
  length  = 40
  special = false
}

locals {
  # O hash é sensível; só o "tem ou não tem" decide quais segredos existem.
  admin_enabled = nonsensitive(var.admin_token_hash != "")
  secret_names  = concat(["api-token", "database-password"], local.admin_enabled ? ["admin-token-hash"] : [])
  secret_values = {
    "api-token"         = random_password.api_token.result
    "database-password" = random_password.db.result
    "admin-token-hash"  = var.admin_token_hash
  }
}

resource "google_secret_manager_secret" "qa" {
  for_each = toset(local.secret_names)

  secret_id = "${local.prefix}-${each.value}"

  replication {
    user_managed {
      replicas {
        location = var.region
      }
    }
  }

  depends_on = [google_project_service.apis]
}

resource "google_secret_manager_secret_version" "qa" {
  for_each = google_secret_manager_secret.qa

  secret      = each.value.id
  secret_data = local.secret_values[each.key]
}

resource "google_secret_manager_secret_iam_member" "run" {
  for_each = google_secret_manager_secret.qa

  secret_id = each.value.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.run.email}"
}

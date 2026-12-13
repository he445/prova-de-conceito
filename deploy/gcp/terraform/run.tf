# O web app no Cloud Run (ADR-0034, ADR-0035): motor e interface na mesma origem.
locals {
  mounts = {
    dados      = "/mnt/dados"
    lotes      = "/mnt/lotes"
    relatorios = "/mnt/relatorios"
    saida      = "/mnt/saida"
  }
  env = {
    QA_MODE                 = "server"
    QA_DATABASE_URL         = "postgresql://${google_sql_user.qa.name}@/${google_sql_database.qa.name}?host=/cloudsql/${google_sql_database_instance.qa.connection_name}"
    QA_DATA_DIR             = local.mounts.dados
    QA_TEMP_DIR             = "/tmp/qa"
    QA_ALLOWED_ROOTS        = local.mounts.lotes
    QA_REPORTS_DIR          = local.mounts.relatorios
    QA_OUTPUT_DIR           = local.mounts.saida
    QA_RETENTION_DAYS       = tostring(var.retention_days)
    QA_BATCH_SETTLE_SECONDS = tostring(var.batch_settle_seconds)
    QA_WORKERS              = var.workers
    QA_MAX_UPLOAD_MB        = "30" # o Cloud Run limita o corpo do pedido HTTP/1 a 32 MiB
    QA_LOG_FORMAT           = "json"
    QA_CORS_ORIGINS         = join(",", var.cors_origins) # interface na Vercel
  }
  secret_env = merge(
    {
      QA_API_TOKEN         = "api-token"
      QA_DATABASE_PASSWORD = "database-password"
    },
    local.admin_enabled ? { QA_ADMIN_TOKEN_HASH = "admin-token-hash" } : {}
  )
}

resource "google_cloud_run_v2_service" "qa" {
  name                = var.service_name
  location            = var.region
  ingress             = var.ingress
  deletion_protection = var.deletion_protection

  template {
    service_account                  = google_service_account.run.email
    execution_environment            = "EXECUTION_ENVIRONMENT_GEN2" # exigido pelo Cloud Storage FUSE
    timeout                          = "900s"
    max_instance_request_concurrency = 40
    # SSE do andamento e uploads seguem na mesma instância; o estado está no banco.
    session_affinity = true

    scaling {
      min_instance_count = var.min_instances
      max_instance_count = var.max_instances
    }

    volumes {
      name = "cloudsql"
      cloud_sql_instance {
        instances = [google_sql_database_instance.qa.connection_name]
      }
    }

    dynamic "volumes" {
      for_each = local.mounts
      content {
        name = volumes.key
        gcs {
          bucket    = google_storage_bucket.qa[volumes.key].name
          read_only = local.buckets[volumes.key].reader_only
        }
      }
    }

    containers {
      image = var.image

      ports {
        container_port = 8080
      }

      resources {
        limits = {
          cpu    = var.cpu
          memory = var.memory
        }
        cpu_idle          = false # a análise segue depois da resposta 202
        startup_cpu_boost = true
      }

      dynamic "env" {
        for_each = local.env
        content {
          name  = env.key
          value = env.value
        }
      }

      dynamic "env" {
        for_each = local.secret_env
        content {
          name = env.key
          value_source {
            secret_key_ref {
              secret  = google_secret_manager_secret.qa[env.value].secret_id
              version = "latest"
            }
          }
        }
      }

      volume_mounts {
        name       = "cloudsql"
        mount_path = "/cloudsql"
      }

      dynamic "volume_mounts" {
        for_each = local.mounts
        content {
          name       = volume_mounts.key
          mount_path = volume_mounts.value
        }
      }

      # Pronto só depois de conectar ao Cloud SQL e aplicar as migrações.
      startup_probe {
        http_get {
          path = "/ready"
        }
        period_seconds    = 5
        timeout_seconds   = 3
        failure_threshold = 36
      }

      # Vida: não depende do banco, para uma falha do banco não reiniciar tudo.
      liveness_probe {
        http_get {
          path = "/health"
        }
        period_seconds    = 30
        timeout_seconds   = 5
        failure_threshold = 3
      }
    }
  }

  lifecycle {
    # A imagem é trocada pela entrega contínua; o resto da configuração é do Terraform.
    ignore_changes = [
      template[0].containers[0].image,
      client,
      client_version,
    ]
  }

  depends_on = [
    google_secret_manager_secret_iam_member.run,
    google_secret_manager_secret_version.qa,
    google_storage_bucket_iam_member.run,
    google_project_iam_member.run,
    google_artifact_registry_repository_iam_member.run_pull,
  ]
}

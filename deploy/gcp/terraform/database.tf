# Cloud SQL para PostgreSQL 16 (ADR-0034): decisões, auditoria, travas e trabalhos de
# fundo de todas as instâncias. Sem rede autorizada: o Cloud Run conecta pela conexão
# nativa (Cloud SQL Auth Proxy, autorizado pelo IAM, tráfego cifrado).
resource "google_sql_database_instance" "qa" {
  name                = "${local.prefix}-db"
  database_version    = "POSTGRES_16"
  region              = var.region
  deletion_protection = var.deletion_protection

  settings {
    edition                     = "ENTERPRISE"
    tier                        = var.db_tier
    availability_type           = var.db_high_availability ? "REGIONAL" : "ZONAL"
    disk_type                   = "PD_SSD"
    disk_size                   = var.db_disk_gb
    disk_autoresize             = true
    deletion_protection_enabled = var.deletion_protection

    backup_configuration {
      enabled                        = true
      start_time                     = "05:00" # 02:00 em Brasília
      point_in_time_recovery_enabled = true
      transaction_log_retention_days = 7

      backup_retention_settings {
        retained_backups = 30
      }
    }

    ip_configuration {
      ipv4_enabled = true
      ssl_mode     = "ENCRYPTED_ONLY"
    }

    maintenance_window {
      day          = 7 # domingo
      hour         = 7 # 04:00 em Brasília
      update_track = "stable"
    }

    insights_config {
      query_insights_enabled = true
    }

    database_flags {
      name  = "log_min_duration_statement"
      value = "1000" # consulta com mais de 1 s vai para o log
    }
  }

  depends_on = [google_project_service.apis]
}

resource "google_sql_database" "qa" {
  name     = "qa"
  instance = google_sql_database_instance.qa.name
}

resource "google_sql_user" "qa" {
  name     = "qa"
  instance = google_sql_database_instance.qa.name
  password = random_password.db.result
}

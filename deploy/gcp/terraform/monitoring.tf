# Observabilidade e custo (ADR-0035): alertas por e-mail e orçamento mensal.
resource "google_monitoring_notification_channel" "email" {
  count = var.alert_email == "" ? 0 : 1

  display_name = "QA ${var.environment}: ${var.alert_email}"
  type         = "email"
  labels = {
    email_address = var.alert_email
  }

  depends_on = [google_project_service.apis]
}

locals {
  channels = google_monitoring_notification_channel.email[*].id
  host     = trimprefix(google_cloud_run_v2_service.qa.uri, "https://")
}

# Disponibilidade vista de fora (só com o serviço público).
resource "google_monitoring_uptime_check_config" "health" {
  count = var.public_access ? 1 : 0

  display_name = "QA ${var.environment}: /health"
  timeout      = "10s"
  period       = "60s"

  http_check {
    path         = "/health"
    port         = 443
    use_ssl      = true
    validate_ssl = true
  }

  monitored_resource {
    type = "uptime_url"
    labels = {
      project_id = var.project_id
      host       = local.host
    }
  }
}

resource "google_monitoring_alert_policy" "uptime" {
  count = var.public_access ? 1 : 0

  display_name          = "QA ${var.environment}: fora do ar"
  combiner              = "OR"
  notification_channels = local.channels

  conditions {
    display_name = "/health falhando"
    condition_threshold {
      filter          = "metric.type=\"monitoring.googleapis.com/uptime_check/check_passed\" AND resource.type=\"uptime_url\" AND metric.label.check_id=\"${google_monitoring_uptime_check_config.health[0].uptime_check_id}\""
      comparison      = "COMPARISON_GT"
      threshold_value = 1
      duration        = "300s"
      aggregations {
        alignment_period     = "60s"
        per_series_aligner   = "ALIGN_NEXT_OLDER"
        cross_series_reducer = "REDUCE_COUNT_FALSE"
        group_by_fields      = ["resource.label.host"]
      }
    }
  }

  documentation {
    content   = "O motor não responde em /health há 5 minutos. Veja docs/operacao/google-cloud.md (\"Fora do ar\")."
    mime_type = "text/markdown"
  }
}

resource "google_monitoring_alert_policy" "errors_5xx" {
  display_name          = "QA ${var.environment}: erros 5xx"
  combiner              = "OR"
  notification_channels = local.channels

  conditions {
    display_name = "Mais de 5 respostas 5xx por minuto"
    condition_threshold {
      filter          = "metric.type=\"run.googleapis.com/request_count\" AND resource.type=\"cloud_run_revision\" AND resource.label.service_name=\"${var.service_name}\" AND metric.label.response_code_class=\"5xx\""
      comparison      = "COMPARISON_GT"
      threshold_value = 5
      duration        = "300s"
      aggregations {
        alignment_period     = "60s"
        per_series_aligner   = "ALIGN_RATE"
        cross_series_reducer = "REDUCE_SUM"
      }
    }
  }

  documentation {
    content   = "O motor está respondendo erro. Veja o Diagnóstico e o Cloud Logging (docs/operacao/google-cloud.md, \"Erros 5xx\")."
    mime_type = "text/markdown"
  }

  depends_on = [google_project_service.apis]
}

# Erros que o motor registra (severity >= ERROR no log em JSON).
resource "google_monitoring_alert_policy" "engine_errors" {
  display_name          = "QA ${var.environment}: erro no motor"
  combiner              = "OR"
  notification_channels = local.channels

  conditions {
    display_name = "Linha de log com severidade ERROR ou mais"
    condition_matched_log {
      filter = "resource.type=\"cloud_run_revision\" AND resource.labels.service_name=\"${var.service_name}\" AND severity>=ERROR"
    }
  }

  alert_strategy {
    notification_rate_limit {
      period = "3600s"
    }
    auto_close = "86400s"
  }

  documentation {
    content   = "O motor registrou um erro. O Diagnóstico mostra o grupo; o Cloud Logging, a linha completa."
    mime_type = "text/markdown"
  }

  depends_on = [google_project_service.apis]
}

resource "google_monitoring_alert_policy" "db_cpu" {
  display_name          = "QA ${var.environment}: banco sobrecarregado"
  combiner              = "OR"
  notification_channels = local.channels

  conditions {
    display_name = "CPU do Cloud SQL acima de 80% por 15 minutos"
    condition_threshold {
      filter          = "metric.type=\"cloudsql.googleapis.com/database/cpu/utilization\" AND resource.type=\"cloudsql_database\" AND resource.label.database_id=\"${var.project_id}:${google_sql_database_instance.qa.name}\""
      comparison      = "COMPARISON_GT"
      threshold_value = 0.8
      duration        = "900s"
      aggregations {
        alignment_period   = "60s"
        per_series_aligner = "ALIGN_MEAN"
      }
    }
  }

  documentation {
    content   = "Aumente db_tier no Terraform (docs/operacao/google-cloud.md, \"Escala\")."
    mime_type = "text/markdown"
  }
}

resource "google_billing_budget" "monthly" {
  count = var.billing_account == "" ? 0 : 1

  billing_account = var.billing_account
  display_name    = "QA ${var.environment}: orçamento mensal"

  budget_filter {
    projects = ["projects/${data.google_project.this.number}"]
  }

  amount {
    specified_amount {
      currency_code = "BRL"
      units         = tostring(var.monthly_budget_brl)
    }
  }

  dynamic "threshold_rules" {
    for_each = [0.5, 0.9, 1.0]
    content {
      threshold_percent = threshold_rules.value
    }
  }

  all_updates_rule {
    monitoring_notification_channels = local.channels
    disable_default_iam_recipients   = false
  }

  depends_on = [google_project_service.apis]
}

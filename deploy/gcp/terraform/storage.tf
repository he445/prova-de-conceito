# Arquivos em Cloud Storage, montados no Cloud Run (Cloud Storage FUSE; ADR-0034).
# Uniforme, sem acesso público e na região. Cada bucket tem um papel:
#   dados       pasta de dados do motor: lotes enviados, miniaturas, versões corrigidas
#   lotes       o que a digitalizadora grava; o motor só lê (allowed_roots)
#   relatorios  relatórios por caixa (JSON e PDF) e versão de cada instância (Gestão)
#   saida       lote corrigido gravado em pasta
locals {
  buckets = {
    dados      = { versioned = false, reader_only = false }
    lotes      = { versioned = false, reader_only = true }
    relatorios = { versioned = true, reader_only = false }
    saida      = { versioned = false, reader_only = false }
  }
}

resource "google_storage_bucket" "qa" {
  for_each = local.buckets

  name                        = "${var.project_id}-${local.prefix}-${each.key}"
  location                    = var.region
  storage_class               = "STANDARD"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = false

  versioning {
    enabled = each.value.versioned
  }

  # Versões antigas de relatório ficam um ano; o motor apaga os lotes pela retenção.
  dynamic "lifecycle_rule" {
    for_each = each.value.versioned ? [1] : []
    content {
      condition {
        days_since_noncurrent_time = 365
      }
      action {
        type = "Delete"
      }
    }
  }

  depends_on = [google_project_service.apis]
}

resource "google_storage_bucket_iam_member" "run" {
  for_each = local.buckets

  bucket = google_storage_bucket.qa[each.key].name
  role   = each.value.reader_only ? "roles/storage.objectViewer" : "roles/storage.objectUser"
  member = "serviceAccount:${google_service_account.run.email}"
}

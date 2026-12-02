# Infraestrutura do web app no Google Cloud (ADR-0035). Estado num bucket do próprio
# projeto, com versionamento (docs/guias/google-cloud.md, "Preparar o projeto"):
#   terraform init -backend-config="bucket=PROJETO-tfstate"
terraform {
  required_version = ">= 1.6"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.14"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }

  backend "gcs" {
    prefix = "qa-digitalizacao"
  }
}

provider "google" {
  project = var.project_id
  region  = var.region

  default_labels = {
    app      = "qa-digitalizacao"
    ambiente = var.environment
    gerencia = "terraform"
  }
}

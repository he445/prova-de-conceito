variable "project_id" {
  description = "Projeto do Google Cloud."
  type        = string
}

variable "region" {
  description = "Região de tudo (dados no Brasil: LGPD)."
  type        = string
  default     = "southamerica-east1"
}

variable "environment" {
  description = "Nome do ambiente, nos rótulos e nos nomes (producao, homologacao)."
  type        = string
  default     = "producao"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,20}$", var.environment))
    error_message = "Use letras minúsculas, números e hífen."
  }
}

variable "service_name" {
  description = "Nome do serviço do Cloud Run (também o nome da instância nos relatórios)."
  type        = string
  default     = "qa"
}

variable "image" {
  description = "Imagem inicial do serviço. Depois da primeira implantação, quem troca a imagem é a entrega contínua (o Terraform ignora a mudança)."
  type        = string
  default     = "us-docker.pkg.dev/cloudrun/container/hello"
}

variable "github_repository" {
  description = "Repositório que pode implantar, no formato dono/nome."
  type        = string
}

variable "deploy_branch" {
  description = "Único branch que pode implantar."
  type        = string
  default     = "main"
}

# Cloud Run ------------------------------------------------------------------------------

variable "min_instances" {
  description = "Instâncias sempre ligadas (1 evita a espera da primeira abertura)."
  type        = number
  default     = 1
}

variable "max_instances" {
  description = "Teto de instâncias. Decisões, travas e trabalhos de fundo ficam no Cloud SQL, então mais de uma é seguro (ADR-0034)."
  type        = number
  default     = 4
}

variable "cpu" {
  description = "vCPUs por instância (a análise usa processos: núcleos - 1)."
  type        = string
  default     = "4"
}

variable "memory" {
  description = "Memória por instância (cerca de 400 MB por processo de análise, mais o /tmp)."
  type        = string
  default     = "8Gi"
}

variable "workers" {
  description = "Processos de análise por instância (\"auto\" = núcleos - 1)."
  type        = string
  default     = "auto"
}

variable "cors_origins" {
  description = "Origens da interface publicada noutro endereço (Vercel), sem barra no fim. Vazio = interface servida pelo próprio motor."
  type        = list(string)
  default     = []

  validation {
    condition     = alltrue([for o in var.cors_origins : can(regex("^https://[^/]+$", o))])
    error_message = "Cada origem é https://domínio, sem caminho nem barra no fim."
  }
}

variable "public_access" {
  description = "Liberar o serviço para a internet (o token do motor continua valendo). Obrigatório com a interface na Vercel. Falso = só pelo balanceador com IAP ou pela rede interna."
  type        = bool
  default     = true
}

variable "ingress" {
  description = "INGRESS_TRAFFIC_ALL ou INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER (atrás do balanceador com IAP)."
  type        = string
  default     = "INGRESS_TRAFFIC_ALL"
}

variable "retention_days" {
  description = "Dias que lotes enviados, miniaturas e cópias corrigidas ficam guardados."
  type        = number
  default     = 30
}

variable "batch_settle_seconds" {
  description = "Espera sem nenhum arquivo mudar antes de analisar um lote aberto por pasta."
  type        = number
  default     = 30
}

variable "admin_token_hash" {
  description = "Hash de \"qa admin token\" (liga Diagnóstico e ajustes de perfil). Vazio = desligado."
  type        = string
  default     = ""
  sensitive   = true
}

# Cloud SQL ------------------------------------------------------------------------------

variable "db_tier" {
  description = "Máquina do Cloud SQL (edição Enterprise)."
  type        = string
  default     = "db-custom-1-3840"
}

variable "db_high_availability" {
  description = "Réplica em outra zona com troca automática (REGIONAL). Dobra o custo do banco."
  type        = bool
  default     = false
}

variable "db_disk_gb" {
  description = "Disco inicial do banco (cresce sozinho)."
  type        = number
  default     = 20
}

variable "deletion_protection" {
  description = "Impede apagar o banco e o serviço por engano (desligue só para desmontar o ambiente)."
  type        = bool
  default     = true
}

# Observabilidade e custo ----------------------------------------------------------------

variable "alert_email" {
  description = "E-mail que recebe os alertas (vazio = sem alertas por e-mail)."
  type        = string
  default     = ""
}

variable "billing_account" {
  description = "Conta de faturamento para o alerta de orçamento (vazio = sem orçamento)."
  type        = string
  default     = ""
}

variable "monthly_budget_brl" {
  description = "Orçamento mensal em reais; alertas em 50%, 90% e 100%."
  type        = number
  default     = 1500
}

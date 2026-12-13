# Publicar no Google Cloud

Do projeto vazio ao web app no ar, com implantação automática a cada commit na `main`.
O porquê de cada escolha está no [ADR-0034](../adr/0034-cloud-sql-cloud-storage-e-varias-instancias.md)
(banco, arquivos, várias instâncias) e no [ADR-0035](../adr/0035-terraform-e-entrega-continua.md)
(Terraform e entrega contínua). A operação do dia a dia (voltar de versão, restaurar o
banco, alertas) está em [Operação no Google Cloud](../operacao/google-cloud.md).

O Terraform e o workflow foram escritos sem acesso a um projeto do Google Cloud; a CI
confere formato e validação. Faça a primeira passada com alguém acompanhando e corrija
este guia no que for diferente.

## O que fica no ar

```mermaid
flowchart LR
    gh["GitHub Actions<br/>CI + implantação"]
    ar[("Artifact Registry<br/>imagens")]
    user["Conferente<br/>(navegador)"]
    dig["Digitalizadora"]
    run["Cloud Run: qa<br/>motor + interface<br/>1 a 4 instâncias"]
    sql[("Cloud SQL<br/>PostgreSQL 16")]
    sm["Secret Manager"]
    lotes[("Bucket lotes<br/>só leitura")]
    dados[("Buckets dados,<br/>relatórios, saída")]
    mon["Cloud Logging<br/>Monitoring, alertas"]
    gh -- "Workload Identity<br/>sem chave" --> ar
    gh -- "revisão nova" --> run
    ar --> run
    user -- "HTTPS + token" --> run
    dig -- "grava as caixas" --> lotes
    run -- "/cloudsql (Auth Proxy)" --> sql
    run --> sm
    run -- "Cloud Storage FUSE" --> lotes
    run -- "Cloud Storage FUSE" --> dados
    run --> mon
```

| Peça | Para quê |
| --- | --- |
| Cloud Run `qa` | Motor e interface na mesma origem, modo `server`; de 1 a 4 instâncias, CPU sempre alocada |
| Cloud SQL (PostgreSQL 16) | Decisões, auditoria, travas por caixa e trabalhos de fundo de todas as instâncias; backup diário e recuperação até o minuto |
| Bucket `lotes` | A digitalizadora grava as caixas; o motor só lê (**Abrir lote**) |
| Buckets `dados`, `relatorios`, `saida` | Pasta de dados do motor, relatórios por caixa e lote corrigido |
| Secret Manager | Token de acesso, senha do banco, hash do token de administrador |
| Artifact Registry | Uma imagem por commit da `main` |
| Monitoring | Alertas de fora do ar, erros 5xx, erro no motor, banco sobrecarregado, orçamento |

## 1. Antes de começar

- Projeto do Google Cloud com faturamento, e uma pessoa com papel de proprietário para a
  primeira aplicação (o Terraform cria contas de serviço e permissões).
- [gcloud](https://cloud.google.com/sdk/docs/install), Terraform 1.6 ou mais novo e
  [uv](https://docs.astral.sh/uv/) na máquina de quem aplica.
- Acesso de administrador ao repositório no GitHub.

```bash
gcloud auth login
gcloud auth application-default login     # credencial que o Terraform usa
gcloud config set project PROJETO
gcloud services enable cloudresourcemanager.googleapis.com serviceusage.googleapis.com
```

## 2. Bucket do estado do Terraform

Privado e com versões (o estado guarda senhas geradas):

```bash
gcloud storage buckets create gs://PROJETO-tfstate --location=southamerica-east1 \
  --uniform-bucket-level-access --public-access-prevention
gcloud storage buckets update gs://PROJETO-tfstate --versioning
```

## 3. Token de administrador

O token liga o Diagnóstico e os ajustes das digitalizadoras. Gere na sua máquina:

```bash
cd engine && uv run qa admin token
```

Guarde o token (linha 2) num cofre de senhas; o hash (linha 4) vai para o Terraform.

## 4. Variáveis do Terraform

```bash
cd deploy/gcp/terraform
cp terraform.tfvars.example terraform.tfvars   # fica fora do git
```

Preencha `project_id`, `github_repository`, `alert_email`, `admin_token_hash` e, com a
interface na Vercel, `cors_origins` ([interface na Vercel](#interface-na-vercel)). Todas as
variáveis, com padrão e descrição, estão em `variables.tf`. As que mais pesam:

| Variável | Padrão | Quando mudar |
| --- | --- | --- |
| `min_instances` / `max_instances` | 1 / 4 | Mais conferentes ao mesmo tempo: suba o teto |
| `cpu` / `memory` | 4 / 8Gi | Análise lenta: mais CPU (um processo de análise por núcleo, menos um) |
| `db_tier` | `db-custom-1-3840` | Alerta "banco sobrecarregado" |
| `db_high_availability` | falso | Produção que não pode parar numa falha de zona |
| `public_access` | verdadeiro | Falso para abrir só pelo balanceador com IAP |
| `billing_account`, `monthly_budget_brl` | vazio, 1500 | Para o alerta de orçamento |

## 5. Primeira aplicação

O serviço do Cloud Run precisa de uma imagem para existir, e a imagem precisa do
repositório de imagens. Por isso a primeira vez é em três passos:

```bash
terraform init -backend-config="bucket=PROJETO-tfstate"

# a) APIs e repositório de imagens
terraform apply -target=google_project_service.apis \
  -target=google_artifact_registry_repository.qa

# b) Primeira imagem (da raiz do repositório), pelo Cloud Build
(cd ../../.. && gcloud builds submit --config deploy/gcp/cloudbuild.yaml .)

# c) Todo o resto, já com a imagem
terraform apply \
  -var image=southamerica-east1-docker.pkg.dev/PROJETO/qa/qa-digitalizacao:latest
```

Leia o `plan` antes de confirmar. A criação do Cloud SQL leva de 5 a 10 minutos. Daqui em
diante, mudanças de infraestrutura são `terraform plan` e `terraform apply` sem `-var image`:
a imagem passa a ser da entrega contínua.

## 6. Entrega contínua no GitHub

1. **Variáveis do repositório** (Settings > Secrets and variables > Actions >
   Variables): uma para cada linha de

   ```bash
   terraform output github_variables
   ```

   Nenhum segredo vai para o GitHub: a autenticação é por Workload Identity Federation.
2. **Ambiente `producao`** (Settings > Environments): crie e, se quiser aprovação manual
   antes de cada implantação, marque "Required reviewers".
3. **Proteção da `main`** (Settings > Branches): exigir pull request e os jobs da CI
   verdes.

A partir daí, cada push na `main` com a CI verde implanta sozinho: imagem nova, backup do
Cloud SQL, revisão nova sem tráfego, conferência de `/health` e `/ready`, tráfego para
ela. Também dá para implantar à mão em Actions > Implantar > Run workflow.

## 7. Conferir

```bash
terraform output service_url
gcloud secrets versions access latest --secret=qa-producao-api-token   # token de acesso
```

1. `<url>/ready` responde `{"status": "ok", "database": "postgresql"}`.
2. Abra `<url>`, digite seu nome e o token de acesso.
3. Em **Configurações > Servidor**, cada valor mostra a origem (variável `QA_*`).
4. Grave uma caixa de treino no bucket de lotes (próximo passo) e abra em **Abrir lote**
   com `/mnt/lotes/lote-exemplo`.
5. Depois de **Salvar na pasta de saída**, o lote corrigido aparece no bucket `saida`.
6. No Cloud Logging, as linhas do serviço `qa` chegam com a severidade certa.

## 8. Como as caixas chegam ao bucket de lotes

O envio pelo navegador é limitado a 30 MB pelo Cloud Run. Caixa de verdade entra pelo
bucket de lotes, e o conferente abre em **Abrir lote** com `/mnt/lotes/<caixa>`:

```bash
gcloud storage rsync --recursive "D:/Digitalizacao/0412" gs://PROJETO-qa-producao-lotes/0412
```

Para a estação da digitalizadora, crie uma conta de serviço só com
`roles/storage.objectCreator` nesse bucket (ela grava e não lê nem apaga), ou use o
Storage Transfer Service a partir da pasta de rede. O motor espera a caixa parar de
mudar (`batch_settle_seconds`, padrão 30 s) antes de analisar.

Caixa de treino do [manual do conferente](../operacao/manual-do-conferente.md):

```bash
uv run --project engine python tools/synth/synth.py selftest --out lote-exemplo
gcloud storage cp -r lote-exemplo gs://PROJETO-qa-producao-lotes/
```

## Interface na Vercel

O padrão é a interface servida pelo próprio motor, na mesma origem. Para manter a
interface na Vercel e só o motor no Google Cloud:

1. No `terraform.tfvars`, as origens da Vercel (o domínio de produção e, se houver, o
   domínio próprio), sem barra no fim, e o serviço público:

   ```hcl
   cors_origins  = ["https://prova-de-conceito-he445s-projects.vercel.app"]
   public_access = true
   ```

   `terraform apply`. O motor passa a aceitar pedidos só dessas origens.
2. Na Vercel (Settings > Environment Variables), `VITE_API_URL` com o endereço do Cloud
   Run (`terraform output service_url`), em Production, e uma nova publicação
   (Deployments > Redeploy), porque a variável entra no build.
3. Abra o site da Vercel: a tela de entrada pede o nome e o token de acesso
   (`gcloud secrets versions access latest --secret=qa-producao-api-token`).

Prévias da Vercel (um endereço por branch ou commit) não estão nas origens: o motor as
recusa. Para testar uma prévia, acrescente o endereço dela em `cors_origins`.

Com a interface noutro domínio, o navegador chama o Cloud Run direto: o serviço precisa
ser público (`public_access = true`), e quem protege a API é o token de acesso. O IAP da
próxima seção vale só com a interface servida pelo próprio motor.

## 9. Endurecer o acesso (recomendado para documentos reais)

O token de acesso protege a API, mas o endereço fica na internet. Para exigir o login
Google da empresa antes de chegar ao motor:

- **IAP no próprio Cloud Run:** `public_access = false` no Terraform, depois
  `gcloud beta run services update qa --region southamerica-east1 --iap` e
  `roles/iap.httpsResourceAccessor` para o grupo dos conferentes. Confira na documentação
  do Cloud Run se o recurso já saiu do beta.
- **Balanceador HTTPS com IAP:** `ingress = "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER"`,
  um balanceador externo com NEG sem servidor apontando para o serviço, IAP ligado no
  serviço de back-end. É também o caminho para domínio próprio e Cloud Armor.

Com IAP, desligue a conferência pública do workflow: variável `GCP_PUBLIC=false` no
repositório (a sonda `/ready` continua garantindo a revisão).

## 10. Custos

Os que mais pesam: a instância do Cloud Run sempre ligada (`min_instances = 1`, CPU
sempre alocada), a máquina do Cloud SQL (o dobro com alta disponibilidade) e o
armazenamento dos buckets. Estime na [calculadora de preços](https://cloud.google.com/products/calculator)
com as variáveis do seu `terraform.tfvars`, e ligue o orçamento (`billing_account`) para
receber alerta em 50%, 90% e 100% do valor mensal.

## Ambiente local igual ao da nuvem

PostgreSQL no lugar do Cloud SQL e pastas locais no lugar dos buckets:

```bash
mkdir -p deploy/lotes
docker compose -f deploy/compose.yaml up --build
# http://localhost:8000 · token: troque-isto · lotes em deploy/lotes → /mnt/lotes
```

## Demonstração sem banco

Para apresentar com documentos sintéticos, sem Cloud SQL nem buckets, o manifesto
`deploy/gcp/service-demo.yaml` sobe o modo `cloud` (uma instância, dados em memória
apagados em 24 h):

```bash
sed "s/PROJETO/$(gcloud config get project)/" deploy/gcp/service-demo.yaml > /tmp/qa-demo.yaml
gcloud run services replace /tmp/qa-demo.yaml --region southamerica-east1
```

## Desmontar

```bash
terraform apply -var deletion_protection=false   # libera banco e serviço
terraform destroy
```

Os buckets com arquivos não são apagados pelo `destroy` (`force_destroy = false`): esvazie
antes, de propósito, se for mesmo para apagar.

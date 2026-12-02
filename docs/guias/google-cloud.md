# Publicar no Google Cloud

O caminho em etapas e o porquê de cada escolha estão no
[ADR-0033](../adr/0033-preparacao-para-o-google-cloud.md). Este guia traz os comandos.
Eles ainda não foram executados num projeto de verdade: faça a primeira passada com
alguém acompanhando e corrija este guia no que for diferente.

Troque `PROJETO` pelo identificador do projeto. A região dos exemplos é
`southamerica-east1` (São Paulo), para os dados ficarem no Brasil.

## Uma vez por projeto

```bash
gcloud config set project PROJETO
gcloud services enable run.googleapis.com artifactregistry.googleapis.com \
  cloudbuild.googleapis.com secretmanager.googleapis.com
gcloud artifacts repositories create qa --repository-format=docker \
  --location=southamerica-east1
```

## Montar e publicar a imagem

Da raiz do repositório. A imagem leva a interface, o motor, os modelos (conferidos pelo
SHA-256 de `models.lock.json`) e o lote de demonstração:

```bash
gcloud builds submit --config deploy/gcp/cloudbuild.yaml .
```

A imagem fica em
`southamerica-east1-docker.pkg.dev/PROJETO/qa/qa-digitalizacao`, com a tag do build e
`latest`. Para uma imagem sem modelos (menor, sem orientação nem leitura da numeração):
`--substitutions=_WITH_MODELS=false`.

## Etapa 1: demonstração no Cloud Run

Só documentos sintéticos ou públicos (`QA_MODE=cloud`), dados em memória e apagados em
24 horas.

```bash
sed "s/PROJETO/$(gcloud config get project)/" deploy/gcp/service-demo.yaml > /tmp/qa-demo.yaml
gcloud run services replace /tmp/qa-demo.yaml --region southamerica-east1
```

Para abrir sem login Google (demonstração pública):

```bash
gcloud run services add-iam-policy-binding qa-demo --region southamerica-east1 \
  --member=allUsers --role=roles/run.invoker
```

O que o manifesto fixa, e por quê:

| Ajuste | Motivo |
| --- | --- |
| `maxScale: 1` | O banco é SQLite na pasta da instância; o motor recusa um segundo motor na mesma pasta |
| `cpu-throttling: "false"` | A análise continua depois da resposta 202; com a CPU cortada entre pedidos, ela para |
| `QA_MAX_UPLOAD_MB=30` | O Cloud Run limita o corpo do pedido a 32 MiB |
| `startupProbe` em `/health` | O motor confere os modelos ao abrir |

## Etapa 2: uso de verdade com uma instância

### Segredos

```bash
openssl rand -base64 32 | tr -d '\n' | gcloud secrets create qa-api-token --data-file=-
cd engine && uv run qa admin token        # mostra o token uma vez e o hash
printf '%s' 'scrypt$...' | gcloud secrets create qa-admin-token-hash --data-file=-
```

Guarde o token de administrador num cofre de senhas: ele não aparece de novo.

### Buckets

| Bucket | Montado em | Para quê |
| --- | --- | --- |
| `PROJETO-qa-lotes` | `/mnt/lotes` (só leitura) | Lotes que a digitalizadora grava; é o `QA_ALLOWED_ROOTS` |
| `PROJETO-qa-relatorios` | `/mnt/relatorios` | Relatórios por caixa, travas e Gestão (`QA_REPORTS_DIR`) |
| `PROJETO-qa-saida` | `/mnt/saida` | Lote corrigido gravado em pasta (`QA_OUTPUT_DIR`) |
| `PROJETO-qa-copias` | `/mnt/copias` | Cópia diária do banco (`QA_BACKUP_DIR`) |

```bash
for b in lotes relatorios saida copias; do
  gcloud storage buckets create "gs://PROJETO-qa-$b" --location=southamerica-east1 \
    --uniform-bucket-level-access
done
gcloud iam service-accounts create qa-motor
```

Dê à conta `qa-motor` leitura no bucket de lotes, leitura e escrita nos outros três e
acesso aos dois segredos (`roles/secretmanager.secretAccessor`).

### Onde o motor roda

O banco precisa de um disco de verdade. Para uso de verdade, rode a mesma imagem numa VM
do Compute Engine com disco persistente em `/data`, os buckets montados com o Cloud
Storage FUSE e as mesmas variáveis do manifesto `deploy/gcp/service-server.yaml`:

```bash
docker run -d --restart=always -p 8000:8000 \
  -v /mnt/disks/qa:/data \
  -v /mnt/lotes:/mnt/lotes:ro -v /mnt/relatorios:/mnt/relatorios \
  -v /mnt/saida:/mnt/saida -v /mnt/copias:/mnt/copias \
  -e QA_MODE=server -e QA_ALLOWED_ROOTS=/mnt/lotes -e QA_REPORTS_DIR=/mnt/relatorios \
  -e QA_OUTPUT_DIR=/mnt/saida -e QA_BACKUP_DIR=/mnt/copias -e QA_LOG_FORMAT=json \
  -e QA_API_TOKEN="$(gcloud secrets versions access latest --secret=qa-api-token)" \
  -e QA_ADMIN_TOKEN_HASH="$(gcloud secrets versions access latest --secret=qa-admin-token-hash)" \
  southamerica-east1-docker.pkg.dev/PROJETO/qa/qa-digitalizacao:latest
```

`deploy/gcp/service-server.yaml` sobe o mesmo no Cloud Run, mas com o banco em memória:
serve para um piloto curto, porque uma troca de instância perde as decisões que ainda não
foram para o lote corrigido e para os relatórios. Veja o aviso no próprio arquivo.

### Acesso

Publique o serviço só para a rede da empresa ou atrás de um balanceador com IAP (login
Google da empresa). O token do motor continua valendo por cima.

### Caixa de treino

O [manual do conferente](../operacao/manual-do-conferente.md) usa a caixa `lote-exemplo`.
Gere e envie para o bucket de lotes:

```bash
uv run --project engine python tools/synth/synth.py selftest --out lote-exemplo
gcloud storage cp -r lote-exemplo gs://PROJETO-qa-lotes/
```

### Conferir

1. `/health` responde `"mode":"server"` e as capacidades `local_batches` e `box_locks`.
2. Na tela inicial, **Abrir lote** com uma pasta dentro de `/mnt/lotes`.
3. Depois de **Salvar na pasta de saída**, o lote corrigido aparece no bucket de saída.
4. Em **Configurações > Servidor**, cada valor mostra a origem (variável `QA_*`).
5. No Cloud Logging, as linhas do motor chegam com a severidade certa.

## Atualizar e voltar de versão

Uma imagem nova é uma revisão nova (Cloud Run) ou um contêiner novo com o mesmo disco
(VM). Voltar de versão: [Atualizar e voltar de versão](atualizar-e-voltar-versao.md).

## Etapa 3: várias instâncias

Exige trocar os adaptadores de banco, arquivos e fila por Cloud SQL, Cloud Storage e
Cloud Tasks. A lista do que muda e onde está no
[ADR-0033](../adr/0033-preparacao-para-o-google-cloud.md).

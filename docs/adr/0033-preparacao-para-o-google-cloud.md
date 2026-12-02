# 0033: Preparação para o Google Cloud

Status: substituído em parte · Data: 2026-12-02 · Decisores: Everton Ferreira

> **Atualização:** Etapas 2 e 3 substituídas pelo [ADR-0034](0034-cloud-sql-cloud-storage-e-varias-instancias.md) (Cloud SQL, Cloud Storage, várias instâncias) e pelo [ADR-0035](0035-terraform-e-entrega-continua.md) (Terraform e entrega contínua). Continuam valendo: imagem com modelos, log em JSON, segredos no Secret Manager e a demonstração no Cloud Run.

## Contexto

O web app vai rodar nos servidores do Google. O motor guarda o estado em SQLite e em
arquivos na pasta de dados (`data_dir`): lotes enviados, miniaturas, cópias corrigidas,
recortes da numeração. A análise roda em processos dentro do mesmo contêiner, depois de
o pedido já ter sido respondido (202). Nada disso impede o Google Cloud, mas define em
qual serviço e com quantas instâncias o motor pode rodar sem perder dados.

Restrições do Cloud Run que pesam aqui:

- O sistema de arquivos do contêiner é memória e some quando a instância é trocada.
- Cloud Storage montado (FUSE) não serve para SQLite: sem trava de arquivo confiável e
  com escrita aleatória lenta. Filestore (NFS) também não serve para SQLite em WAL.
- Sem "CPU sempre alocada", a CPU é cortada entre pedidos e a análise em segundo plano
  para.
- O corpo de um pedido HTTP/1 é limitado a 32 MiB: lote grande não entra por envio.

## Opções consideradas

1. Reescrever já o armazenamento para Cloud SQL e Cloud Storage e subir no Cloud Run com
   várias instâncias.
2. Preparar o que é barato agora (imagem, configuração, log, segredos, trava da pasta de
   dados, lote lido de bucket montado) e migrar em etapas, sem mudar o comportamento.

## Decisão

Opção 2, em três etapas.

**Etapa 1, pronta: demonstração no Cloud Run** (`deploy/gcp/service-demo.yaml`).
Modo `cloud`, uma instância, dados em memória e apagados em 24 h, CPU sempre alocada.

**Etapa 2, pronta sem mudar código: uso de verdade com uma instância.**

- Imagem publicada no Artifact Registry pelo Cloud Build (`deploy/gcp/cloudbuild.yaml`),
  com os modelos embarcados conferidos pelo SHA-256.
- Lote lido de um bucket montado (`QA_ALLOWED_ROOTS=/mnt/lotes`), sem passar pelo limite
  de 32 MiB; relatórios, saída e cópias do banco em buckets montados.
- Segredos no Secret Manager: `QA_API_TOKEN` e `QA_ADMIN_TOKEN_HASH` por variável, ou o
  arquivo de `QA_CONFIG_FILE` montado.
- Log em JSON com `severity` (Cloud Logging e Error Reporting); nome da instância pela
  revisão do Cloud Run.
- Banco num disco de verdade: uma VM do Compute Engine com disco persistente rodando a
  mesma imagem. O manifesto `deploy/gcp/service-server.yaml` (Cloud Run, banco em
  memória) fica como piloto curto, com o risco escrito no próprio arquivo.
- Acesso só pela rede da empresa ou por IAP, além do token do motor.

**Etapa 3, a fazer: Cloud Run com várias instâncias.** Trocar adaptadores, sem mudar
domínio, regras nem contrato (arquitetura hexagonal, [ADR-0003](0003-arquitetura-hexagonal.md)):

| Hoje | Etapa 3 | Onde no código |
| --- | --- | --- |
| `SqliteRepository` (SQLite, [ADR-0005](0005-sqlite-sql-puro.md)) | Cloud SQL (PostgreSQL), mesmo SQL puro | `adapters/sqlite.py`, portas `ReviewStore` e afins |
| Pasta de dados: lotes enviados, miniaturas, versões das páginas, lote corrigido | Cloud Storage | `adapters/page_versions.py`, `adapters/corrected_*.py`, `Engine.batch_dir` |
| Fila em processos do contêiner | Cloud Tasks ou Cloud Run Jobs | `Engine.queue`, `Engine.corrections` |
| Trava por caixa em arquivo | Linha no banco central | porta `BoxLockStore` |
| Token do motor | IAP (identidade Google) com o nome do conferente vindo da identidade | middleware `auth` |

Até a etapa 3, o motor recusa uma segunda instância na mesma pasta de dados, e os
manifestos fixam `maxScale: 1`.

## Consequências

- A mesma imagem roda no Docker local, no servidor da empresa, na VM e no Cloud Run.
- Região padrão dos exemplos: `southamerica-east1` (São Paulo), para os dados ficarem no
  Brasil (LGPD).
- O guia [Publicar no Google Cloud](../guias/google-cloud.md) traz os comandos; eles não
  foram executados num projeto do Google Cloud nesta preparação e precisam de uma
  primeira passada assistida.
- Cobrado em teste: log em JSON, nome da instância no Cloud Run e a recusa do segundo
  motor (`engine/tests/test_http_access.py`).

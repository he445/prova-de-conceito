# Operação no Google Cloud

Manual de quem mantém o web app no ar: implantar, voltar de versão, restaurar o banco,
responder aos alertas, girar segredos e escalar. Como o ambiente foi montado:
[Publicar no Google Cloud](../guias/google-cloud.md). Os nomes abaixo usam o padrão do
Terraform (serviço `qa`, ambiente `producao`, região `southamerica-east1`); troque
`PROJETO` pelo identificador do projeto.

```bash
export R=southamerica-east1 SVC=qa DB=qa-producao-db
```

## Implantar

Automático: push na `main` com a CI verde. À mão: Actions > Implantar > Run workflow.
Cada implantação deixa no resumo do job a imagem, o endereço e o comando para voltar.

O que acontece, em ordem: imagem nova no Artifact Registry, backup do Cloud SQL
("antes da implantação <commit>"), revisão nova sem tráfego (tag `candidata`), conferência
de `/health`, `/ready` e da interface na candidata, tráfego para ela. A revisão só fica
pronta se conectar ao banco e aplicar as migrações; se não ficar, o tráfego continua na
anterior e o job falha.

Durante a troca, análises em andamento na revisão antiga são retomadas pela nova em até
um minuto (a antiga solta os trabalhos ao receber o SIGTERM). Nada é perdido: decisões e
estado estão no Cloud SQL.

## Voltar de versão

1. Passe o tráfego para a revisão anterior (segundos):

   ```bash
   gcloud run revisions list --service $SVC --region $R --limit 5
   gcloud run services update-traffic $SVC --region $R --to-revisions qa-00042-abc=100
   ```

2. Se a revisão anterior não subir com "o banco é de uma versão mais nova do motor" no
   log, a versão nova tinha migrado o banco. Restaure o backup feito antes da
   implantação (próxima seção) e repita o passo 1.
3. Para o próximo push não reimplantar a versão com problema, reverta o commit na `main`.

## Restaurar o banco

Backups: um automático por dia (30 guardados), um antes de cada implantação e o log de
transações de 7 dias para voltar a qualquer minuto.

```bash
gcloud sql backups list --instance $DB --limit 10
```

**Voltar ao backup de antes da implantação** (sobrescreve o banco atual; feche o acesso
antes com `gcloud run services update $SVC --region $R --ingress internal` e reabra com
`--ingress all` depois, ou aceite os segundos de erro):

```bash
gcloud sql backups restore ID_DO_BACKUP --restore-instance $DB
```

**Voltar a um minuto exato** sem mexer no banco atual: clone e troque a URL do serviço
para o clone, ou copie só o que precisa:

```bash
gcloud sql instances clone $DB qa-producao-db-recuperado --point-in-time 2026-12-02T14:05:00Z
```

Os arquivos (lotes enviados, cópias corrigidas, relatórios) estão nos buckets e não
voltam junto com o banco; relatórios por caixa têm versões no bucket `relatorios`.

## Alertas

### Fora do ar

`/health` não responde há 5 minutos.

1. Console do Cloud Run > `qa` > Revisões: a revisão com tráfego está pronta?
2. Logs da revisão (Cloud Logging, filtro abaixo): erro na abertura? Configuração
   inválida aparece com a chave, a origem e o valor esperado.
3. Problema na revisão nova: [volte de versão](#voltar-de-versão).
4. Cota ou região com incidente: veja o painel de status do Google Cloud.

### Erros 5xx

Mais de 5 respostas de erro por minuto.

1. **Diagnóstico** no web app (token de administrador): o grupo de erro, quantas vezes,
   em qual versão.
2. Cloud Logging: `resource.type="cloud_run_revision" AND resource.labels.service_name="qa" AND severity>=ERROR`.
3. `/ready` respondendo 503: o banco não responde (próximo alerta, ou manutenção do Cloud
   SQL no domingo de madrugada; a conexão volta sozinha).

### Erro no motor

Uma linha de log com severidade ERROR (no máximo um aviso por hora). O mesmo erro está
agrupado no **Diagnóstico**; marque como resolvido depois de tratar.

### Banco sobrecarregado

CPU do Cloud SQL acima de 80% por 15 minutos. Veja o Query Insights do Cloud SQL (consulta
lenta) e, se for volume, aumente `db_tier` no Terraform ([escala](#escala)).

### Orçamento

O gasto do mês passou de 50%, 90% ou 100% do orçamento. Relatório de faturamento por
serviço; os que mais pesam são o Cloud Run sempre ligado e o Cloud SQL.

## Lote parado em análise

O motor retoma sozinho: cada lote em análise tem um dono (a instância) e um sinal de vida
renovado a cada minuto; sem sinal há mais de três minutos, outra instância assume e
analisa de novo. Para conferir no banco:

```sql
SELECT id, name, status, worker, heartbeat_at FROM batches
WHERE status IN ('queued', 'processing') ORDER BY created_at;
```

Operação em lote ("Corrigir tudo") interrompida aparece como falha, com a mensagem
"interrompida: o motor parou no meio"; o que ela já tinha decidido continua e se desfaz
em lote.

## Acessar o banco

Com o [Cloud SQL Auth Proxy](https://cloud.google.com/sql/docs/postgres/connect-auth-proxy)
na sua máquina (seu usuário precisa de `roles/cloudsql.client`):

```bash
cloud-sql-proxy "$(cd deploy/gcp/terraform && terraform output -raw database_connection_name)" &
PGPASSWORD="$(gcloud secrets versions access latest --secret=qa-producao-database-password)" \
  psql -h 127.0.0.1 -U qa qa
```

As métricas do piloto saem pela linha de comando apontando para o mesmo banco:

```bash
QA_DATABASE_URL=postgresql://qa@127.0.0.1:5432/qa QA_DATABASE_PASSWORD=... \
  uv run --project engine qa beta report --since 2026-12-01
```

## Segredos

| Segredo | Como girar |
| --- | --- |
| `qa-producao-api-token` | `terraform apply -replace=random_password.api_token`; avise os conferentes do token novo |
| `qa-producao-database-password` | `terraform apply -replace=random_password.db` (troca no banco e no segredo juntos) |
| `qa-producao-admin-token-hash` | `qa admin token`, novo hash em `admin_token_hash`, `terraform apply` |

O serviço lê a versão `latest` ao abrir cada instância: depois de girar, crie uma revisão
nova para valer já (`gcloud run services update $SVC --region $R --update-labels giro=$(date +%s)`).

## Escala

| Sintoma | Ajuste no Terraform |
| --- | --- |
| Muitos conferentes ao mesmo tempo, fila de pedidos | `max_instances` |
| Análise de caixa lenta | `cpu` e `memory` (um processo de análise por núcleo, menos um) |
| Primeira abertura do dia lenta | `min_instances` (1 já evita) |
| Banco sobrecarregado | `db_tier`; `db_high_availability` para não parar numa falha de zona |

## Retenção e privacidade

O motor apaga lotes enviados, miniaturas e cópias corrigidas depois de `retention_days`
(padrão 30); as contagens do beta ficam. Os lotes originais no bucket `lotes` não são
apagados pelo motor (só leitura): a política de guarda deles é da operação. Tudo fica na
região `southamerica-east1`. Log e Diagnóstico nunca guardam imagem nem texto de
documento ([segurança e privacidade](../seguranca-e-privacidade/index.md)).

<!-- Gerado por tools/docs/gen_reference.py. Não edite: mude a fonte e gere de novo. -->

# Referência de configuração

Configuração do servidor: pastas, recursos e acesso. Descreve o servidor, não o padrão de qualidade (esse fica no perfil). Camadas, da mais fraca para a mais forte: padrões embutidos, arquivo da máquina (QA_CONFIG_FILE, opcional; no Google Cloud, um segredo montado como arquivo) e variáveis QA_*. Cada camada é validada sozinha; valor inválido impede o motor de subir.

A fonte é `contracts/schemas/settings.schema.json`. Como as camadas se combinam e
onde fica cada arquivo: [Configurar o servidor](../guias/configurar-servidor.md).

| Chave | Tipo | Obrigatório | Padrão | Descrição |
| --- | --- | --- | --- | --- |
| `workers` | `auto` ou inteiro |  | `"auto"` | Quantos processos analisam ao mesmo tempo. `auto` = núcleos − 1, mínimo 1. Variável: QA_WORKERS. |
| `max_memory_mb` | `auto` ou inteiro |  | `"auto"` | Teto de memória da análise, em MB; o motor reduz o paralelismo para caber nele. `auto` = metade da memória do computador. Variável: QA_MAX_MEMORY_MB. |
| `data_dir` | texto |  |  | Banco SQLite, miniaturas, cópias corrigidas e log. Padrão: `./data`. Variável: QA_DATA_DIR. |
| `database_url` | texto ou vazio |  |  | Banco PostgreSQL (Cloud SQL), sem a senha: postgresql://usuário@/banco?host=/cloudsql/PROJETO:REGIÃO:INSTÂNCIA (conexão nativa do Cloud Run) ou postgresql://usuário@host:5432/banco?sslmode=require. Vazio = SQLite em data_dir (um motor só). Com ele, várias instâncias do motor compartilham decisões, travas e trabalhos de fundo (ADR-0034). Variável: QA_DATABASE_URL. padrão `^postgres(ql)?://` |
| `database_password` | texto ou vazio |  |  | Senha do banco. Só por variável (no Google Cloud, do Secret Manager); nunca é devolvida pela API. Variável: QA_DATABASE_PASSWORD. |
| `output_dir` | texto ou vazio |  |  | Onde vai o lote corrigido gravado em pasta (modo server). Padrão: `saida` dentro de `data_dir`. Variável: QA_OUTPUT_DIR. Vazio = o padrão calculado. |
| `temp_dir` | texto ou vazio |  |  | Arquivos temporários de correção. Padrão: `tmp` dentro de `data_dir`. Variável: QA_TEMP_DIR. Vazio = o padrão calculado. |
| `allowed_roots` | lista de texto |  | `[]` | Pastas do servidor de onde se pode abrir lote (compartilhamento montado ou bucket do Cloud Storage montado). Vazio = abrir lote por pasta desligado (no web app nunca vale qualquer pasta). Variável: QA_ALLOWED_ROOTS (separadas por `;`). |
| `default_station` | texto ou vazio |  |  | Identificador da estação usada quando o arquivo não diz de qual digitalizadora veio. Variável: QA_DEFAULT_STATION. padrão `^[a-z0-9_-]+$` |
| `batch_settle_seconds` | número |  |  | Espera o lote ficar esse tempo sem nenhum arquivo mudar antes de analisar (a digitalizadora pode ainda estar gravando). Padrão: 0. Variável: QA_BATCH_SETTLE_SECONDS. mín. 0, máx. 3600 |
| `retention_days` | número |  |  | Quanto tempo ficam guardados os lotes enviados, as miniaturas e as cópias corrigidas. Padrão: 1. Variáveis: QA_RETENTION_DAYS ou QA_RETENTION_HOURS. |
| `log_level` | `debug` ou `info` ou `warning` ou `error` |  | `"info"` | Detalhe do log. Variável: QA_LOG_LEVEL. |
| `profiles_dir` | texto |  |  | Pasta dos perfis YAML. Padrão: `profiles` ao lado do programa. Variável: QA_PROFILES_DIR. |
| `ui_dir` | texto ou vazio |  |  | Interface compilada para servir na mesma origem. Variável: QA_UI_DIR. |
| `demo_dir` | texto ou vazio |  |  | Lotes de demonstração, uma subpasta por lote. Variável: QA_DEMO_DIR. |
| `models_dir` | texto ou vazio |  |  | Pasta dos modelos embarcados, com models.lock.json ao lado. Padrão: vazio (sem modelos); na imagem Docker, /app/models. Variável: QA_MODELS_DIR. |
| `max_upload_mb` | inteiro |  | `2048` | Limite do envio de lote pelo navegador, em MB. Variável: QA_MAX_UPLOAD_MB. mín. 1 |
| `cors_origins` | lista de texto |  | `[]` | Origens de interface publicada noutro endereço. Vazio = nenhuma (interface na mesma origem). Variável: QA_CORS_ORIGINS (separadas por vírgula). |
| `api_token` | texto ou vazio |  |  | Token exigido em `Authorization: Bearer`. Vazio desliga a autenticação (só desenvolvimento e demonstração com dados sintéticos). Só por variável (no Google Cloud, do Secret Manager); nunca é devolvido pela API. Variável: QA_API_TOKEN. |
| `diagnostics_dir` | texto ou vazio |  |  | Pasta compartilhada da rede onde cada instância do motor grava seus erros, para ver todas num lugar só. Vazio = só neste servidor. Variável: QA_DIAGNOSTICS_DIR. |
| `reports_dir` | texto ou vazio |  |  | Pasta compartilhada da rede onde cada caixa concluída grava o relatório (JSON e PDF), lida pela tela de Gestão de qualquer instância, e onde ficam as travas das caixas em conferência (subpasta travas). Vazio = relatórios só na pasta de saída e trava só neste computador. Variável: QA_REPORTS_DIR. |
| `backup_dir` | texto ou vazio |  |  | Pasta onde o motor (modo server) grava, uma vez por dia e ao parar, uma cópia consistente do banco (decisões e auditoria), numa subpasta por instância, guardando as 14 mais recentes. Vazio = cópias em `backups` dentro de `data_dir`. Variável: QA_BACKUP_DIR. |
| `admin_token_hash` | texto ou vazio |  |  | Hash (scrypt) do token de administrador, gerado por `qa admin token`. No arquivo da máquina ou na variável QA_ADMIN_TOKEN_HASH (no Google Cloud, do Secret Manager). Vazio = área de administração desligada. padrão `^scrypt\$\d+\$\d+\$\d+\$[A-Za-z0-9_=-]+\$[A-Za-z0-9_=-]+$` |
| `locked` | objeto |  |  | Só no arquivo da máquina: chaves que as camadas seguintes (arquivo do usuário, variáveis e argumentos) não podem mudar. |
| `locked.keys` | lista de `workers` ou `max_memory_mb` ou `data_dir` ou `output_dir` ou `temp_dir` ou `allowed_roots` ou `default_station` ou `batch_settle_seconds` ou `retention_days` ou `log_level` ou `profiles_dir` ou `ui_dir` ou `demo_dir` ou `models_dir` ou `max_upload_mb` ou `cors_origins` ou `api_token` ou `diagnostics_dir` ou `reports_dir` ou `backup_dir` |  |  | Nomes das chaves travadas. |

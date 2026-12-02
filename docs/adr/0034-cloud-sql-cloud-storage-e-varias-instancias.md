# 0034: Cloud SQL, Cloud Storage e várias instâncias no Cloud Run

Status: aceito · Data: 2026-12-02 · Decisores: Everton Ferreira

## Contexto

O [ADR-0033](0033-preparacao-para-o-google-cloud.md) deixou o motor pronto para uma
instância, com o estado em SQLite e em arquivos na pasta de dados. No Cloud Run isso
não serve para uso de verdade:

- o sistema de arquivos da instância é memória e some quando ela é trocada (cada
  implantação, manutenção ou queda);
- SQLite não funciona sobre Cloud Storage montado nem sobre NFS;
- numa implantação, a revisão nova sobe **antes** de a antiga parar: por alguns minutos
  há duas instâncias, e uma trava de instância única travaria a própria implantação;
- a análise roda em segundo plano depois da resposta 202; se a instância cair no meio, o
  lote ficaria "em análise" para sempre.

## Opções consideradas

1. **Litestream** (SQLite replicado no Cloud Storage) com uma instância: pouca mudança,
   mas continua com uma instância só, recuperação em segundos de atraso e implantação
   que exige parar a antiga antes da nova.
2. **Cloud SQL para PostgreSQL** como segundo adaptador do repositório, arquivos no
   Cloud Storage montado e trabalho de fundo com dono e sinal de vida no banco.
3. Reescrever arquivos e fila para as APIs do Cloud Storage e do Cloud Tasks já.

## Decisão

Opção 2. O domínio, as regras e o contrato não mudam; mudam adaptadores
([ADR-0003](0003-arquitetura-hexagonal.md)).

**Banco.** `QA_DATABASE_URL` liga o PostgreSQL; sem ela, SQLite em `data_dir` como
sempre (desenvolvimento, linha de comando, servidor único).

- Um repositório só (`SqlRepository`) com o mesmo SQL puro nos dois bancos
  ([ADR-0005](0005-sqlite-sql-puro.md)); o que muda (marcador de parâmetro, tipo da linha,
  execução de migração, reconexão) fica em `adapters/sql.py`.
- Driver **pg8000** (BSD-3-Clause, Python puro, sem biblioteca nativa na imagem).
- Migrações com o mesmo nome nos dois dialetos (`migrations/` e `migrations/postgres/`),
  para `schema_migrations` dizer a mesma coisa; um teste confere.
- **Uma instância migra por vez**: trava consultiva do PostgreSQL durante a migração.
  Achado ao subir duas instâncias juntas num banco novo; um teste cobre.
- Banco de versão mais nova é recusado sem mexer em nada, como no SQLite.
- Conexão pela **conexão nativa do Cloud Run** (soquete Unix em `/cloudsql`, Cloud SQL
  Auth Proxy autorizado pelo IAM e cifrado), sem rede autorizada no banco. Senha no
  Secret Manager (`QA_DATABASE_PASSWORD`), nunca na URL nem na tela.
- Conexão derrubada pelo Cloud SQL (manutenção, troca de primário) é refeita sozinha
  fora de transação.

**Arquivos.** A pasta de dados, os relatórios e a saída são buckets do Cloud Storage
montados no Cloud Run (Cloud Storage FUSE); os lotes da digitalizadora, um bucket
montado só para leitura. O código continua lendo e gravando caminhos. Temporários ficam
na memória da instância (`QA_TEMP_DIR=/tmp/qa`).

**Várias instâncias.**

- Cada lote e cada operação em lote guardam o processo do motor que cuida deles e o
  último sinal de vida (migração `0017`). O lote já nasce com dono, para nenhuma outra
  instância o tomar entre a criação e a análise.
- A cada minuto cada instância renova o sinal dos seus trabalhos e procura órfãos (sem
  sinal há mais de três minutos). Lote órfão é assumido por uma só instância (atualização
  condicional) e analisado de novo; as decisões já tomadas passam pela passada final como
  sempre. Operação em lote órfã vira `failed`, e o que ela decidiu se desfaz em lote.
- Ao parar (SIGTERM do Cloud Run), a instância solta os seus trabalhos, e outra os
  retoma no minuto seguinte, sem esperar os três minutos.
- **Trava por caixa no banco** (`box_lock_store`, migração `0016`): todas as instâncias
  veem a mesma trava, sem pasta compartilhada ([ADR-0019](0019-trava-por-caixa-na-pasta-compartilhada.md)).
  O nome da instância é o do serviço (`K_SERVICE`), o mesmo em todas as revisões.
- Sem `instance.lock` com PostgreSQL: a trava de pasta continua só para SQLite.
- O andamento ao vivo (SSE) já lia o banco; afinidade de sessão no Cloud Run mantém
  envio e SSE na mesma instância.

**Prontidão.** `GET /ready` responde 200 só com o banco respondendo: é a sonda de
inicialização (a revisão só recebe tráfego depois de conectar e migrar). `GET /health`
continua a sonda de vida e não depende do banco.

**Cópias do banco.** Com PostgreSQL, a cópia diária do motor fica desligada: o Cloud SQL
tem backup automático diário (30 guardados) e recuperação até o minuto (7 dias de log),
e a entrega contínua faz um backup antes de cada implantação.

## Consequências

- O web app roda no Cloud Run com mais de uma instância, sobrevive a implantação, queda
  e manutenção sem perder decisões nem deixar lote parado.
- A suíte inteira roda também contra PostgreSQL (`QA_TEST_DATABASE_URL`, um banco novo
  por teste; job `engine-postgres` da CI). Testes do arquivo SQLite em si levam
  `sqlite_only`. Validado também com duas instâncias reais no mesmo banco: trava entre
  instâncias e lote retomado depois de SIGTERM no meio da análise.
- O envio pelo navegador continua limitado a 32 MiB pelo Cloud Run: lote grande entra
  pelo bucket de lotes (**Abrir lote**). Envio direto ao Cloud Storage por URL assinada é
  o próximo passo se o envio pelo navegador precisar crescer.
- Cloud Storage FUSE não tem trava de arquivo nem renomeação atômica: por isso trava e
  trabalho de fundo foram para o banco; os arquivos que o motor grava são escritos uma
  vez e renomeados por quem os escreveu.
- Contrato 0.21.0: `GET /ready` (`ready.schema.json`); configuração `database_url` e
  `database_password`.

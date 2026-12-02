# Configurar o servidor

A configuração do servidor diz **como** o motor roda, **onde** ele guarda as coisas e
**quanto** da máquina pode usar. O padrão de qualidade (quais regras ligam e com quais
limites) não fica aqui: fica no [perfil](../referencia/perfis.md) e nos ajustes das
digitalizadoras da [tela de Configurações](../operacao/configuracoes.md).

Todas as chaves, com tipo, padrão e variável de ambiente, estão na
[referência de configuração](../referencia/configuracao.md). No Google Cloud, veja também
[Publicar no Google Cloud](google-cloud.md).

## Modo

| `QA_MODE` | Para quê | O que muda |
| --- | --- | --- |
| `cloud` (padrão) | Demonstração | Só documentos sintéticos ou públicos (aviso na tela de envio), perfis editáveis sem token, nada gravado em pasta, sem cópia do banco |
| `server` | Uso de verdade, num servidor da empresa ou no Google Cloud | Lote corrigido e relatórios gravados em pasta, [Gestão](../operacao/gestao.md), tela de Configurações, cópia diária do banco, um motor por pasta de dados e, com `QA_ALLOWED_ROOTS`, abrir lote numa pasta do servidor com [trava por caixa](../especificacoes/trava-por-caixa.md) |

A interface decide o que mostrar pelas capacidades que o motor anuncia em `/health`,
nunca pelo modo ([ADR-0032](../adr/0032-web-app-com-as-funcoes-do-programa.md)).

## Camadas

Cada camada sobrescreve a anterior:

| # | Camada | Onde fica | Quem mexe |
| --- | --- | --- | --- |
| 1 | Padrões embutidos | No motor | Ninguém |
| 2 | Arquivo da máquina (opcional) | O caminho de `QA_CONFIG_FILE` | TI; no Google Cloud, um segredo montado como arquivo |
| 3 | Variáveis `QA_*` | Ambiente do processo (contêiner, serviço) | TI, na implantação |

A tela de Configurações mostra cada valor e de onde ele veio, só para leitura: a
configuração do servidor muda na implantação (no Cloud Run, numa nova revisão), não pela
tela. O que muda pela tela, com o token de administrador, são os perfis e os ajustes das
digitalizadoras, e cada mudança entra no histórico de configuração.

## Arquivo da máquina

TOML, com as chaves no primeiro nível. Útil para travar chaves e para guardar o hash do
token de administrador fora das variáveis:

```toml
workers = 3
allowed_roots = ["/mnt/lotes"]
admin_token_hash = "scrypt$16384$8$1$..."

[locked]
keys = ["allowed_roots"]
```

Uma chave travada não é mudada pelas variáveis `QA_*`. Travar uma chave sem dar valor a
ela fixa o padrão embutido.

## Abrir lote numa pasta do servidor

Com `QA_MODE=server` e `QA_ALLOWED_ROOTS`, a tela inicial ganha **Abrir lote**: o
conferente digita a pasta (dentro de uma das raízes permitidas) e o motor lê o lote no
lugar, só para leitura ([lote local](../especificacoes/lote-local.md)). A pasta pode ser:

- um compartilhamento da rede interna montado no servidor (`/mnt/digitalizacao`);
- no Google Cloud, um bucket do Cloud Storage montado no Cloud Run ou na VM.

Sem `QA_ALLOWED_ROOTS` o recurso fica desligado: num web app, abrir qualquer pasta do
servidor pelo navegador não é aceitável. Enviar o lote pelo navegador continua valendo
nos dois modos.

## Pastas compartilhadas

| Chave | Para quê |
| --- | --- |
| `reports_dir` | Relatórios por caixa (lidos pela [Gestão](../operacao/gestao.md)), [travas das caixas](../especificacoes/trava-por-caixa.md) e a versão de cada instância do motor |
| `backup_dir` | [Cópias do banco](../especificacoes/backup-do-banco.md), uma vez por dia e ao parar o motor |
| `diagnostics_dir` | Erros de todas as instâncias, para o [Diagnóstico](../operacao/diagnostico.md) |
| `output_dir` | Lote corrigido gravado em pasta (**Salvar na pasta de saída**) |

Sem elas o motor funciona, e cada coisa fica na pasta de dados (`QA_DATA_DIR`).

## Token de acesso e token de administrador

- `QA_API_TOKEN`: liga o token de acesso; a tela de entrada pede o nome do conferente e o
  token. Sem ele, a API fica aberta (só desenvolvimento e demonstração).
- Token de administrador (Diagnóstico e ajustes de perfil): gere com `qa admin token`. O
  comando mostra o token uma vez e o hash; publique o hash em `QA_ADMIN_TOKEN_HASH` ou no
  arquivo da máquina (`qa admin token --config <arquivo>` grava direto nele).

## Banco

| Configuração | Banco | Instâncias |
| --- | --- | --- |
| Sem `QA_DATABASE_URL` | SQLite em `QA_DATA_DIR/qa.sqlite3` | Uma: no modo `server` o motor trava a pasta de dados (`instance.lock`) e um segundo motor na mesma pasta não abre |
| `QA_DATABASE_URL=postgresql://...` | PostgreSQL (no Google Cloud, Cloud SQL) | Várias: decisões, travas por caixa e trabalhos de fundo ficam no banco, e a análise de uma instância que parou é retomada por outra ([ADR-0034](../adr/0034-cloud-sql-cloud-storage-e-varias-instancias.md)) |

A URL não leva a senha; a senha vem de `QA_DATABASE_PASSWORD` (no Google Cloud, do Secret
Manager). Formatos aceitos:

```text
postgresql://qa@/qa?host=/cloudsql/PROJETO:REGIÃO:INSTÂNCIA     # conexão nativa do Cloud Run
postgresql://qa@db.interno:5432/qa?sslmode=require             # TCP com TLS
```

As migrações rodam sozinhas ao subir, uma instância por vez. `GET /ready` só responde 200
com o banco respondendo: use como sonda de inicialização. `GET /health` é a sonda de vida
e não depende do banco. Com PostgreSQL a cópia diária do motor fica desligada: o backup é
o do próprio banco (no Cloud SQL, automático, com recuperação até o minuto).

Para rodar localmente igual à nuvem: `docker compose -f deploy/compose.yaml up --build`
(motor no modo `server` com PostgreSQL).

## Nome da instância

Relatórios por caixa, travas e Gestão registram onde a conferência foi feita:
`QA_INSTANCE_NAME`; no Cloud Run, o nome do serviço (`K_SERVICE`, o mesmo em todas as
instâncias e revisões); senão, o nome do servidor.

## Log

Na saída padrão, sem conteúdo de documento e com caminhos mascarados. `QA_LOG_FORMAT=json`
gera uma linha JSON por registro, com `severity`, que o Cloud Logging lê sozinho; no Cloud
Run esse é o padrão. Se o motor não abrir, fica um arquivo de queda em
`QA_DATA_DIR/logs`, mostrado no Diagnóstico na próxima abertura.

## Quando a configuração está errada

Configuração inválida nunca é ignorada em silêncio. O motor não sobe e diz a chave, a
origem e o que era esperado:

```text
workers em variável QA_WORKERS: esperado "auto" ou número inteiro ≥ 1 ≤ 256; veio 0
```

## Recursos

- `workers = "auto"` usa os núcleos da máquina menos um, no mínimo um.
- `max_memory_mb = "auto"` usa metade da memória como teto. O motor estima 400 MB por
  processo de análise e reduz o número de processos para caber no teto.

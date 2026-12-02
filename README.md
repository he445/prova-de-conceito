# QA Automático de Digitalização — web app

Triagem automática de lotes digitalizados: encontra defeitos de imagem, de sequência e de
completude, propõe uma correção para cada um e entrega ao revisor só o que precisa de olho
humano. O original nunca é alterado e toda decisão é de uma pessoa.

É um **web app**: nada é instalado na estação. O motor roda num servidor (da empresa ou
no Google Cloud) e serve a interface, aberta no navegador. Tem as mesmas funções do
programa desktop (repositório `app-beta`), sem nada de desktop
([ADR-0032](docs/adr/0032-web-app-com-as-funcoes-do-programa.md)).

**A documentação fica em [`docs/`](docs/index.md)**: visão geral, instalação, operação,
arquitetura, especificações, referência e testes.

## Começo rápido

```bash
cd engine && uv sync && cd ..
uv run --project engine python tools/synth/synth.py demo --out lote-demo --pages 200
uv run --project engine qa analyze lote-demo --profile profiles/completo.yaml --out saida
```

## Rodar em desenvolvimento

Motor e interface, cada um num terminal; a interface recarrega sozinha a cada mudança:

```bash
cd engine && uv sync && uv run python -m qa_engine.entrypoints.http   # API: http://localhost:8000
cd ui && npm ci && npm run dev                                          # interface: http://localhost:5173
```

Os dados ficam em `engine/data`. Modelos, porta do motor e banco limpo:
[Desenvolvimento](docs/tutoriais/instalar.md#desenvolvimento-motor-e-interface-com-recarga-automatica).

## Rodar como no servidor

```bash
docker build -f deploy/Dockerfile -t qa-digitalizacao .
docker run -p 8000:8000 qa-digitalizacao                                   # demonstração
docker run -p 8000:8000 -v qa-dados:/data -v /srv/lotes:/mnt/lotes:ro \
  -e QA_MODE=server -e QA_ALLOWED_ROOTS=/mnt/lotes -e QA_API_TOKEN=troque-isto qa-digitalizacao
```

Igual à nuvem, com PostgreSQL: `docker compose -f deploy/compose.yaml up --build`.
Modos e variáveis: [Configurar o servidor](docs/guias/configurar-servidor.md).

## Google Cloud

Cloud Run (1 a 4 instâncias) + Cloud SQL para PostgreSQL + Cloud Storage + Secret
Manager, tudo em Terraform (`deploy/gcp/terraform`), com implantação automática a cada
push na `main` depois da CI verde (GitHub Actions por Workload Identity, sem chave).

- [Publicar no Google Cloud](docs/guias/google-cloud.md): do projeto vazio ao ar
- [Operação no Google Cloud](docs/operacao/google-cloud.md): voltar de versão, restaurar
  o banco, alertas, segredos, escala
- Decisões: [ADR-0034](docs/adr/0034-cloud-sql-cloud-storage-e-varias-instancias.md) e
  [ADR-0035](docs/adr/0035-terraform-e-entrega-continua.md)

## Estrutura

```text
contracts/      fonte da verdade: OpenAPI 3.1 + JSON Schema 2020-12
conformance/    gabarito, tolerâncias e executor que qualquer implementação precisa passar
engine/         motor de referência em Python (API, linha de comando)
ui/             interface web (React + TypeScript + Vite)
profiles/       perfis de cliente
tools/          base sintética, medição de acerto, modelos e ferramentas de documentação
deploy/         imagem Docker, compose local e Google Cloud (deploy/gcp: Terraform, Cloud Build)
docs/           documentação (site MkDocs)
```

[Como contribuir](CONTRIBUTING.md) · [Histórico de versões](CHANGELOG.md)

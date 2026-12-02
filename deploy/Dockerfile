# Web app numa imagem só: motor de análise e interface na mesma origem (ADR-0010). O
# celular e o navegador abrem um endereço só, sem CORS e sem VITE_API_URL. A mesma imagem
# serve a demonstração (QA_MODE=cloud, padrão) e o uso de verdade (QA_MODE=server), num
# servidor da empresa ou no Google Cloud (Cloud Run ou Compute Engine; ADR-0033).
# Construa da raiz do repositório: docker build -f deploy/Dockerfile -t qa-digitalizacao .
# Sem os modelos embarcados (imagem menor, sem orientação nem leitura da numeração):
#   docker build -f deploy/Dockerfile --build-arg WITH_MODELS=false -t qa-digitalizacao .

ARG WITH_MODELS=true

# 1. Interface (site estático), com o motor na mesma origem (VITE_API_URL vazio).
FROM node:22-slim AS ui
WORKDIR /app/ui
COPY ui/package.json ui/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY ui/ ./
ENV VITE_API_URL=""
RUN npm run build

# 2. Modelos embarcados, conferidos pelo SHA-256 de models.lock.json (só biblioteca padrão).
FROM python:3.12-slim AS models
ARG WITH_MODELS
WORKDIR /app
COPY models.lock.json ./
COPY tools/models/fetch.py tools/models/fetch.py
RUN mkdir -p /app/models \
    && if [ "$WITH_MODELS" = "true" ]; then python tools/models/fetch.py --out /app/models; fi

# 3. Motor + interface compilada + modelos + lote de demonstração.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    QA_DATA_DIR=/data \
    QA_PROFILES_DIR=/app/profiles \
    QA_CONTRACTS_DIR=/app/contracts \
    QA_UI_DIR=/app/ui \
    QA_DEMO_DIR=/app/demo \
    QA_WORKERS=1

# Fontes só para gerar o lote de demonstração sintético.
RUN apt-get update \
    && apt-get install -y --no-install-recommends fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.11.32 /uv /usr/local/bin/uv

WORKDIR /app/engine
COPY engine/pyproject.toml engine/uv.lock engine/README.md ./
RUN uv sync --frozen --no-dev --no-install-project

COPY engine/src ./src
RUN uv sync --frozen --no-dev
COPY contracts /app/contracts
COPY profiles /app/profiles
COPY models.lock.json /app/models.lock.json
COPY --from=models /app/models /app/models
# Com modelos, o motor confere cada arquivo ao abrir; sem eles, a análise roda sem as
# regras que dependem de modelo.
RUN if [ -n "$(ls -A /app/models)" ]; then echo "QA_MODELS_DIR=/app/models" > /app/models.env; fi

# Lote de demonstração (faltando, em branco, torta, sem nitidez), gerado e não versionado.
# Se falhar, a imagem sobe sem ele: a interface só esconde o botão.
COPY tools/synth /app/tools/synth
RUN /app/engine/.venv/bin/python /app/tools/synth/synth.py showcase --out /app/demo/lote-demonstracao \
    || echo "aviso: lote de demonstração não gerado"

COPY --from=ui /app/ui/dist /app/ui
COPY deploy/entrypoint.sh /app/entrypoint.sh

RUN useradd --create-home --uid 10001 qa && mkdir -p /data && chown qa /data && chmod +x /app/entrypoint.sh
USER qa
VOLUME ["/data"]
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import os, urllib.request; urllib.request.urlopen('http://localhost:%s/health' % (os.environ.get('QA_PORT') or os.environ.get('PORT') or 8000))"
CMD ["/app/entrypoint.sh"]

#!/bin/sh
# Abertura do contêiner: liga os modelos embarcados quando a imagem os tem (e ninguém
# indicou outra pasta) e sobe o motor. A configuração vem toda de variáveis QA_* e, se
# houver, do arquivo de QA_CONFIG_FILE (no Google Cloud, um segredo montado).
set -e
if [ -z "${QA_MODELS_DIR:-}" ] && [ -f /app/models.env ]; then
    QA_MODELS_DIR=/app/models
    export QA_MODELS_DIR
fi
exec /app/engine/.venv/bin/python -m qa_engine.entrypoints.http

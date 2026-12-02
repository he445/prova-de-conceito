"""``python -m qa_engine.entrypoints.http``: sobe a API com uvicorn."""

from __future__ import annotations

import logging
import os
from collections.abc import Mapping

import uvicorn

log = logging.getLogger("qa_engine.http")

LOG_FORMATS = ("text", "json")


def port_from_env(env: dict[str, str] | None = None) -> int:
    """Porta: ``QA_PORT``; senão ``PORT`` (Render, Fly.io, Cloud Run); senão 8000."""
    env = dict(os.environ) if env is None else env
    return int(env.get("QA_PORT") or env.get("PORT") or "8000")


def log_format(env: Mapping[str, str] | None = None) -> str:
    """``QA_LOG_FORMAT`` (``text`` ou ``json``); no Cloud Run (``K_SERVICE``), JSON por padrão."""
    env = os.environ if env is None else env
    chosen = (env.get("QA_LOG_FORMAT") or ("json" if env.get("K_SERVICE") else "text")).lower()
    return chosen if chosen in LOG_FORMATS else "text"


def main() -> None:
    """Sobe o servidor em ``QA_HOST`` (padrão 0.0.0.0) e na porta de :func:`port_from_env`.

    A aplicação é montada antes do uvicorn: se a abertura falhar (configuração inválida,
    banco de versão mais nova, pasta de dados em uso), fica um arquivo de queda em
    ``data_dir/logs``, que o Diagnóstico mostra na próxima abertura.
    """
    from qa_engine import __version__
    from qa_engine.adapters.logs import setup_stdout_logging, write_crash
    from qa_engine.adapters.settings import LayeredSettings
    from qa_engine.entrypoints.http.app import create_app
    from qa_engine.entrypoints.http.settings import server_settings

    settings = server_settings()
    json_logs = log_format() == "json"
    setup_stdout_logging(settings.log_level, json_logs)
    try:
        app = create_app(settings, LayeredSettings.for_server())
    except Exception as exc:
        log.exception("o motor não abriu")
        try:
            write_crash(settings.data_dir / "logs", exc, __version__)
        except OSError:
            log.warning("arquivo de queda não gravado")
        raise
    uvicorn.run(
        app,
        host=os.environ.get("QA_HOST", "0.0.0.0"),
        port=port_from_env(),
        proxy_headers=True,
        forwarded_allow_ips="*",
        log_config=None,
        log_level=settings.log_level,
    )


if __name__ == "__main__":
    main()

"""Configuração da API: :class:`Settings` resolvida pelas camadas (ADR-0012)."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import replace
from urllib.parse import urlsplit

from qa_engine.application.settings import Settings
from qa_engine.domain.settings import SettingsError, SettingsProblem

__all__ = ["MODES", "Settings", "normalize_origin", "server_mode", "server_settings"]

MODES = ("cloud", "server")
"""``cloud``: demonstração (só documentos sintéticos ou públicos, apagamento automático).
``server``: uso de verdade, num servidor da empresa ou no Google Cloud (ADR-0032)."""


def server_mode(env: Mapping[str, str] | None = None) -> str:
    """Modo do motor pela variável ``QA_MODE`` (padrão ``cloud``).

    Raises:
        SettingsError: valor fora de :data:`MODES`.
    """
    env = os.environ if env is None else env
    mode = (env.get("QA_MODE") or "cloud").strip().lower()
    if mode not in MODES:
        raise SettingsError(
            [SettingsProblem("mode", "variável QA_MODE", " ou ".join(MODES), env.get("QA_MODE"))]
        )
    return mode


def server_settings(env: Mapping[str, str] | None = None) -> Settings:
    """Configuração do motor: padrões, arquivo ``QA_CONFIG_FILE`` e variáveis ``QA_*``."""
    from qa_engine.adapters.settings import LayeredSettings

    settings = LayeredSettings.for_server(env).load().settings
    return replace(settings, mode=server_mode(env))


def normalize_origin(value: str) -> str:
    """Reduz um endereço à origem que o navegador envia (``esquema://host[:porta]``).

    Uma barra no fim (``https://ui.exemplo/``), copiada da barra de endereços,
    faria o navegador bloquear todas as respostas com "Failed to fetch".
    """
    value = value.strip()
    if value == "*":
        return value
    parts = urlsplit(value)
    if parts.scheme and parts.netloc:
        return f"{parts.scheme}://{parts.netloc}".lower()
    return value.rstrip("/").lower()

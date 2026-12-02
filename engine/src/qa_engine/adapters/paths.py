"""Pasta do programa: de onde vêm ``profiles``, ``ui`` e ``models`` quando nada é indicado."""

from __future__ import annotations

from pathlib import Path


def program_dir() -> Path:
    """Raiz do repositório (em desenvolvimento) ou da imagem (``/app`` no contêiner)."""
    return Path(__file__).resolve().parents[4]

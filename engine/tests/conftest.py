"""Fixtures compartilhadas: páginas sintéticas pequenas e caminhos do repositório.

Com ``QA_TEST_DATABASE_URL`` (``postgresql://postgres@localhost:5432/postgres``), todo
motor criado nos testes usa um banco PostgreSQL novo por teste, no lugar do SQLite: a
mesma suíte prova o adaptador do Cloud SQL (ADR-0034). Testes do arquivo SQLite em si
(cópia, restauração, volta de versão) levam ``@pytest.mark.sqlite_only``.
"""

from __future__ import annotations

import dataclasses
import json
import os
import random
import sys
import uuid
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import cv2
import numpy as np
import pytest
import yaml
from numpy.typing import NDArray
from PIL import Image

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "synth"))

import synth  # noqa: E402

from qa_engine.application.profile import Profile, profile_from_dict  # noqa: E402

A5_150 = (874, 1240)
"""A5 a 150 dpi: o mesmo tamanho do raster de análise, para testes rápidos."""


@pytest.fixture(scope="session")
def repo() -> Path:
    return REPO


TEST_DATABASE_URL = os.environ.get("QA_TEST_DATABASE_URL")
"""Servidor PostgreSQL para rodar a suíte contra o adaptador do Cloud SQL."""


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if not TEST_DATABASE_URL:
        return
    skip = pytest.mark.skip(reason="só SQLite: arquivo do banco, cópia e volta de versão")
    for item in items:
        if "sqlite_only" in item.keywords:
            item.add_marker(skip)


def _admin(url: str) -> object:
    import pg8000.dbapi

    parts = urlsplit(url)
    conn = pg8000.dbapi.connect(
        user=parts.username or "postgres",
        password=parts.password,
        host=parts.hostname or "localhost",
        port=parts.port or 5432,
        database=parts.path.lstrip("/") or "postgres",
    )
    conn.autocommit = True
    return conn


@pytest.fixture
def database_url() -> Iterator[str | None]:
    """URL de um banco PostgreSQL novo para este teste (``None`` sem ``QA_TEST_DATABASE_URL``)."""
    if not TEST_DATABASE_URL:
        yield None
        return
    name = f"qa_test_{uuid.uuid4().hex[:16]}"
    admin = _admin(TEST_DATABASE_URL)
    admin.cursor().execute(f'CREATE DATABASE "{name}"')  # type: ignore[attr-defined]
    parts = urlsplit(TEST_DATABASE_URL)
    try:
        yield urlunsplit(parts._replace(path=f"/{name}"))
    finally:
        admin.cursor().execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')  # type: ignore[attr-defined]
        admin.close()  # type: ignore[attr-defined]


@pytest.fixture(autouse=True)
def engines_use_postgres(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """Com ``QA_TEST_DATABASE_URL``, cada motor criado no teste usa o PostgreSQL do teste."""
    if not TEST_DATABASE_URL or "sqlite_only" in request.keywords:
        return
    from qa_engine.entrypoints.http import app as http_app

    url = request.getfixturevalue("database_url")
    original = http_app.Engine.__init__

    def init(self: object, settings: object) -> None:
        if getattr(settings, "database_url", None) is None:
            settings = dataclasses.replace(settings, database_url=url)  # type: ignore[type-var]
        original(self, settings)  # type: ignore[arg-type]

    monkeypatch.setattr(http_app.Engine, "__init__", init)


def page_150(seed: int = 1, folio: int = 1) -> NDArray[np.uint8]:
    """Página de texto sintética já a 150 dpi."""
    return synth.text_page(random.Random(seed), A5_150, folio, 5, folio)


def blank_150(seed: int = 1) -> NDArray[np.uint8]:
    return synth.blank_page(random.Random(seed), A5_150)


def save(path: Path, gray: NDArray[np.uint8], dpi: int = 150, **tags: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    info = {
        271: tags.get("make", "Kodak"),
        272: tags.get("model", "i4250"),
        306: "2026:11:05 10:00:00",
    }
    Image.fromarray(gray).save(path, compression="tiff_deflate", dpi=(dpi, dpi), tiffinfo=info)
    return path


@pytest.fixture
def small_batch(tmp_path: Path) -> Path:
    """Lote de 2 documentos com páginas A5 a 150 dpi (rápidas de analisar).

    DOC1: 6 páginas limpas + 1 inclinada 2,5° + 1 branca.
    DOC2: 3 páginas, a do meio desfocada.
    """
    root = tmp_path / "lote"
    rng = random.Random(7)
    for i in range(1, 7):
        save(root / "CX1/DOC1" / f"{i:04d}.tif", page_150(i, i))
    # Inclinação aplicada a 300 dpi e reduzida, como numa captura real (girar a 150 dpi
    # borra os traços finos e reduz o contraste artificialmente).
    skewed = synth.Page(synth.text_page(random.Random(42), (1748, 2480), 7, 5, 7))
    synth.d_skew(skewed, rng, angle=2.5)
    save(root / "CX1/DOC1/0007.tif", cv2.resize(skewed.gray, A5_150, interpolation=cv2.INTER_AREA))
    save(root / "CX1/DOC1/0008.tif", blank_150())
    for i in range(1, 4):
        gray = page_150(100 + i, i)
        if i == 2:
            p = synth.Page(gray)
            synth.d_blur(p, rng)
            gray = p.gray
        save(root / "CX1/DOC2" / f"{i:04d}.tif", gray)
    return root


@pytest.fixture
def correction_batch(tmp_path: Path) -> Path:
    """Lote para "Corrigir tudo" e para o lote corrigido (A5, 150 dpi).

    CX1/DOC1: 6 páginas numeradas; a 2 inclinada 2,5°, a 5 com borda preta,
    as páginas 3 e 4 trocadas no arquivo (a numeração diz 4 e 3).
    CX1/DOC2: 4 páginas numeradas 1, 2, 4, 5 (falta a folha 3).
    CX2/DOC3: página em branco, página normal e página desfocada; a última
    foi gravada a 100 dpi (resolução baixa para o perfil de 150 dpi).
    """
    root = tmp_path / "lote-correcao"
    rng = random.Random(11)
    numbering: dict[str, list[dict[str, object]]] = {}

    def mark(rel: str, folio: int) -> None:
        numbering[f"{rel}#0"] = [{"readings": [{"text": str(folio), "confidence": 0.95}]}]

    folios = [1, 2, 4, 3, 5, 6]
    for i, folio in enumerate(folios, start=1):
        rel = f"CX1/DOC1/{i:04d}.tif"
        gray = page_150(200 + folio, folio)
        if i == 2:
            hi = synth.Page(synth.text_page(random.Random(202), (1748, 2480), 2, 6, 2))
            synth.d_skew(hi, rng, angle=2.5)
            gray = cv2.resize(hi.gray, A5_150, interpolation=cv2.INTER_AREA)
        if i == 5:
            gray = gray.copy()
            gray[:, :35] = 10
        save(root / rel, gray)
        mark(rel, folio)
    for i, folio in enumerate([1, 2, 4, 5], start=1):
        rel = f"CX1/DOC2/{i:04d}.tif"
        save(root / rel, page_150(300 + folio, folio))
        mark(rel, folio)
    save(root / "CX2/DOC3/0001.tif", blank_150(5))
    save(root / "CX2/DOC3/0002.tif", page_150(401, 2))
    mark("CX2/DOC3/0002.tif", 2)
    blurred = synth.Page(page_150(402, 3))
    synth.d_blur(blurred, rng)
    save(root / "CX2/DOC3/0003.tif", blurred.gray, dpi=100)
    mark("CX2/DOC3/0003.tif", 3)
    (root / "numbering.json").write_text(json.dumps({"pages": numbering}), encoding="utf-8")
    return root


@pytest.fixture
def full_profile_path(repo: Path) -> Path:
    """Perfil com todas as regras: os testes cobrem o catálogo inteiro."""
    return repo / "profiles" / "completo.yaml"


@pytest.fixture
def focus_profile_path(repo: Path) -> Path:
    """Perfil da demonstração: faltando, em branco, torta e sem nitidez."""
    return repo / "profiles" / "demo.yaml"


@pytest.fixture
def test_profile(full_profile_path: Path) -> Profile:
    """Perfil completo com mínimo de 150 dpi (as páginas de teste são de 150 dpi)."""
    data = yaml.safe_load(full_profile_path.read_text("utf-8"))
    data["id"] = "test"
    data["resolution"] = {"min_dpi": 150}
    return profile_from_dict(data)

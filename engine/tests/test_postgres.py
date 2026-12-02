"""Adaptador do Cloud SQL (ADR-0034): URL, dialeto, migrações e trava por caixa no banco.

As partes puras rodam sempre. As que precisam de um PostgreSQL de verdade rodam com
``QA_TEST_DATABASE_URL`` (a CI sobe um serviço ``postgres:16``); o resto da suíte também
roda contra ele pelo fixture ``engines_use_postgres``.
"""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from conftest import TEST_DATABASE_URL, page_150, save
from qa_engine.adapters.database_backup import DatabaseNewerError
from qa_engine.adapters.repository import (
    PostgresRepository,
    SqliteRepository,
    migration_names,
    open_repository,
)
from qa_engine.adapters.sql import POSTGRES, SQLITE, PostgresTarget, Row, statements
from qa_engine.adapters.sql import to_format_style as fmt
from qa_engine.entrypoints.http.app import create_app
from qa_engine.entrypoints.http.settings import Settings

ORPHAN = "6f1c2a7e-0d3b-4c8e-9a51-2b7f3e9d4c10"
"""Lote deixado no meio por uma instância que parou."""

needs_postgres = pytest.mark.skipif(
    not TEST_DATABASE_URL, reason="precisa de QA_TEST_DATABASE_URL (PostgreSQL)"
)

# Partes puras ---------------------------------------------------------------------------


def test_cloud_run_socket_url() -> None:
    """Conexão nativa do Cloud Run: soquete Unix em /cloudsql, senha do Secret Manager."""
    target = PostgresTarget.parse(
        "postgresql://qa@/qa?host=/cloudsql/projeto:southamerica-east1:qa-db", "segredo"
    )
    assert target.unix_socket == "/cloudsql/projeto:southamerica-east1:qa-db/.s.PGSQL.5432"
    assert target.host is None and target.user == "qa" and target.database == "qa"
    assert target.password == "segredo"
    assert "segredo" not in target.safe_url()


def test_tcp_url_with_tls_and_password_override() -> None:
    target = PostgresTarget.parse("postgresql://u:na%40url@db.interno:6432/qa?sslmode=require")
    assert (target.host, target.port, target.ssl, target.password) == (
        "db.interno",
        6432,
        True,
        "na@url",
    )
    assert PostgresTarget.parse("postgres://u:a@h/qa", "b").password == "b"
    with pytest.raises(ValueError, match="postgresql://"):
        PostgresTarget.parse("mysql://u@h/qa")
    with pytest.raises(ValueError, match="usuário"):
        PostgresTarget.parse("postgresql://h/")


def test_placeholders_and_literal_percent() -> None:
    assert fmt("SELECT * FROM t WHERE a = ? AND b LIKE '10%'") == (
        "SELECT * FROM t WHERE a = %s AND b LIKE '10%%'"
    )


def test_migration_files_split_into_statements() -> None:
    script = (
        "-- comentário\nCREATE TABLE a (x TEXT, -- nota\n  y INT);\n\nCREATE INDEX i ON a(x);\n"
    )
    assert statements(script) == ["CREATE TABLE a (x TEXT,\n  y INT)", "CREATE INDEX i ON a(x)"]


def test_row_behaves_like_sqlite_row() -> None:
    from decimal import Decimal

    row = Row(["b1", Decimal("3"), Decimal("1.5")], ("id", "n", "f"))
    assert row[0] == "b1" and row["n"] == 3 and isinstance(row["n"], int)
    assert dict(row) == {"id": "b1", "n": 3, "f": 1.5}
    first, *_ = row
    assert first == "b1"


def test_both_dialects_have_the_same_migrations() -> None:
    """``schema_migrations`` diz a mesma coisa nos dois bancos."""
    assert migration_names(SQLITE) == migration_names(POSTGRES)
    assert migration_names(SQLITE)[-1].startswith("0017")


def test_secrets_never_leave_through_the_settings_view(tmp_path: Path) -> None:
    from qa_engine.adapters.settings import LayeredSettings

    env = {
        "QA_DATA_DIR": str(tmp_path),
        "QA_DATABASE_URL": "postgresql://qa:na-url@/qa?host=/cloudsql/p:r:i",
        "QA_DATABASE_PASSWORD": "do-secret-manager",
    }
    resolved = LayeredSettings.for_server(env=env).load()
    assert resolved.settings.database_password == "do-secret-manager"
    text = json.dumps(resolved.json())
    assert "do-secret-manager" not in text and "na-url" not in text


def test_without_database_url_the_engine_uses_sqlite(tmp_path: Path) -> None:
    settings = Settings(
        data_dir=tmp_path,
        profiles_dir=tmp_path,
        api_token=None,
        cors_origins=(),
        retention_hours=24,
        max_upload_mb=1,
        workers=1,
    )
    repo = open_repository(settings)
    assert isinstance(repo, SqliteRepository) and repo.dialect == SQLITE
    repo.close()


# Com PostgreSQL --------------------------------------------------------------------------


@needs_postgres
def test_postgres_refuses_a_database_from_a_newer_version(database_url: str) -> None:
    repo = PostgresRepository(database_url)
    repo._conn.execute("INSERT INTO schema_migrations VALUES ('9999_futuro.sql')")
    repo.record_program_version("9.9.9", "2026-12-01T00:00:00+00:00")
    repo.close()
    with pytest.raises(DatabaseNewerError) as caught:
        PostgresRepository(database_url)
    assert caught.value.migrations == ["9999_futuro.sql"]


@needs_postgres
def test_instances_starting_together_migrate_one_at_a_time(database_url: str) -> None:
    """Implantação: várias instâncias sobem juntas no banco novo e nenhuma cai."""
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=4) as pool:
        repos = list(pool.map(lambda _: PostgresRepository(database_url), range(4)))
    for r in repos:
        assert r._all("SELECT count(*) FROM schema_migrations")[0][0] == len(
            migration_names(POSTGRES)
        )
        r.close()


@needs_postgres
def test_connection_dropped_by_cloud_sql_is_reopened(database_url: str) -> None:
    repo = PostgresRepository(database_url)
    repo._conn._conn.close()  # manutenção do Cloud SQL derruba a conexão
    repo.ping()
    assert repo.list_batches() == []
    repo.close()


def _settings(tmp_path: Path, repo: Path, name: str, database_url: str) -> Settings:
    profiles = tmp_path / "profiles"
    profiles.mkdir(exist_ok=True)
    data = yaml.safe_load((repo / "profiles/sos-piloto.yaml").read_text("utf-8"))
    data["resolution"] = {"min_dpi": 150}
    (profiles / "sos-piloto.yaml").write_text(yaml.safe_dump(data, allow_unicode=True), "utf-8")
    return Settings(
        data_dir=tmp_path / name,
        profiles_dir=profiles,
        api_token=None,
        cors_origins=(),
        retention_hours=24 * 365,
        max_upload_mb=50,
        workers=1,
        mode="server",
        allowed_roots=(tmp_path,),
        database_url=database_url,
    )


@needs_postgres
def test_two_instances_share_the_box_lock_in_the_database(
    tmp_path: Path, repo: Path, database_url: str
) -> None:
    """Duas instâncias do Cloud Run, o mesmo Cloud SQL: a trava vale para as duas."""
    box = tmp_path / "Lotes" / "Caixa 0412"
    for i in range(1, 3):
        save(box / "Processo 1" / f"{i:04d}.tif", page_150(700 + i, i))
    a = TestClient(create_app(_settings(tmp_path, repo, "a", database_url)))
    b = TestClient(create_app(_settings(tmp_path, repo, "b", database_url)))
    with a, b:
        opened = a.post("/local-batches", json={"path": str(box), "reviewer": "Maria"})
        assert opened.status_code == 202, opened.text
        refused = b.post("/local-batches", json={"path": str(box), "reviewer": "João"})
        assert refused.status_code == 409
        assert "Maria" in refused.json()["locks"][0]["message"]
        assert not refused.json()["can_take_over"]
        # A mesma pessoa reabre a própria caixa noutra instância.
        again = b.post("/local-batches", json={"path": str(box), "reviewer": "maria"})
        assert again.status_code == 202, again.text
        locks = a.get(f"/batches/{opened.json()['id']}/box-locks").json()
        assert locks["shared_configured"] and locks["boxes"][0]["scope"] == "shared"


@needs_postgres
def test_engine_reports_postgres_ready(tmp_path: Path, repo: Path, database_url: str) -> None:
    with TestClient(create_app(_settings(tmp_path, repo, "a", database_url))) as c:
        assert c.get("/ready").json() == {"status": "ok", "database": "postgresql"}


@needs_postgres
def test_an_analysis_started_by_a_stopped_instance_is_finished_by_another(
    tmp_path: Path, repo: Path, database_url: str, small_batch: Path
) -> None:
    """A instância que analisava parou no meio (implantação): outra retoma o lote."""
    with TestClient(create_app(_settings(tmp_path, repo, "a", database_url))) as a:
        engine = a.app.state.engine  # type: ignore[attr-defined]
        stale = (datetime.now(tz=UTC) - timedelta(minutes=10)).isoformat(timespec="seconds")
        engine.repo.create_batch(
            ORPHAN, "lote", "sos-piloto", small_batch, stale, "local", worker="qa/parou"
        )
    with TestClient(create_app(_settings(tmp_path, repo, "b", database_url))) as b:
        for _ in range(300):
            status = b.get(f"/batches/{ORPHAN}").json()["status"]
            if status in {"analyzed", "failed"}:
                break
            time.sleep(0.1)
        assert status == "analyzed"

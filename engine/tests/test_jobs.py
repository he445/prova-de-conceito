"""Trabalho de fundo com várias instâncias (ADR-0034): sinal de vida, retomada e soltura.

Rodam nos dois bancos: SQLite (o motor reaberto retoma o que ficou no meio) e, com
``QA_TEST_DATABASE_URL``, PostgreSQL (outra instância retoma).
"""

from __future__ import annotations

import time
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import yaml
from fastapi.testclient import TestClient

from qa_engine.entrypoints.http.app import INTERRUPTED_OPERATION, create_app
from qa_engine.entrypoints.http.settings import Settings


def settings_for(tmp_path: Path, repo: Path) -> Settings:
    profiles = tmp_path / "profiles"
    profiles.mkdir(exist_ok=True)
    data = yaml.safe_load((repo / "profiles/sos-piloto.yaml").read_text("utf-8"))
    data["resolution"] = {"min_dpi": 150}
    (profiles / "sos-piloto.yaml").write_text(yaml.safe_dump(data, allow_unicode=True), "utf-8")
    return Settings(
        data_dir=tmp_path / "data",
        profiles_dir=profiles,
        api_token=None,
        cors_origins=(),
        retention_hours=24 * 365,
        max_upload_mb=50,
        workers=1,
        mode="server",
        allowed_roots=(tmp_path,),
    )


def ago(minutes: int) -> str:
    return (datetime.now(tz=UTC) - timedelta(minutes=minutes)).isoformat(timespec="seconds")


def wait(client: TestClient, batch_id: str) -> str:
    """Estado final do lote (com o erro, se falhou, para a mensagem do teste)."""
    body: dict[str, str] = {}
    for _ in range(300):
        body = client.get(f"/batches/{batch_id}").json()
        if body["status"] in {"analyzed", "failed"}:
            break
        time.sleep(0.1)
    return body["status"] + (f": {body['error']}" if body.get("error") else "")


def test_orphan_analysis_is_resumed_and_a_live_one_is_left_alone(
    tmp_path: Path, repo: Path, small_batch: Path
) -> None:
    with TestClient(create_app(settings_for(tmp_path, repo))) as c:
        engine = c.app.state.engine  # type: ignore[attr-defined]
        engine.stop_maintenance()  # a retomada aqui é a chamada explícita, não a da thread
        orphan, alive = str(uuid.uuid4()), str(uuid.uuid4())
        for batch_id, worker in ((orphan, "qa/parou"), (alive, "qa/outra-instancia")):
            engine.repo.create_batch(
                batch_id, "lote", "sos-piloto", small_batch, ago(20), "local", worker=worker
            )
        engine.repo.lease_batch(orphan, "qa/parou", ago(10))  # sem sinal há 10 min
        engine.repo.lease_batch(alive, "qa/outra-instancia", ago(1))  # sinal recente
        assert engine.recover_jobs() == [orphan]
        assert engine.recover_jobs() == []  # já é deste processo
        assert wait(c, orphan) == "analyzed"
        assert c.get(f"/batches/{alive}").json()["status"] == "queued"


def test_claim_is_exclusive(tmp_path: Path, repo: Path, small_batch: Path) -> None:
    with TestClient(create_app(settings_for(tmp_path, repo))) as c:
        c.app.state.engine.stop_maintenance()  # type: ignore[attr-defined]
        store = c.app.state.engine.repo  # type: ignore[attr-defined]
        batch_id = str(uuid.uuid4())
        store.create_batch(batch_id, "x", "sos-piloto", small_batch, ago(20), "local", worker="z")
        store.lease_batch(batch_id, "qa/z", ago(10))
        cutoff = ago(3)
        assert store.claim_batch(batch_id, "qa/a", ago(0), cutoff)
        assert not store.claim_batch(batch_id, "qa/b", ago(0), cutoff)  # a chegou antes


def test_stopping_releases_unfinished_work_and_the_next_start_resumes_it(
    tmp_path: Path, repo: Path, small_batch: Path
) -> None:
    settings = settings_for(tmp_path, repo)
    with TestClient(create_app(settings)) as c:
        engine = c.app.state.engine  # type: ignore[attr-defined]
        batch_id = str(uuid.uuid4())
        # "Rodando" aqui (nada roda de fato): simula a parada no meio da análise.
        engine.repo.create_batch(
            batch_id, "meio", "sos-piloto", small_batch, ago(0), "local", worker=engine.worker_id
        )
    # Ao parar, o lote ficou sem dono: a próxima abertura retoma sem esperar 3 minutos.
    with TestClient(create_app(settings)) as c:
        assert wait(c, batch_id) == "analyzed"


def test_interrupted_bulk_operation_is_marked_failed(
    tmp_path: Path, repo: Path, small_batch: Path
) -> None:
    with TestClient(create_app(settings_for(tmp_path, repo))) as c:
        engine = c.app.state.engine  # type: ignore[attr-defined]
        batch_id = c.post("/local-batches", json={"path": str(small_batch)}).json()["id"]
        assert wait(c, batch_id) == "analyzed"
        engine.repo.create_operation(
            {
                "id": "op-1",
                "batch_id": batch_id,
                "scope": {"kind": "batch", "id": batch_id},
                "status": "running",
                "progress": {"done": 3, "total": 9, "current": None},
                "reviewer": "maria",
                "started_at": ago(15),
            }
        )
        engine.repo.lease_operation("op-1", "qa/parou", ago(10))
        engine.recover_jobs()
        operation = c.get("/bulk-corrections/op-1").json()
        assert operation["status"] == "failed"
        assert operation["error"] == INTERRUPTED_OPERATION


def test_ready_reports_the_database(tmp_path: Path, repo: Path) -> None:
    with TestClient(create_app(settings_for(tmp_path, repo))) as c:
        body = c.get("/ready").json()
        assert body["status"] == "ok" and body["database"] in {"sqlite", "postgresql"}
